"""Join Requests & Invite Links management tools."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..compat import MCPServer
from telethon.tl import functions, types
from telethon.utils import get_input_user, get_peer_id

from ..client import ClientManager
from ..helpers import format_error, ok_json, resolve_entity


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def list_join_requests(
        chat_id: int | str,
        invite_link: str | None = None,
        query: str | None = None,
        limit: int = 50,
        account: str | None = None,
    ) -> str:
        """List all pending subscriber/member join requests for a channel or group."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)

            res = await client(
                functions.messages.GetChatInviteImportersRequest(
                    peer=input_peer,
                    requested=True,
                    link=invite_link,
                    q=query,
                    offset_date=None,
                    offset_user=types.InputUserEmpty(),
                    limit=limit,
                )
            )
            users_map = {u.id: u for u in getattr(res, "users", [])}
            pending = []
            for imp in getattr(res, "importers", []):
                u = users_map.get(imp.user_id)
                pending.append(
                    {
                        "user_id": imp.user_id,
                        "username": getattr(u, "username", None) if u else None,
                        "name": (
                            " ".join(p for p in [u.first_name, u.last_name] if p)
                            if u
                            else None
                        ),
                        "date": imp.date,
                        "about": getattr(imp, "about", None),
                    }
                )
            return ok_json(total=getattr(res, "count", len(pending)), pending=pending)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def handle_join_request(
        chat_id: int | str,
        user_id: int | str,
        approved: bool = True,
        account: str | None = None,
    ) -> str:
        """Approve (approved=True) or decline (approved=False) a single pending join request."""
        try:
            manager.config.ensure_write_allowed("handle_join_request")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)
            input_user = get_input_user(await client.get_input_entity(await resolve_entity(client, user_id)))

            res = await client(
                functions.messages.HideChatJoinRequestRequest(
                    peer=input_peer,
                    user_id=input_user,
                    approved=approved,
                )
            )
            return ok_json(
                chat_id=get_peer_id(entity),
                user_id=user_id,
                approved=approved,
                result=res,
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def handle_all_join_requests(
        chat_id: int | str,
        approved: bool = True,
        invite_link: str | None = None,
        account: str | None = None,
    ) -> str:
        """Approve or decline ALL pending join requests in a channel/group at once."""
        try:
            manager.config.ensure_write_allowed("handle_all_join_requests")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)

            res = await client(
                functions.messages.HideAllChatJoinRequestsRequest(
                    peer=input_peer,
                    approved=approved,
                    link=invite_link,
                )
            )
            return ok_json(
                chat_id=get_peer_id(entity),
                approved=approved,
                invite_link=invite_link,
                result=res,
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def create_invite_link(
        chat_id: int | str,
        title: str | None = None,
        request_needed: bool = False,
        usage_limit: int | None = None,
        expire_hours: int | None = None,
        account: str | None = None,
    ) -> str:
        """Create a new invite link with optional admin approval, expiry, and usage limit."""
        try:
            manager.config.ensure_write_allowed("create_invite_link")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)

            expire_date = (
                datetime.now(timezone.utc) + timedelta(hours=expire_hours)
                if expire_hours
                else None
            )
            res = await client(
                functions.messages.ExportChatInviteRequest(
                    peer=input_peer,
                    title=title,
                    request_needed=request_needed,
                    usage_limit=usage_limit if not request_needed else None,
                    expire_date=expire_date,
                )
            )
            return ok_json(
                link=res.link,
                title=getattr(res, "title", None),
                request_needed=bool(getattr(res, "request_needed", False)),
                usage_limit=getattr(res, "usage_limit", None),
                expire_date=getattr(res, "expire_date", None),
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_invite_links(
        chat_id: int | str,
        revoked: bool = False,
        limit: int = 50,
        account: str | None = None,
    ) -> str:
        """List active or revoked invite links for a channel or group along with usage & pending counts."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)
            me = await client.get_me()

            res = await client(
                functions.messages.GetExportedChatInvitesRequest(
                    peer=input_peer,
                    admin_id=get_input_user(await client.get_input_entity(me)),
                    revoked=revoked,
                    limit=limit,
                )
            )
            links = [
                {
                    "link": inv.link,
                    "title": getattr(inv, "title", None),
                    "permanent": bool(getattr(inv, "permanent", False)),
                    "revoked": bool(getattr(inv, "revoked", False)),
                    "request_needed": bool(getattr(inv, "request_needed", False)),
                    "usage": getattr(inv, "usage", 0),
                    "usage_limit": getattr(inv, "usage_limit", None),
                    "requested": getattr(inv, "requested", 0),
                    "expire_date": getattr(inv, "expire_date", None),
                }
                for inv in getattr(res, "invites", [])
            ]
            return ok_json(total=getattr(res, "count", len(links)), links=links)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def revoke_invite_link(
        chat_id: int | str,
        invite_link: str,
        account: str | None = None,
    ) -> str:
        """Revoke an existing invite link so it can no longer be used."""
        try:
            manager.config.ensure_write_allowed("revoke_invite_link")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)

            res = await client(
                functions.messages.EditExportedChatInviteRequest(
                    peer=input_peer,
                    link=invite_link,
                    revoked=True,
                )
            )
            return ok_json(revoked=True, link=invite_link, result=res)
        except Exception as exc:
            return format_error(exc)
