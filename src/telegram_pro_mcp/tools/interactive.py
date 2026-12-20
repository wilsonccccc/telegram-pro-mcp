"""Polls, Quizzes, Inline Bot Buttons & Inline Query tools."""

from __future__ import annotations

import secrets
from typing import Any

from ..compat import MCPServer
from telethon.tl import functions, types
from telethon.utils import get_peer_id

from ..client import ClientManager
from ..helpers import format_error, ok_json, resolve_entity


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def create_poll(
        chat_id: int | str,
        question: str,
        options: list[str],
        multiple_choice: bool = False,
        quiz: bool = False,
        correct_option_index: int | None = None,
        public_voters: bool = False,
        silent: bool = False,
        account: str | None = None,
    ) -> str:
        """Create a native Telegram Poll or Quiz in a channel or group."""
        try:
            manager.config.ensure_write_allowed("create_poll")
            if len(options) < 2 or len(options) > 10:
                raise ValueError("Polls require between 2 and 10 options.")

            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))

            answers = [
                types.PollAnswer(
                    text=types.TextWithEntities(text=opt, entities=[]),
                    option=str(i).encode("utf-8"),
                )
                for i, opt in enumerate(options)
            ]
            poll = types.Poll(
                id=secrets.randbits(63),
                question=types.TextWithEntities(text=question, entities=[]),
                answers=answers,
                hash=0,
                multiple_choice=multiple_choice and not quiz,
                quiz=quiz,
                public_voters=public_voters,
            )
            correct = (
                [str(correct_option_index).encode("utf-8")]
                if quiz and correct_option_index is not None
                else None
            )
            media = types.InputMediaPoll(poll=poll, correct_answers=correct)
            sent = await client.send_file(entity, file=media, silent=silent)
            return ok_json(chat_id=get_peer_id(entity), message_id=sent.id)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def vote_poll(
        chat_id: int | str,
        message_id: int,
        option_indices: list[int],
        account: str | None = None,
    ) -> str:
        """Vote on an active poll by 0-based option indices."""
        try:
            manager.config.ensure_write_allowed("vote_poll")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            msg = await client.get_messages(entity, ids=message_id)
            if not msg or not isinstance(msg.media, types.MessageMediaPoll):
                raise ValueError(f"Message {message_id} is not a poll.")
            chosen = [msg.media.poll.answers[i].option for i in option_indices]
            res = await client(
                functions.messages.SendVoteRequest(
                    peer=await client.get_input_entity(entity),
                    msg_id=message_id,
                    options=chosen,
                )
            )
            return ok_json(chat_id=get_peer_id(entity), message_id=message_id, voted=option_indices, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_inline_buttons(
        chat_id: int | str,
        message_id: int | None = None,
        account: str | None = None,
    ) -> str:
        """Inspect all inline buttons on a bot/channel message (returns index, text, and URL)."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            if message_id is not None:
                msg = await client.get_messages(entity, ids=message_id)
            else:
                msgs = await client.get_messages(entity, limit=15)
                msg = next((m for m in msgs if m.buttons), None)
            if not msg or not msg.buttons:
                return ok_json(message_id=getattr(msg, "id", None), buttons=[])

            flat: list[dict[str, Any]] = []
            idx = 0
            for r, row in enumerate(msg.buttons):
                for c, btn in enumerate(row):
                    flat.append(
                        {
                            "index": idx,
                            "row": r,
                            "col": c,
                            "text": btn.text,
                            "url": getattr(btn, "url", None),
                            "has_callback": bool(getattr(btn, "data", None)),
                        }
                    )
                    idx += 1
            return ok_json(message_id=msg.id, text=msg.text, buttons=flat)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def press_inline_button(
        chat_id: int | str,
        message_id: int,
        button_index: int | None = None,
        button_text: str | None = None,
        account: str | None = None,
    ) -> str:
        """Click an inline callback button by 0-based index or exact button text."""
        try:
            manager.config.ensure_write_allowed("press_inline_button")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            msg = await client.get_messages(entity, ids=message_id)
            if not msg or not msg.buttons:
                raise ValueError(f"Message {message_id} has no inline buttons.")

            flat = [btn for row in msg.buttons for btn in row]
            target_idx = button_index
            if target_idx is None and button_text is not None:
                for i, btn in enumerate(flat):
                    if btn.text.strip().lower() == button_text.strip().lower():
                        target_idx = i
                        break
            if target_idx is None or target_idx < 0 or target_idx >= len(flat):
                raise ValueError("Button not found. Provide a valid button_index or button_text.")

            btn = flat[target_idx]
            if getattr(btn, "url", None):
                return ok_json(kind="url", text=btn.text, url=btn.url)
            answer = await msg.click(target_idx)
            return ok_json(
                kind="callback",
                text=btn.text,
                response=getattr(answer, "message", None) if answer else "Pressed",
                alert=bool(getattr(answer, "alert", False)) if answer else False,
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def inline_bot_query(
        bot_username: str,
        query: str = "",
        chat_id: int | str = "me",
        limit: int = 10,
        account: str | None = None,
    ) -> str:
        """Run an inline bot query (e.g., @gif, @vid, or custom inline bots) and list results."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            results = await client.inline_query(bot_username.lstrip("@"), query, entity=entity)
            items = [
                {
                    "index": i,
                    "title": r.title,
                    "description": r.description,
                    "type": r.type,
                }
                for i, r in enumerate(results[:limit])
            ]
            return ok_json(bot=bot_username, count=len(items), results=items)
        except Exception as exc:
            return format_error(exc)
