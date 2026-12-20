"""Telegram Boost management tools (Boost status, boosters list, apply boosts)."""

from __future__ import annotations

from ..compat import MCPServer
from telethon.tl import functions
from telethon.utils import get_peer_id

from ..client import ClientManager
from ..helpers import format_error, ok_json, resolve_entity, resolve_input_entity


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def get_boost_status(
        chat_id: int | str,
        account: str | None = None,
    ) -> str:
        """Get a channel or supergroup's Boost level, total boosts, next level threshold, and boost URL."""
        try:
            client = await manager.get_client(account)
            input_peer = await resolve_input_entity(client, chat_id)
            st = await client(functions.premium.GetBoostsStatusRequest(peer=input_peer))
            return ok_json(
                level=st.level,
                boosts=st.boosts,
                current_level_boosts=st.current_level_boosts,
                next_level_boosts=st.next_level_boosts,
                boost_url=st.boost_url,
                my_boost=bool(getattr(st, "my_boost", False)),
                my_boost_slots=getattr(st, "my_boost_slots", None),
                premium_audience=getattr(st, "premium_audience", None),
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_boosters(
        chat_id: int | str,
        gifts_only: bool = False,
        limit: int = 50,
        account: str | None = None,
    ) -> str:
        """List users who have boosted a channel/supergroup and when their boosts expire."""
        try:
            client = await manager.get_client(account)
            input_peer = await resolve_input_entity(client, chat_id)
            res = await client(
                functions.premium.GetBoostsListRequest(
                    peer=input_peer,
                    offset="",
                    limit=limit,
                    gifts=gifts_only,
                )
            )
            users_map = {u.id: u for u in getattr(res, "users", [])}
            boosters = []
            for b in getattr(res, "boosts", []):
                u = users_map.get(getattr(b, "user_id", None))
                boosters.append(
                    {
                        "id": b.id,
                        "user_id": getattr(b, "user_id", None),
                        "username": getattr(u, "username", None) if u else None,
                        "name": (
                            " ".join(p for p in [u.first_name, u.last_name] if p)
                            if u
                            else None
                        ),
                        "date": b.date,
                        "expires": b.expires,
                        "multiplier": getattr(b, "multiplier", 1),
                        "gift": bool(getattr(b, "gift", False)),
                        "giveaway": bool(getattr(b, "giveaway", False)),
                    }
                )
            return ok_json(total=getattr(res, "count", len(boosters)), boosters=boosters)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def get_my_boosts(account: str | None = None) -> str:
        """List all of your account's Telegram Premium boost slots and which channels they boost."""
        try:
            client = await manager.get_client(account)
            res = await client(functions.premium.GetMyBoostsRequest())
            slots = [
                {
                    "slot": mb.slot,
                    "peer": getattr(mb, "peer", None),
                    "date": getattr(mb, "date", None),
                    "expires": getattr(mb, "expires", None),
                    "cooldown_until_date": getattr(mb, "cooldown_until_date", None),
                }
                for mb in getattr(res, "my_boosts", [])
            ]
            return ok_json(count=len(slots), slots=slots)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def apply_boost(
        chat_id: int | str,
        slots: list[int] | None = None,
        account: str | None = None,
    ) -> str:
        """Apply one or more of your Premium boost slots to a target channel or supergroup."""
        try:
            manager.config.ensure_write_allowed("apply_boost")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)

            res = await client(
                functions.premium.ApplyBoostRequest(
                    peer=input_peer,
                    slots=slots,
                )
            )
            return ok_json(chat_id=get_peer_id(entity), slots=slots, result=res)
        except Exception as exc:
            return format_error(exc)
