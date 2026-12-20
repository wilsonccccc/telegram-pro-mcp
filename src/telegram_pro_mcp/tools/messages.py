"""Messaging, Scheduling, Media Upload/Download, Reactions, Search & Draft tools."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..compat import MCPServer
from telethon.tl import functions, types
from telethon.utils import get_peer_id

from ..client import ClientManager
from ..helpers import format_error, ok_json, resolve_entity


def _format_message(m: Any) -> dict[str, Any]:
    return {
        "id": m.id,
        "date": m.date,
        "sender_id": getattr(m, "sender_id", None),
        "text": m.text or "",
        "views": getattr(m, "views", None),
        "forwards": getattr(m, "forwards", None),
        "reply_to_msg_id": getattr(m, "reply_to_msg_id", None),
        "pinned": bool(getattr(m, "pinned", False)),
        "has_media": bool(m.media),
        "media_type": m.media.__class__.__name__ if m.media else None,
    }


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def get_messages(
        chat_id: int | str,
        limit: int = 20,
        offset_id: int = 0,
        topic_id: int | None = None,
        account: str | None = None,
    ) -> str:
        """Read recent messages from a chat, channel, or forum topic."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            kwargs: dict[str, Any] = {"limit": limit, "offset_id": offset_id}
            if topic_id is not None:
                kwargs["reply_to"] = topic_id
            msgs = await client.get_messages(entity, **kwargs)
            return ok_json(count=len(msgs), messages=[_format_message(m) for m in msgs])
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def search_messages(
        query: str,
        chat_id: int | str | None = None,
        limit: int = 25,
        account: str | None = None,
    ) -> str:
        """Search messages inside a specific chat, or globally across all chats if chat_id is None."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id) if chat_id is not None else None
            msgs = await client.get_messages(entity, limit=limit, search=query)
            return ok_json(
                count=len(msgs),
                messages=[
                    {**_format_message(m), "chat_id": getattr(m, "chat_id", None)}
                    for m in msgs
                ],
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def send_message(
        chat_id: int | str,
        message: str,
        parse_mode: str | None = "html",
        reply_to: int | None = None,
        silent: bool = False,
        schedule_minutes: int | None = None,
        link_preview: bool = True,
        account: str | None = None,
    ) -> str:
        """Send a text message (supports HTML/Markdown, replies, silent delivery, and scheduling)."""
        try:
            manager.config.ensure_write_allowed("send_message")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))

            schedule_dt = (
                datetime.now(timezone.utc) + timedelta(minutes=schedule_minutes)
                if schedule_minutes
                else None
            )
            sent = await client.send_message(
                entity,
                message,
                parse_mode=parse_mode,
                reply_to=reply_to,
                silent=silent,
                schedule=schedule_dt,
                link_preview=link_preview,
            )
            return ok_json(
                chat_id=get_peer_id(entity),
                message_id=sent.id,
                scheduled=bool(schedule_dt),
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_scheduled_messages(
        chat_id: int | str,
        account: str | None = None,
    ) -> str:
        """List all queued scheduled messages in a chat or channel."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            res = await client(
                functions.messages.GetScheduledHistoryRequest(
                    peer=await client.get_input_entity(entity), hash=0
                )
            )
            msgs = [_format_message(m) for m in getattr(res, "messages", [])]
            return ok_json(count=len(msgs), scheduled_messages=msgs)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def delete_scheduled_messages(
        chat_id: int | str,
        message_ids: list[int],
        account: str | None = None,
    ) -> str:
        """Cancel and delete one or more scheduled messages by ID."""
        try:
            manager.config.ensure_write_allowed("delete_scheduled_messages")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            res = await client(
                functions.messages.DeleteScheduledMessagesRequest(
                    peer=await client.get_input_entity(entity), id=message_ids
                )
            )
            return ok_json(deleted_ids=message_ids, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def edit_message(
        chat_id: int | str,
        message_id: int,
        new_text: str,
        parse_mode: str | None = "html",
        account: str | None = None,
    ) -> str:
        """Edit the text or caption of an existing message."""
        try:
            manager.config.ensure_write_allowed("edit_message")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            edited = await client.edit_message(
                entity, message_id, new_text, parse_mode=parse_mode
            )
            return ok_json(chat_id=get_peer_id(entity), message_id=edited.id, edited=True)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def delete_messages(
        chat_id: int | str,
        message_ids: list[int],
        revoke: bool = True,
        account: str | None = None,
    ) -> str:
        """Delete one or more messages from a chat or channel."""
        try:
            manager.config.ensure_write_allowed("delete_messages")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            await client.delete_messages(entity, message_ids, revoke=revoke)
            return ok_json(chat_id=get_peer_id(entity), deleted_ids=message_ids)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def forward_messages(
        from_chat_id: int | str,
        to_chat_id: int | str,
        message_ids: list[int],
        drop_author: bool = False,
        silent: bool = False,
        account: str | None = None,
    ) -> str:
        """Forward messages between chats (set drop_author=True to copy without forward header)."""
        try:
            manager.config.ensure_write_allowed("forward_messages")
            client = await manager.get_client(account)
            src = await resolve_entity(client, from_chat_id)
            dst = await resolve_entity(client, to_chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(dst))
            forwarded = await client.forward_messages(
                dst, message_ids, src, drop_author=drop_author, silent=silent
            )
            ids = [
                m.id
                for m in (forwarded if isinstance(forwarded, list) else [forwarded])
                if m is not None
            ]
            return ok_json(to_chat_id=get_peer_id(dst), forwarded_ids=ids)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def pin_message(
        chat_id: int | str,
        message_id: int,
        notify: bool = False,
        account: str | None = None,
    ) -> str:
        """Pin a message in a chat or channel."""
        try:
            manager.config.ensure_write_allowed("pin_message")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            await client.pin_message(entity, message_id, notify=notify)
            return ok_json(chat_id=get_peer_id(entity), pinned_message_id=message_id)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def unpin_message(
        chat_id: int | str,
        message_id: int | None = None,
        account: str | None = None,
    ) -> str:
        """Unpin a specific message, or unpin all messages if message_id is None."""
        try:
            manager.config.ensure_write_allowed("unpin_message")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            await client.unpin_message(entity, message_id)
            return ok_json(chat_id=get_peer_id(entity), unpinned=message_id or "all")
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def send_media(
        chat_id: int | str,
        file_paths: list[str],
        caption: str = "",
        parse_mode: str | None = "html",
        force_document: bool = False,
        voice_note: bool = False,
        silent: bool = False,
        reply_to: int | None = None,
        account: str | None = None,
    ) -> str:
        """Send a single photo/video/document/voice note or a multi-file media album."""
        try:
            manager.config.ensure_write_allowed("send_media")
            paths = [Path(p).expanduser() for p in file_paths]
            if not paths:
                raise ValueError("file_paths must not be empty.")
            for p in paths:
                if not p.is_file():
                    raise FileNotFoundError(f"Media file not found: {p}")

            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))

            target: Any = str(paths[0]) if len(paths) == 1 else [str(p) for p in paths]
            sent = await client.send_file(
                entity,
                target,
                caption=caption or None,
                parse_mode=parse_mode,
                force_document=force_document,
                voice_note=voice_note,
                silent=silent,
                reply_to=reply_to,
            )
            ids = [
                m.id
                for m in (sent if isinstance(sent, list) else [sent])
                if m is not None
            ]
            return ok_json(chat_id=get_peer_id(entity), message_ids=ids)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def download_media(
        chat_id: int | str,
        message_id: int,
        output_dir: str = "./downloads",
        account: str | None = None,
    ) -> str:
        """Download media attached to a specific message to a local directory."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            msg = await client.get_messages(entity, ids=message_id)
            if not msg or not msg.media:
                raise ValueError(f"Message {message_id} has no downloadable media.")
            out = Path(output_dir).expanduser()
            out.mkdir(parents=True, exist_ok=True)
            saved = await client.download_media(msg, file=str(out))
            if saved is None:
                raise RuntimeError(f"Failed to download media for message {message_id}.")
            return ok_json(message_id=message_id, saved_path=str(saved))
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def react_to_message(
        chat_id: int | str,
        message_id: int,
        emoji: str | None = "👍",
        custom_emoji_id: int | str | None = None,
        big: bool = False,
        account: str | None = None,
    ) -> str:
        """Add or remove (emoji=None and custom_emoji_id=None) a standard or custom emoji reaction."""
        try:
            manager.config.ensure_write_allowed("react_to_message")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))

            if custom_emoji_id is not None:
                reactions = [types.ReactionCustomEmoji(document_id=int(custom_emoji_id))]
            elif emoji:
                reactions = [types.ReactionEmoji(emoticon=emoji)]
            else:
                reactions = []

            res = await client(
                functions.messages.SendReactionRequest(
                    peer=await client.get_input_entity(entity),
                    msg_id=message_id,
                    reaction=reactions,
                    big=big,
                )
            )
            return ok_json(chat_id=get_peer_id(entity), message_id=message_id, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def mark_as_read(
        chat_id: int | str,
        max_id: int = 0,
        account: str | None = None,
    ) -> str:
        """Mark messages in a chat or channel as read."""
        try:
            manager.config.ensure_write_allowed("mark_as_read")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            await client.send_read_acknowledge(entity, max_id=max_id)
            return ok_json(chat_id=get_peer_id(entity), marked_read=True)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def save_draft(
        chat_id: int | str,
        text: str = "",
        reply_to: int | None = None,
        account: str | None = None,
    ) -> str:
        """Save a message draft in a chat (pass empty text to clear the draft)."""
        try:
            manager.config.ensure_write_allowed("save_draft")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            reply = types.InputReplyToMessage(reply_to_msg_id=reply_to) if reply_to else None
            res = await client(
                functions.messages.SaveDraftRequest(
                    peer=await client.get_input_entity(entity),
                    message=text,
                    reply_to=reply,
                )
            )
            return ok_json(chat_id=get_peer_id(entity), saved=bool(res))
        except Exception as exc:
            return format_error(exc)
