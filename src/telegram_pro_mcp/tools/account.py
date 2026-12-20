"""Personal Account, Profile, Privacy, Sessions & Blocking tools."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..compat import MCPServer
from telethon.tl import functions, types

from ..client import ClientManager
from ..helpers import format_entity_summary, format_error, ok_json, resolve_entity

_PRIVACY_KEYS: dict[str, Any] = {
    "status": types.InputPrivacyKeyStatusTimestamp,
    "phone_number": types.InputPrivacyKeyPhoneNumber,
    "phone_call": types.InputPrivacyKeyPhoneCall,
    "forwards": types.InputPrivacyKeyForwards,
    "profile_photo": types.InputPrivacyKeyProfilePhoto,
    "chat_invite": types.InputPrivacyKeyChatInvite,
    "voice_messages": types.InputPrivacyKeyVoiceMessages,
    "about": types.InputPrivacyKeyAbout,
}


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def list_accounts() -> str:
        """List all configured local Telegram accounts and their connection status."""
        try:
            accounts = await manager.get_accounts_info()
            return ok_json(count=len(accounts), accounts=accounts)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def get_me(account: str | None = None) -> str:
        """Get profile information for the active Telegram account."""
        try:
            client = await manager.get_client(account)
            me = await client.get_me()
            return ok_json(me=format_entity_summary(me))
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def update_profile(
        first_name: str | None = None,
        last_name: str | None = None,
        about: str | None = None,
        account: str | None = None,
    ) -> str:
        """Update your personal account's first name, last name, or bio (about)."""
        try:
            manager.config.ensure_write_allowed("update_profile")
            client = await manager.get_client(account)
            res = await client(
                functions.account.UpdateProfileRequest(
                    first_name=first_name,
                    last_name=last_name,
                    about=about,
                )
            )
            return ok_json(updated=True, user=format_entity_summary(res))
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_profile_photo(
        file_path: str,
        is_video: bool = False,
        account: str | None = None,
    ) -> str:
        """Upload and set a new personal profile photo or animated profile video."""
        try:
            manager.config.ensure_write_allowed("set_profile_photo")
            path = Path(file_path).expanduser()
            if not path.is_file():
                raise FileNotFoundError(f"Profile photo file not found: {path}")
            client = await manager.get_client(account)
            uploaded = await client.upload_file(str(path))
            if is_video or path.suffix.lower() in {".mp4", ".mov"}:
                res = await client(functions.photos.UploadProfilePhotoRequest(video=uploaded))
            else:
                res = await client(functions.photos.UploadProfilePhotoRequest(file=uploaded))
            return ok_json(uploaded=True, file=str(path), result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_my_emoji_status(
        custom_emoji_id: int | str | None = None,
        duration_hours: int | None = None,
        account: str | None = None,
    ) -> str:
        """Set or clear your personal Telegram Premium Emoji Status badge."""
        try:
            manager.config.ensure_write_allowed("set_my_emoji_status")
            client = await manager.get_client(account)
            if custom_emoji_id is None:
                status: Any = types.EmojiStatusEmpty()
            elif duration_hours:
                until_dt = datetime.now(timezone.utc) + timedelta(hours=duration_hours)
                status = types.EmojiStatus(document_id=int(custom_emoji_id), until=until_dt)
            else:
                status = types.EmojiStatus(document_id=int(custom_emoji_id))
            res = await client(functions.account.UpdateEmojiStatusRequest(emoji_status=status))
            return ok_json(updated=bool(res), custom_emoji_id=custom_emoji_id)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_privacy(
        setting: str,
        allow: str = "contacts",
        account: str | None = None,
    ) -> str:
        """Update a Telegram privacy setting.

        Args:
            setting: One of 'status', 'phone_number', 'phone_call', 'forwards',
                     'profile_photo', 'chat_invite', 'voice_messages', 'about'.
            allow: 'everyone', 'contacts', or 'nobody'.
            account: Optional account alias.
        """
        try:
            manager.config.ensure_write_allowed("set_privacy")
            key_cls = _PRIVACY_KEYS.get(setting.strip().lower())
            if not key_cls:
                raise ValueError(f"Unknown setting '{setting}'. Choose from: {list(_PRIVACY_KEYS)}")

            mode = allow.strip().lower()
            if mode == "everyone":
                rules = [types.InputPrivacyValueAllowAll()]
            elif mode == "contacts":
                rules = [types.InputPrivacyValueAllowContacts()]
            elif mode == "nobody":
                rules = [types.InputPrivacyValueDisallowAll()]
            else:
                raise ValueError("allow must be 'everyone', 'contacts', or 'nobody'.")

            client = await manager.get_client(account)
            res = await client(
                functions.account.SetPrivacyRequest(key=key_cls(), rules=rules)
            )
            return ok_json(setting=setting, allow=mode, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_active_sessions(account: str | None = None) -> str:
        """List all active logged-in devices/sessions on your Telegram account."""
        try:
            client = await manager.get_client(account)
            res = await client(functions.account.GetAuthorizationsRequest())
            sessions = [
                {
                    "hash": str(a.hash),
                    "device_model": a.device_model,
                    "platform": a.platform,
                    "system_version": a.system_version,
                    "app_name": a.app_name,
                    "country": a.country,
                    "current": bool(a.current),
                    "date_active": a.date_active,
                }
                for a in getattr(res, "authorizations", [])
            ]
            return ok_json(count=len(sessions), sessions=sessions)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def block_user(
        user_id: int | str,
        unblock: bool = False,
        account: str | None = None,
    ) -> str:
        """Block or unblock a Telegram user."""
        try:
            manager.config.ensure_write_allowed("block_user")
            client = await manager.get_client(account)
            peer = await client.get_input_entity(await resolve_entity(client, user_id))
            if unblock:
                res = await client(functions.contacts.UnblockRequest(id=peer))
            else:
                res = await client(functions.contacts.BlockRequest(id=peer))
            return ok_json(user_id=user_id, blocked=not unblock, result=bool(res))
        except Exception as exc:
            return format_error(exc)
