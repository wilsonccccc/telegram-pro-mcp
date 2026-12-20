"""Chat History Backup / Export (JSON & Markdown) and Unread Digest tools."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from telethon.utils import get_peer_id

from ..client import ClientManager
from ..compat import MCPServer
from ..helpers import format_entity_summary, format_error, ok_json, resolve_entity


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def export_chat_history(
        chat_id: int | str,
        output_path: str,
        limit: int = 200,
        format: str = "markdown",
        account: str | None = None,
    ) -> str:
        """Export a channel or chat's message history to a local Markdown (.md) or JSON (.json) file."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            summary = format_entity_summary(entity)
            msgs = await client.get_messages(entity, limit=max(1, min(5000, limit)))

            out = Path(output_path).expanduser()
            out.parent.mkdir(parents=True, exist_ok=True)

            records: list[dict[str, Any]] = [
                {
                    "id": m.id,
                    "date": m.date.isoformat() if m.date else None,
                    "sender_id": getattr(m, "sender_id", None),
                    "views": getattr(m, "views", None),
                    "text": m.text or "",
                    "has_media": bool(m.media),
                }
                for m in reversed(msgs)
            ]

            fmt = format.strip().lower()
            if fmt == "json":
                out.write_text(
                    json.dumps({"chat": summary, "messages": records}, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
            else:
                title = summary.get("title") or summary.get("name") or str(chat_id)
                lines = [f"# {title} — Export ({len(records)} messages)\n"]
                for r in records:
                    header = f"### #{r['id']} · {r['date'] or ''}"
                    if r["views"] is not None:
                        header += f" · 👁 {r['views']}"
                    lines.append(header)
                    lines.append(r["text"] or "_[media/empty]_")
                    lines.append("")
                out.write_text("\n".join(lines), encoding="utf-8")

            return ok_json(
                chat_id=get_peer_id(entity),
                exported_count=len(records),
                format=fmt,
                output_path=str(out.resolve()),
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def get_unread_digest(
        max_chats: int = 15,
        messages_per_chat: int = 5,
        include_muted: bool = False,
        account: str | None = None,
    ) -> str:
        """Build a structured digest of all unread chats and their latest unread messages."""
        try:
            client = await manager.get_client(account)
            dialogs = await client.get_dialogs(limit=150)
            digest: list[dict[str, Any]] = []
            for d in dialogs:
                if d.unread_count <= 0:
                    continue
                mute_until = getattr(getattr(d.dialog, "notify_settings", None), "mute_until", None)
                is_muted = isinstance(mute_until, datetime) and mute_until > datetime.now(timezone.utc)
                if is_muted and not include_muted:
                    continue
                recent = await client.get_messages(
                    d.entity, limit=min(d.unread_count, messages_per_chat)
                )
                digest.append(
                    {
                        "chat": format_entity_summary(d.entity),
                        "unread_count": d.unread_count,
                        "latest_messages": [
                            {
                                "id": m.id,
                                "date": m.date,
                                "sender_id": getattr(m, "sender_id", None),
                                "text": (m.text or "")[:400],
                            }
                            for m in recent
                        ],
                    }
                )
                if len(digest) >= max_chats:
                    break
            return ok_json(unread_chats=len(digest), digest=digest)
        except Exception as exc:
            return format_error(exc)
