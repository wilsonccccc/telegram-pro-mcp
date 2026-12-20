"""Unit tests for telegram-pro-mcp server registration, prompts, resources, guardrails & raw MTProto."""

from __future__ import annotations

import inspect
import json
import pytest

from telegram_pro_mcp.config import Config
from telegram_pro_mcp.helpers import parse_chat_ref
from telegram_pro_mcp.server import create_server


async def _maybe_await(val):
    return await val if inspect.isawaitable(val) else val


def test_config_guardrails() -> None:
    cfg = Config(
        api_id=12345,
        api_hash="hash",
        read_only=True,
        allowed_chats={-100111222333},
        allow_raw_mtproto=False,
    )
    with pytest.raises(PermissionError):
        cfg.ensure_write_allowed("send_message")

    cfg.ensure_chat_allowed(-100111222333)
    with pytest.raises(PermissionError):
        cfg.ensure_chat_allowed(-100999888777)

    with pytest.raises(PermissionError):
        cfg.ensure_raw_mtproto_allowed()


def test_parse_chat_ref() -> None:
    assert parse_chat_ref(-1001234567890) == -1001234567890
    assert parse_chat_ref("-1001234567890") == -1001234567890
    assert parse_chat_ref("@telegram") == "telegram"
    assert parse_chat_ref("me") == "me"


@pytest.mark.asyncio
async def test_all_tool_suites_registered() -> None:
    cfg = Config(api_id=12345, api_hash="test_hash")
    mcp = create_server(cfg)
    tools = await _maybe_await(mcp.list_tools())
    names = {t.name for t in tools}

    expected_core = {
        "post_story",
        "get_stories",
        "delete_stories",
        "set_channel_color",
        "set_channel_emoji_status",
        "set_channel_reactions",
        "set_channel_photo",
        "set_channel_wallpaper",
        "get_boost_status",
        "list_boosters",
        "apply_boost",
        "list_join_requests",
        "handle_join_request",
        "handle_all_join_requests",
        "create_invite_link",
        "list_chats",
        "get_chat_info",
        "set_content_protection",
        "promote_admin",
        "get_channel_stats",
        "send_message",
        "send_media",
        "download_media",
        "pin_message",
        "create_poll",
        "press_inline_button",
        "list_accounts",
        "list_folders",
        "list_custom_emoji_packs",
        "wait_for_new_message",
        "wait_for_join_request",
        "export_chat_history",
        "get_unread_digest",
        "get_stars_status",
        "list_star_gifts",
        "transcribe_voice",
        "find_inactive_chats",
        "bulk_archive_chats",
        "copy_messages",
        "mtproto_search_methods",
        "mtproto_invoke",
    }

    missing = expected_core - names
    assert not missing, f"Missing expected tools: {missing}"
    assert len(names) >= 92


@pytest.mark.asyncio
async def test_prompts_and_resources_registered() -> None:
    cfg = Config(api_id=12345, api_hash="test_hash")
    mcp = create_server(cfg)

    prompts = await _maybe_await(mcp.list_prompts())
    prompt_names = {p.name for p in prompts}
    assert {"channel_audit", "boost_makeover", "daily_unread_brief"} <= prompt_names

    resources = await _maybe_await(mcp.list_resources())
    resource_uris = {str(r.uri) for r in resources}
    assert "telegram://accounts" in resource_uris


@pytest.mark.asyncio
async def test_mtproto_search_methods_finds_stories_and_colors() -> None:
    cfg = Config(api_id=12345, api_hash="test_hash")
    mcp = create_server(cfg)
    res = await _maybe_await(
        mcp.call_tool("mtproto_search_methods", {"query": "SendStory", "limit": 10})
    )
    text = res[0].text if isinstance(res, list) else res.content[0].text
    payload = json.loads(text)
    assert payload["ok"] is True
    methods = [m["method"] for m in payload["methods"]]
    assert "stories.SendStoryRequest" in methods


def test_qr_svg_and_live_server() -> None:
    import urllib.request

    from telegram_pro_mcp.cli import _LiveQRServer, _make_qr_svg, _normalize_phone

    assert _normalize_phone(" +1 555 000 12 34 ") == "+15550001234"

    svg = _make_qr_svg("tg://login?token=TEST_TOKEN")
    assert "<svg" in svg and "<path" in svg

    srv = _LiveQRServer()
    try:
        url = srv.start()
        srv.update_qr("tg://login?token=TEST_TOKEN")
        with urllib.request.urlopen(f"{url}/status", timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            assert data["status"] == "waiting"
            assert "<svg" in data["svg"]
        with urllib.request.urlopen(url, timeout=5) as resp:
            html = resp.read().decode("utf-8")
            assert "telegram-pro-mcp QR Login" in html
    finally:
        srv.stop()


def test_poll_and_tl_types_construct_cleanly() -> None:
    from telethon.tl import types

    poll = types.Poll(
        id=123456789,
        question=types.TextWithEntities(text="Test?", entities=[]),
        answers=[
            types.PollAnswer(text=types.TextWithEntities(text="Yes", entities=[]), option=b"0"),
            types.PollAnswer(text=types.TextWithEntities(text="No", entities=[]), option=b"1"),
        ],
        hash=0,
    )
    assert len(bytes(poll)) > 0


def test_web_ui_escapes_html() -> None:
    from telegram_pro_mcp.web_ui import _build_html

    cfg = Config(
        api_id=12345,
        api_hash="hash<script>alert(1)</script>",
        default_account="acc<b>bad</b>",
        transport="stdio<svg>",
    )
    rendered = _build_html(cfg, ["acc<b>bad</b>"])
    assert "<script>alert(1)</script>" not in rendered
    assert "<b>bad</b>" not in rendered
    assert "<svg>" not in rendered
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered


def test_raw_mtproto_type_validation_and_coercion() -> None:
    from telethon.tl import types

    from telegram_pro_mcp.tools.raw_mtproto import _build_tl_type

    with pytest.raises(ValueError):
        _build_tl_type({"_": "os"})
    with pytest.raises(ValueError):
        _build_tl_type({"_": "int"})

    emoji = _build_tl_type(
        {"_": "ReactionCustomEmoji", "document_id": "5000000000000000001"}
    )
    assert isinstance(emoji, types.ReactionCustomEmoji)
    assert emoji.document_id == 5000000000000000001


@pytest.mark.asyncio
async def test_raw_mtproto_rejects_invalid_namespace_and_request() -> None:
    cfg = Config(api_id=12345, api_hash="test_hash")
    mcp = create_server(cfg)

    for bad_method in ("os.system", "messages.NotARealRequest"):
        res = await _maybe_await(
            mcp.call_tool("mtproto_invoke", {"method": bad_method, "params": {}})
        )
        text = res[0].text if isinstance(res, list) else res.content[0].text
        payload = json.loads(text)
        assert payload["ok"] is False

