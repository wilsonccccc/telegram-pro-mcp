"""Bulk Operations: Inactive Chat Finder, Bulk Archive/Mute, and Clean Message Copying."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from telethon.tl import functions, types
from telethon.utils import get_peer_id

from ..client import ClientManager
from ..compat import MCPServer
from ..helpers import format_entity_summary, format_error, ok_json, resolve_entity


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def find_inactive_chats(
        days_inactive: int = 90,
        chat_type: str | None = "channel",
        limit: int = 150,
        account: str | None = None,
    ) -> str:
        """Find dead or inactive channels/groups that have had no messages for at least N days."""
        try:
            client = await manager.get_client(account)
            cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, days_inactive))
            dialogs = await client.get_dialogs(limit=limit)
            inactive: list[dict[str, Any]] = []
            for d in dialogs:
                summary = format_entity_summary(d.entity)
                if chat_type and summary.get("type") != chat_type.lower():
                    continue
                last_date = d.date
                if last_date and last_date < cutoff:
                    summary["last_message_date"] = last_date
                    summary["days_since_last_message"] = (datetime.now(timezone.utc) - last_date).days
                    inactive.append(summary)
            inactive.sort(key=lambda x: x.get("days_since_last_message", 0), reverse=True)
            return ok_json(days_inactive=days_inactive, count=len(inactive), chats=inactive)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def bulk_archive_chats(
        chat_ids: list[int | str],
        archive: bool = True,
        account: str | None = None,
    ) -> str:
        """Archive or unarchive multiple chats/channels in a single batch call."""
        try:
            manager.config.ensure_write_allowed("bulk_archive_chats")
            client = await manager.get_client(account)
            folder_peers = []
            resolved_ids = []
            for cid in chat_ids:
                ent = await resolve_entity(client, cid)
                pid = get_peer_id(ent)
                manager.config.ensure_chat_allowed(pid)
                resolved_ids.append(pid)
                folder_peers.append(
                    types.InputFolderPeer(
                        peer=await client.get_input_entity(ent),
                        folder_id=1 if archive else 0,
                    )
                )
            res = await client(functions.folders.EditPeerFoldersRequest(folder_peers=folder_peers))
            return ok_json(archived=archive, count=len(resolved_ids), chat_ids=resolved_ids, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def bulk_mute_chats(
        chat_ids: list[int | str],
        mute: bool = True,
        account: str | None = None,
    ) -> str:
        """Mute or unmute notifications for multiple chats/channels at once."""
        try:
            manager.config.ensure_write_allowed("bulk_mute_chats")
            client = await manager.get_client(account)
            mute_until = 2147483647 if mute else 0
            entities = []
            for cid in chat_ids:
                ent = await resolve_entity(client, cid)
                pid = get_peer_id(ent)
                manager.config.ensure_chat_allowed(pid)
                entities.append((ent, pid))
            updated = []
            for ent, pid in entities:
                await client(
                    functions.account.UpdateNotifySettingsRequest(
                        peer=types.InputNotifyPeer(peer=await client.get_input_entity(ent)),
                        settings=types.InputPeerNotifySettings(mute_until=mute_until),
                    )
                )
                updated.append(pid)
            return ok_json(muted=mute, count=len(updated), chat_ids=updated)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def copy_messages(
        from_chat_id: int | str,
        to_chat_id: int | str,
        message_ids: list[int],
        silent: bool = False,
        account: str | None = None,
    ) -> str:
        """Copy messages from one chat/channel to another WITHOUT the 'Forwarded from' header."""
        try:
            manager.config.ensure_write_allowed("copy_messages")
            client = await manager.get_client(account)
            src = await resolve_entity(client, from_chat_id)
            dst = await resolve_entity(client, to_chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(dst))

            copied = await client.forward_messages(
                dst, message_ids, src, drop_author=True, silent=silent
            )
            ids = [
                m.id
                for m in (copied if isinstance(copied, list) else [copied])
                if m is not None
            ]
            return ok_json(
                from_chat_id=get_peer_id(src),
                to_chat_id=get_peer_id(dst),
                copied_ids=ids,
            )
        except Exception as exc:
            return format_error(exc)
