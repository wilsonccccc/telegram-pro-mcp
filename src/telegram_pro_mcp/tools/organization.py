"""Chat Folders, Dialog Organization, Contacts, Custom Emojis & Sticker Sets tools."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from ..compat import MCPServer
from telethon.tl import functions, types
from telethon.utils import get_peer_id

from ..client import ClientManager
from ..helpers import format_entity_summary, format_error, ok_json, resolve_entity


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def list_folders(account: str | None = None) -> str:
        """List all Telegram chat folders (DialogFilters) and their IDs."""
        try:
            client = await manager.get_client(account)
            res = await client(functions.messages.GetDialogFiltersRequest())
            filters = getattr(res, "filters", res)
            items = []
            for f in filters:
                if isinstance(f, (types.DialogFilter, types.DialogFilterChatlist)):
                    title = getattr(f.title, "text", str(f.title))
                    items.append(
                        {
                            "id": f.id,
                            "title": title,
                            "type": f.__class__.__name__,
                            "include_count": len(getattr(f, "include_peers", [])),
                            "pinned_count": len(getattr(f, "pinned_peers", [])),
                        }
                    )
            return ok_json(count=len(items), folders=items)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def create_or_update_folder(
        folder_id: int,
        title: str,
        include_chats: list[int | str],
        exclude_muted: bool = False,
        exclude_read: bool = False,
        exclude_archived: bool = True,
        account: str | None = None,
    ) -> str:
        """Create or update a Telegram chat folder (folder_id must be >= 2)."""
        try:
            manager.config.ensure_write_allowed("create_or_update_folder")
            if folder_id < 2:
                raise ValueError("folder_id must be 2 or higher.")
            client = await manager.get_client(account)
            peers = [
                await client.get_input_entity(await resolve_entity(client, c))
                for c in include_chats
            ]
            filt = types.DialogFilter(
                id=folder_id,
                title=types.TextWithEntities(text=title, entities=[]),
                pinned_peers=[],
                include_peers=peers,
                exclude_peers=[],
                exclude_muted=exclude_muted,
                exclude_read=exclude_read,
                exclude_archived=exclude_archived,
            )
            res = await client(
                functions.messages.UpdateDialogFilterRequest(id=folder_id, filter=filt)
            )
            return ok_json(folder_id=folder_id, title=title, updated=bool(res))
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def delete_folder(
        folder_id: int,
        account: str | None = None,
    ) -> str:
        """Delete a Telegram chat folder by ID."""
        try:
            manager.config.ensure_write_allowed("delete_folder")
            client = await manager.get_client(account)
            res = await client(
                functions.messages.UpdateDialogFilterRequest(id=folder_id, filter=None)
            )
            return ok_json(folder_id=folder_id, deleted=bool(res))
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def archive_chat(
        chat_id: int | str,
        archive: bool = True,
        account: str | None = None,
    ) -> str:
        """Archive (archive=True) or unarchive (archive=False) a chat."""
        try:
            manager.config.ensure_write_allowed("archive_chat")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            res = await client(
                functions.folders.EditPeerFoldersRequest(
                    folder_peers=[
                        types.InputFolderPeer(
                            peer=await client.get_input_entity(entity),
                            folder_id=1 if archive else 0,
                        )
                    ]
                )
            )
            return ok_json(chat_id=get_peer_id(entity), archived=archive, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def mute_chat(
        chat_id: int | str,
        mute: bool = True,
        hours: int | None = None,
        account: str | None = None,
    ) -> str:
        """Mute (forever or for N hours) or unmute notifications for a chat."""
        try:
            manager.config.ensure_write_allowed("mute_chat")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            if not mute:
                mute_until = 0
            elif hours:
                mute_until = int((datetime.now(timezone.utc) + timedelta(hours=hours)).timestamp())
            else:
                mute_until = 2147483647  # Forever
            res = await client(
                functions.account.UpdateNotifySettingsRequest(
                    peer=types.InputNotifyPeer(peer=await client.get_input_entity(entity)),
                    settings=types.InputPeerNotifySettings(mute_until=mute_until),
                )
            )
            return ok_json(chat_id=get_peer_id(entity), muted=mute, updated=bool(res))
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def join_or_leave_chat(
        target: str,
        leave: bool = False,
        account: str | None = None,
    ) -> str:
        """Join a public channel/group (@username) or private invite link (t.me/+hash), or leave a chat."""
        try:
            manager.config.ensure_write_allowed("join_or_leave_chat")
            client = await manager.get_client(account)
            if leave:
                entity = await resolve_entity(client, target)
                manager.config.ensure_chat_allowed(get_peer_id(entity))
                if isinstance(entity, types.Channel):
                    res = await client(
                        functions.channels.LeaveChannelRequest(
                            channel=await client.get_input_entity(entity)
                        )
                    )
                else:
                    res = await client(
                        functions.messages.DeleteChatUserRequest(
                            chat_id=entity.id,
                            user_id=types.InputUserSelf(),
                        )
                    )
                return ok_json(action="leave", target=target, result=res)

            if "t.me/+" in target or "joinchat/" in target:
                invite_hash = target.split("+")[-1] if "+" in target else target.split("joinchat/")[-1]
                invite_hash = invite_hash.strip("/ ")
                res = await client(functions.messages.ImportChatInviteRequest(hash=invite_hash))
                return ok_json(action="join_invite", result=res)

            entity = await resolve_entity(client, target)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            res = await client(
                functions.channels.JoinChannelRequest(
                    channel=await client.get_input_entity(entity)
                )
            )
            return ok_json(action="join", target=target, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_contacts(
        query: str = "",
        limit: int = 50,
        account: str | None = None,
    ) -> str:
        """List or search your Telegram contacts."""
        try:
            client = await manager.get_client(account)
            res = await client(functions.contacts.GetContactsRequest(hash=0))
            users = getattr(res, "users", [])
            q = query.strip().lower()
            items = []
            for u in users:
                info = format_entity_summary(u)
                if q and q not in (info.get("name", "").lower() + " " + (info.get("username") or "").lower()):
                    continue
                items.append(info)
                if len(items) >= limit:
                    break
            return ok_json(count=len(items), contacts=items)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_custom_emoji_packs(
        limit: int = 20,
        account: str | None = None,
    ) -> str:
        """List your installed Custom Emoji packs and their document IDs (for channel badges, covers & reactions)."""
        try:
            client = await manager.get_client(account)
            res = await client(functions.messages.GetEmojiStickersRequest(hash=0))
            packs = [
                {
                    "id": str(s.id),
                    "short_name": s.short_name,
                    "title": s.title,
                    "count": s.count,
                }
                for s in getattr(res, "sets", [])[:limit]
            ]
            return ok_json(count=len(packs), packs=packs)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def get_custom_emoji_pack(
        short_name: str,
        account: str | None = None,
    ) -> str:
        """Fetch all custom emoji document_ids and fallback unicode characters inside a pack."""
        try:
            client = await manager.get_client(account)
            res = await client(
                functions.messages.GetStickerSetRequest(
                    stickerset=types.InputStickerSetShortName(short_name=short_name),
                    hash=0,
                )
            )
            emojis: list[dict[str, Any]] = []
            for doc in getattr(res, "documents", []):
                alt = ""
                for attr in getattr(doc, "attributes", []):
                    if isinstance(attr, (types.DocumentAttributeCustomEmoji, types.DocumentAttributeSticker)):
                        alt = getattr(attr, "alt", "")
                        break
                emojis.append({"document_id": str(doc.id), "emoji": alt})
            return ok_json(
                short_name=short_name,
                title=getattr(getattr(res, "set", None), "title", None),
                count=len(emojis),
                emojis=emojis,
            )
        except Exception as exc:
            return format_error(exc)
