"""Telegram Stars, Star Gifts & Native Voice-to-Text Transcription tools."""

from __future__ import annotations

from telethon.tl import functions
from telethon.utils import get_peer_id

from ..client import ClientManager
from ..compat import MCPServer
from ..helpers import format_error, ok_json, resolve_entity, resolve_input_entity


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def get_stars_status(
        peer: int | str = "me",
        account: str | None = None,
    ) -> str:
        """Get Telegram Stars balance, subscription summary, and recent history for your account or a channel."""
        try:
            client = await manager.get_client(account)
            input_peer = await resolve_input_entity(client, peer)
            res = await client(functions.payments.GetStarsStatusRequest(peer=input_peer))
            return ok_json(
                balance=getattr(res, "balance", None),
                history_count=len(getattr(res, "history", []) or []),
                subscriptions_count=len(getattr(res, "subscriptions", []) or []),
                result=res,
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def get_stars_transactions(
        peer: int | str = "me",
        inbound: bool = False,
        outbound: bool = False,
        limit: int = 20,
        account: str | None = None,
    ) -> str:
        """List Telegram Stars transactions for your account or a broadcast channel."""
        try:
            client = await manager.get_client(account)
            input_peer = await resolve_input_entity(client, peer)
            res = await client(
                functions.payments.GetStarsTransactionsRequest(
                    peer=input_peer,
                    inbound=inbound,
                    outbound=outbound,
                    offset="",
                    limit=limit,
                )
            )
            txs = [
                {
                    "id": t.id,
                    "stars": getattr(t, "stars", None),
                    "date": getattr(t, "date", None),
                    "peer": getattr(t, "peer", None),
                    "title": getattr(t, "title", None),
                    "description": getattr(t, "description", None),
                }
                for t in getattr(res, "history", []) or []
            ]
            return ok_json(balance=getattr(res, "balance", None), count=len(txs), transactions=txs)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_star_gifts(
        limit: int = 30,
        account: str | None = None,
    ) -> str:
        """List available Telegram Star Gifts and their Star prices & remaining supply."""
        try:
            client = await manager.get_client(account)
            res = await client(functions.payments.GetStarGiftsRequest(hash=0))
            gifts = [
                {
                    "id": str(g.id),
                    "stars": g.stars,
                    "limited": bool(getattr(g, "limited", False)),
                    "sold_out": bool(getattr(g, "sold_out", False)),
                    "availability_remains": getattr(g, "availability_remains", None),
                    "availability_total": getattr(g, "availability_total", None),
                }
                for g in (getattr(res, "gifts", []) or [])[:limit]
            ]
            return ok_json(count=len(gifts), gifts=gifts)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def transcribe_voice(
        chat_id: int | str,
        message_id: int,
        account: str | None = None,
    ) -> str:
        """Transcribe a voice or video note message to text using Telegram's native transcription API."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            res = await client(
                functions.messages.TranscribeAudioRequest(
                    peer=await client.get_input_entity(entity),
                    msg_id=message_id,
                )
            )
            tid = getattr(res, "transcription_id", None)
            return ok_json(
                chat_id=get_peer_id(entity),
                message_id=message_id,
                text=getattr(res, "text", ""),
                pending=bool(getattr(res, "pending", False)),
                transcription_id=str(tid) if tid is not None else None,
            )
        except Exception as exc:
            return format_error(exc)
