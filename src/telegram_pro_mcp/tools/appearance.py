"""Channel Boost Appearance tools: Colors, Covers, Emoji Status, Reactions, Wallpaper, Photos."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..compat import MCPServer
from telethon.tl import functions, types
from telethon.utils import get_peer_id

from ..client import ClientManager
from ..helpers import format_error, ok_json, resolve_entity


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def set_channel_color(
        chat_id: int | str,
        color_id: int | None = None,
        background_emoji_id: int | str | None = None,
        for_profile: bool = False,
        account: str | None = None,
    ) -> str:
        """Set a channel's accent/quote color or profile cover color & background emoji icon (Boost Lv.1–7).

        Args:
            chat_id: Channel ID or @username.
            color_id: Telegram color palette index (e.g., 0..20 for accent, 0..15 for profile cover).
            background_emoji_id: Optional custom emoji document_id for quote/cover background pattern.
            for_profile: False = message name/quote color; True = channel profile cover color & logo.
            account: Optional account alias.
        """
        try:
            manager.config.ensure_write_allowed("set_channel_color")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_channel = await client.get_input_entity(entity)

            bg_id = int(background_emoji_id) if background_emoji_id is not None else None
            res = await client(
                functions.channels.UpdateColorRequest(
                    channel=input_channel,
                    for_profile=for_profile,
                    color=color_id,
                    background_emoji_id=bg_id,
                )
            )
            return ok_json(
                chat_id=get_peer_id(entity),
                for_profile=for_profile,
                color_id=color_id,
                background_emoji_id=background_emoji_id,
                result=res,
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_channel_emoji_status(
        chat_id: int | str,
        custom_emoji_id: int | str | None = None,
        duration_hours: int | None = None,
        account: str | None = None,
    ) -> str:
        """Set or clear a channel's Emoji Status badge next to its title (Boost Lv.8+).

        Args:
            chat_id: Channel ID or @username.
            custom_emoji_id: Custom emoji document_id (omit/None to clear status).
            duration_hours: Optional expiry duration in hours; omit for permanent.
            account: Optional account alias.
        """
        try:
            manager.config.ensure_write_allowed("set_channel_emoji_status")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_channel = await client.get_input_entity(entity)

            if custom_emoji_id is None:
                status: Any = types.EmojiStatusEmpty()
            elif duration_hours:
                until_dt = datetime.now(timezone.utc) + timedelta(hours=duration_hours)
                status = types.EmojiStatus(document_id=int(custom_emoji_id), until=until_dt)
            else:
                status = types.EmojiStatus(document_id=int(custom_emoji_id))

            res = await client(
                functions.channels.UpdateEmojiStatusRequest(
                    channel=input_channel,
                    emoji_status=status,
                )
            )
            return ok_json(
                chat_id=get_peer_id(entity),
                custom_emoji_id=custom_emoji_id,
                result=res,
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_channel_reactions(
        chat_id: int | str,
        mode: str = "some",
        standard_emojis: list[str] | None = None,
        custom_emoji_ids: list[int | str] | None = None,
        reactions_limit: int | None = None,
        paid_enabled: bool | None = None,
        account: str | None = None,
    ) -> str:
        """Configure allowed reactions (standard + Boost custom emojis) for a channel or group.

        Args:
            chat_id: Channel or group ID/@username.
            mode: 'all' (all standard), 'all_with_custom', 'some' (explicit list), or 'none'.
            standard_emojis: List of unicode emojis e.g. ['🔥', '🌊', '🌙', '💎'] when mode='some'.
            custom_emoji_ids: List of custom emoji document_ids when mode='some'.
            reactions_limit: Optional max unique reactions per message.
            paid_enabled: Optional toggle for Star (paid) reactions.
            account: Optional account alias.
        """
        try:
            manager.config.ensure_write_allowed("set_channel_reactions")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)

            m = mode.strip().lower()
            if m == "none":
                available: Any = types.ChatReactionsNone()
            elif m == "all":
                available = types.ChatReactionsAll(allow_custom=False)
            elif m == "all_with_custom":
                available = types.ChatReactionsAll(allow_custom=True)
            else:
                reactions: list[Any] = []
                for e in standard_emojis or []:
                    reactions.append(types.ReactionEmoji(emoticon=e))
                for cid in custom_emoji_ids or []:
                    reactions.append(types.ReactionCustomEmoji(document_id=int(cid)))
                available = types.ChatReactionsSome(reactions=reactions)

            kwargs: dict[str, Any] = {
                "peer": input_peer,
                "available_reactions": available,
            }
            if reactions_limit is not None:
                kwargs["reactions_limit"] = reactions_limit
            if paid_enabled is not None:
                kwargs["paid_enabled"] = paid_enabled

            res = await client(functions.messages.SetChatAvailableReactionsRequest(**kwargs))
            return ok_json(chat_id=get_peer_id(entity), mode=m, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_channel_photo(
        chat_id: int | str,
        file_path: str,
        is_video: bool = False,
        account: str | None = None,
    ) -> str:
        """Upload and set a channel or group profile photo (or animated profile video) directly from a local file."""
        try:
            manager.config.ensure_write_allowed("set_channel_photo")
            path = Path(file_path).expanduser()
            if not path.is_file():
                raise FileNotFoundError(f"Photo/video file not found: {path}")

            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_entity = await client.get_input_entity(entity)

            uploaded = await client.upload_file(str(path))
            if is_video or path.suffix.lower() in {".mp4", ".mov"}:
                photo: Any = types.InputChatUploadedPhoto(video=uploaded)
            else:
                photo = types.InputChatUploadedPhoto(file=uploaded)

            if isinstance(entity, types.Channel):
                res = await client(
                    functions.channels.EditPhotoRequest(channel=input_entity, photo=photo)
                )
            else:
                res = await client(
                    functions.messages.EditChatPhotoRequest(chat_id=entity.id, photo=photo)
                )
            return ok_json(chat_id=get_peer_id(entity), file=str(path), result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def delete_channel_photo(
        chat_id: int | str,
        account: str | None = None,
    ) -> str:
        """Remove the current profile photo from a channel or group."""
        try:
            manager.config.ensure_write_allowed("delete_channel_photo")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_entity = await client.get_input_entity(entity)

            empty = types.InputChatPhotoEmpty()
            if isinstance(entity, types.Channel):
                res = await client(
                    functions.channels.EditPhotoRequest(channel=input_entity, photo=empty)
                )
            else:
                res = await client(
                    functions.messages.EditChatPhotoRequest(chat_id=entity.id, photo=empty)
                )
            return ok_json(chat_id=get_peer_id(entity), deleted=True, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_channel_wallpaper(
        chat_id: int | str,
        wallpaper_slug: str | None = None,
        revert: bool = False,
        for_both: bool = True,
        account: str | None = None,
    ) -> str:
        """Set or revert a channel/chat wallpaper by Telegram wallpaper slug (Boost Lv.9–10 for channels)."""
        try:
            manager.config.ensure_write_allowed("set_channel_wallpaper")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)

            wallpaper = (
                types.InputWallPaperSlug(slug=wallpaper_slug) if wallpaper_slug else None
            )
            res = await client(
                functions.messages.SetChatWallPaperRequest(
                    peer=input_peer,
                    wallpaper=wallpaper,
                    for_both=for_both,
                    revert=revert,
                )
            )
            return ok_json(
                chat_id=get_peer_id(entity),
                wallpaper_slug=wallpaper_slug,
                revert=revert,
                result=res,
            )
        except Exception as exc:
            return format_error(exc)
