"""Entity resolution, JSON serialization, and error formatting helpers."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from telethon import TelegramClient
from telethon.errors import FloodWaitError, RPCError
from telethon.tl.types import Channel, Chat, User
from telethon.utils import get_peer_id


def parse_chat_ref(chat_id: int | str) -> int | str:
    """Normalize a chat identifier (numeric string, int, 'me', or @username)."""
    if isinstance(chat_id, int):
        return chat_id
    s = str(chat_id).strip()
    if s.lower() == "me":
        return "me"
    if s.lstrip("-").isdigit():
        return int(s)
    return s.lstrip("@")


async def resolve_entity(client: TelegramClient, chat_id: int | str) -> Any:
    """Resolve a chat/channel/user identifier to a Telethon entity."""
    ref = parse_chat_ref(chat_id)
    try:
        return await client.get_entity(ref)
    except ValueError:
        await client.get_dialogs(limit=150)
        return await client.get_entity(ref)


async def resolve_input_entity(client: TelegramClient, chat_id: int | str) -> Any:
    """Resolve a chat/channel/user identifier to a Telethon InputPeer/InputChannel."""
    entity = await resolve_entity(client, chat_id)
    return await client.get_input_entity(entity)


def format_entity_summary(entity: Any) -> dict[str, Any]:
    """Return a compact, clean summary dictionary for a User, Chat, or Channel."""
    if isinstance(entity, User):
        name = " ".join(p for p in [entity.first_name, entity.last_name] if p) or "Unknown"
        return {
            "id": entity.id,
            "type": "bot" if entity.bot else "user",
            "name": name,
            "username": entity.username,
            "phone": getattr(entity, "phone", None),
            "premium": bool(getattr(entity, "premium", False)),
        }
    if isinstance(entity, Channel):
        return {
            "id": get_peer_id(entity),
            "raw_id": entity.id,
            "type": "supergroup" if entity.megagroup else "channel",
            "title": entity.title,
            "username": entity.username,
            "broadcast": bool(entity.broadcast),
            "megagroup": bool(entity.megagroup),
            "forum": bool(getattr(entity, "forum", False)),
            "noforwards": bool(getattr(entity, "noforwards", False)),
        }
    if isinstance(entity, Chat):
        return {
            "id": get_peer_id(entity),
            "raw_id": entity.id,
            "type": "group",
            "title": entity.title,
            "participants_count": getattr(entity, "participants_count", None),
        }
    return {"raw": str(entity)}


def _json_default(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, bytes):
        return f"<{len(obj)} bytes>"
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    return str(obj)


def to_json(data: Any) -> str:
    """Serialize any result cleanly to UTF-8 JSON."""
    return json.dumps(data, ensure_ascii=False, indent=2, default=_json_default)


def ok_json(**payload: Any) -> str:
    return to_json({"ok": True, **payload})


def format_error(exc: Exception) -> str:
    """Return a structured JSON error message for MCP tool responses."""
    if isinstance(exc, FloodWaitError):
        return to_json(
            {
                "ok": False,
                "error": "FLOOD_WAIT",
                "retry_after_seconds": exc.seconds,
                "message": f"Telegram rate limit hit. Retry after {exc.seconds} seconds.",
            }
        )
    if isinstance(exc, RPCError):
        return to_json(
            {
                "ok": False,
                "error": exc.__class__.__name__,
                "code": getattr(exc, "code", None),
                "message": str(exc),
            }
        )
    return to_json(
        {
            "ok": False,
            "error": exc.__class__.__name__,
            "message": str(exc),
        }
    )
