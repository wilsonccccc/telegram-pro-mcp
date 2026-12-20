"""MCP server assembly registering all 14 Telegram Pro tool suites, prompts & resources."""

from __future__ import annotations

from contextlib import asynccontextmanager
import inspect
from typing import Any, AsyncIterator

from .client import ClientManager
from .compat import MCPServer
from .config import Config
from .helpers import to_json
from .tools import (
    account,
    appearance,
    boosts,
    bulk,
    channels,
    events,
    export,
    interactive,
    join_requests,
    messages,
    organization,
    raw_mtproto,
    stars,
    stories,
)


def _register_prompts_and_resources(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.resource("telegram://accounts")
    async def resource_accounts() -> str:
        """List saved local Telegram accounts and configuration state."""
        return to_json(
            {
                "default_account": manager.config.default_account,
                "local_accounts": manager.list_local_accounts(),
                "read_only": manager.config.read_only,
                "raw_mtproto_enabled": manager.config.allow_raw_mtproto,
            }
        )

    @mcp.prompt()
    def channel_audit(chat_id: str) -> str:
        """Run a full health, admin, boost, and join-request audit on a Telegram channel."""
        return (
            f"Perform a comprehensive audit of Telegram channel `{chat_id}`:\n"
            "1. Call `get_chat_info`, `get_boost_status`, and `get_channel_stats`.\n"
            "2. Call `list_admins` and check if any bots have `invite_users` enabled.\n"
            "3. Call `list_join_requests` and `list_invite_links`.\n"
            "4. Summarize subscriber growth, boost level, unlocked features, and any admin/link risks."
        )

    @mcp.prompt()
    def boost_makeover(chat_id: str, theme: str = "dark blue ocean") -> str:
        """Design and apply a cohesive Boost Level appearance makeover for a channel."""
        return (
            f"Customize Telegram channel `{chat_id}` with a `{theme}` theme:\n"
            "1. Check `get_boost_status` to see which appearance tiers (Lv.1–10) are unlocked.\n"
            "2. Call `list_custom_emoji_packs` to find fitting custom emoji document IDs.\n"
            "3. Propose accent color, profile cover color/logo, emoji status badge, and custom reactions.\n"
            "4. Wait for confirmation before applying `set_channel_color`, `set_channel_emoji_status`, and `set_channel_reactions`."
        )

    @mcp.prompt()
    def daily_unread_brief() -> str:
        """Summarize all unread Telegram messages prioritized by urgency."""
        return (
            "Call `get_unread_digest` (exclude muted chats by default) and organize the unread "
            "messages into: Urgent Action Items, Channel/Group Highlights, and Low Priority."
        )


def create_server(config: Config | None = None) -> MCPServer:
    """Create and configure the MCP server with all Telegram tool modules, prompts, and resources."""
    cfg = config or Config.from_env()
    manager = ClientManager(cfg)

    kwargs: dict[str, Any] = {
        "name": "telegram-pro-mcp",
        "instructions": (
            "Full-spectrum Telegram MTProto MCP server. Supports Stories, Channel Boosts & "
            "Appearance (colors, covers, emoji status, wallpaper, custom reactions, photos), "
            "Join Requests, Channels/Groups/Forums, Messaging/Media/Scheduling, Real-Time Events, "
            "Chat Export & Unread Digest, Polls & Inline Bot Buttons, Folders/Contacts, "
            "Multi-Account, and a Universal Raw MTProto Engine (mtproto_search_methods + mtproto_invoke)."
        ),
    }
    init_params = inspect.signature(MCPServer.__init__).parameters
    if "host" in init_params:
        kwargs["host"] = cfg.host
    if "port" in init_params:
        kwargs["port"] = cfg.port
    if "lifespan" in init_params:

        @asynccontextmanager
        async def _lifespan(_server: Any) -> AsyncIterator[None]:
            try:
                yield
            finally:
                await manager.disconnect_all()

        kwargs["lifespan"] = _lifespan

    mcp = MCPServer(**kwargs)

    for module in (
        stories,
        appearance,
        boosts,
        join_requests,
        channels,
        messages,
        interactive,
        account,
        organization,
        events,
        export,
        stars,
        bulk,
        raw_mtproto,
    ):
        module.register(mcp, manager)

    _register_prompts_and_resources(mcp, manager)
    return mcp
