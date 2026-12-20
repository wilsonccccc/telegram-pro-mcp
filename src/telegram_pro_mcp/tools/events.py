"""Real-time event listeners: wait for incoming messages or channel join requests."""

from __future__ import annotations

import asyncio
from typing import Any

from telethon import events
from telethon.tl import types
from telethon.utils import get_peer_id

from ..client import ClientManager
from ..compat import MCPServer
from ..helpers import format_error, ok_json, resolve_entity


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def wait_for_new_message(
        chat_id: int | str | None = None,
        timeout_seconds: int = 30,
        contains: str | None = None,
        account: str | None = None,
    ) -> str:
        """Wait in real time for the next incoming message (in a specific chat or globally).

        Args:
            chat_id: Optional chat ID or @username to watch; None watches all chats.
            timeout_seconds: Max seconds to wait (1–120).
            contains: Optional case-insensitive substring filter.
            account: Optional account alias.
        """
        try:
            timeout = max(1, min(120, int(timeout_seconds)))
            client = await manager.get_client(account)
            target_entity = await resolve_entity(client, chat_id) if chat_id is not None else None
            target_peer_id = get_peer_id(target_entity) if target_entity is not None else None

            loop = asyncio.get_running_loop()
            fut: asyncio.Future[dict[str, Any]] = loop.create_future()

            async def _handler(ev: events.NewMessage.Event) -> None:
                if fut.done():
                    return
                text = ev.raw_text or ""
                if contains and contains.lower() not in text.lower():
                    return
                fut.set_result(
                    {
                        "chat_id": ev.chat_id,
                        "message_id": ev.id,
                        "sender_id": ev.sender_id,
                        "date": ev.date,
                        "text": text,
                        "has_media": bool(ev.media),
                    }
                )

            event_filter = events.NewMessage(chats=[target_peer_id] if target_peer_id else None)
            client.add_event_handler(_handler, event_filter)
            try:
                msg = await asyncio.wait_for(fut, timeout=timeout)
                return ok_json(received=True, message=msg)
            except asyncio.TimeoutError:
                return ok_json(received=False, timeout_seconds=timeout)
            finally:
                client.remove_event_handler(_handler, event_filter)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def wait_for_join_request(
        chat_id: int | str | None = None,
        timeout_seconds: int = 30,
        account: str | None = None,
    ) -> str:
        """Wait in real time for an incoming channel/group join request (UpdatePendingJoinRequests / BotChatInviteRequester)."""
        try:
            timeout = max(1, min(120, int(timeout_seconds)))
            client = await manager.get_client(account)
            target_peer_id = (
                get_peer_id(await resolve_entity(client, chat_id))
                if chat_id is not None
                else None
            )

            loop = asyncio.get_running_loop()
            fut: asyncio.Future[dict[str, Any]] = loop.create_future()

            async def _raw_handler(update: Any) -> None:
                if fut.done():
                    return
                if isinstance(update, types.UpdatePendingJoinRequests):
                    pid = get_peer_id(update.peer)
                    if target_peer_id is not None and pid != target_peer_id:
                        return
                    fut.set_result(
                        {
                            "chat_id": pid,
                            "requests_pending": update.requests_pending,
                            "recent_requesters": list(update.recent_requesters),
                        }
                    )

            event_filter = events.Raw()
            client.add_event_handler(_raw_handler, event_filter)
            try:
                data = await asyncio.wait_for(fut, timeout=timeout)
                return ok_json(received=True, join_request=data)
            except asyncio.TimeoutError:
                return ok_json(received=False, timeout_seconds=timeout)
            finally:
                client.remove_event_handler(_raw_handler, event_filter)
        except Exception as exc:
            return format_error(exc)
