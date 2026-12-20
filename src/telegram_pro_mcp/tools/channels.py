"""Channel, Supergroup, Forum, Admin, Moderation & Stats tools."""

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
    async def list_chats(
        chat_type: str | None = None,
        limit: int = 50,
        archived: bool | None = None,
        unread_only: bool = False,
        account: str | None = None,
    ) -> str:
        """List dialogs (channels, supergroups, groups, users) with unread & mute metadata.

        Args:
            chat_type: Optional filter: 'channel', 'group', 'supergroup', 'user', or None for all.
            limit: Maximum number of dialogs to inspect.
            archived: True for archived only, False for main list only, None for both.
            unread_only: If True, return only chats with unread messages.
            account: Optional account alias.
        """
        try:
            client = await manager.get_client(account)
            folder = 1 if archived is True else (0 if archived is False else None)
            dialogs = await client.get_dialogs(limit=limit, folder=folder)
            items = []
            for d in dialogs:
                if unread_only and d.unread_count == 0:
                    continue
                summary = format_entity_summary(d.entity)
                if chat_type and summary.get("type") != chat_type.lower():
                    continue
                summary["unread_count"] = d.unread_count
                summary["archived"] = d.archived
                summary["pinned"] = d.pinned
                items.append(summary)
            return ok_json(count=len(items), chats=items)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def get_chat_info(
        chat_id: int | str,
        account: str | None = None,
    ) -> str:
        """Get full channel/group metadata including description, member count, linked chat, and boost level."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            info = format_entity_summary(entity)
            if isinstance(entity, types.Channel):
                full = await client(
                    functions.channels.GetFullChannelRequest(
                        channel=await client.get_input_entity(entity)
                    )
                )
                fc = full.full_chat
                info.update(
                    {
                        "about": fc.about,
                        "participants_count": fc.participants_count,
                        "admins_count": fc.admins_count,
                        "banned_count": fc.banned_count,
                        "linked_chat_id": fc.linked_chat_id,
                        "slowmode_seconds": fc.slowmode_seconds,
                        "requests_pending": getattr(fc, "requests_pending", 0),
                        "boosts_applied": getattr(fc, "boosts_applied", 0),
                        "boosts_unrestrict": getattr(fc, "boosts_unrestrict", None),
                    }
                )
            elif isinstance(entity, types.Chat):
                full = await client(functions.messages.GetFullChatRequest(chat_id=entity.id))
                info["about"] = full.full_chat.about
            return ok_json(chat=info)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def create_channel_or_group(
        title: str,
        about: str = "",
        is_channel: bool = True,
        forum: bool = False,
        account: str | None = None,
    ) -> str:
        """Create a new Telegram broadcast channel, supergroup, or forum supergroup."""
        try:
            manager.config.ensure_write_allowed("create_channel_or_group")
            client = await manager.get_client(account)
            res = await client(
                functions.channels.CreateChannelRequest(
                    title=title,
                    about=about,
                    broadcast=is_channel,
                    megagroup=not is_channel,
                    forum=forum and not is_channel,
                )
            )
            created = res.chats[0] if getattr(res, "chats", None) else None
            return ok_json(
                chat=format_entity_summary(created) if created else None,
                result=res,
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def edit_chat_title(
        chat_id: int | str,
        title: str,
        account: str | None = None,
    ) -> str:
        """Rename a channel or group."""
        try:
            manager.config.ensure_write_allowed("edit_chat_title")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            if isinstance(entity, types.Channel):
                res = await client(
                    functions.channels.EditTitleRequest(
                        channel=await client.get_input_entity(entity), title=title
                    )
                )
            else:
                res = await client(
                    functions.messages.EditChatTitleRequest(chat_id=entity.id, title=title)
                )
            return ok_json(chat_id=get_peer_id(entity), title=title, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def edit_chat_about(
        chat_id: int | str,
        about: str,
        account: str | None = None,
    ) -> str:
        """Update the description (About/Bio) of a channel or group (max 255 chars)."""
        try:
            manager.config.ensure_write_allowed("edit_chat_about")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            res = await client(
                functions.messages.EditChatAboutRequest(
                    peer=await client.get_input_entity(entity), about=about
                )
            )
            return ok_json(chat_id=get_peer_id(entity), about=about, updated=bool(res))
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_channel_username(
        chat_id: int | str,
        username: str = "",
        account: str | None = None,
    ) -> str:
        """Set a public @username on a channel/supergroup, or pass empty string to make it private."""
        try:
            manager.config.ensure_write_allowed("set_channel_username")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            res = await client(
                functions.channels.UpdateUsernameRequest(
                    channel=await client.get_input_entity(entity),
                    username=username.lstrip("@"),
                )
            )
            return ok_json(chat_id=get_peer_id(entity), username=username.lstrip("@"), updated=bool(res))
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_content_protection(
        chat_id: int | str,
        enabled: bool,
        account: str | None = None,
    ) -> str:
        """Enable or disable Restrict Saving Content (noforwards) on a channel or group."""
        try:
            manager.config.ensure_write_allowed("set_content_protection")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            res = await client(
                functions.messages.ToggleNoForwardsRequest(
                    peer=await client.get_input_entity(entity), enabled=enabled
                )
            )
            return ok_json(chat_id=get_peer_id(entity), noforwards=enabled, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_slow_mode(
        chat_id: int | str,
        seconds: int,
        account: str | None = None,
    ) -> str:
        """Set slow mode interval in seconds (0 to disable; e.g., 10, 30, 60, 300, 900, 3600)."""
        try:
            manager.config.ensure_write_allowed("set_slow_mode")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            res = await client(
                functions.channels.ToggleSlowModeRequest(
                    channel=await client.get_input_entity(entity), seconds=seconds
                )
            )
            return ok_json(chat_id=get_peer_id(entity), slowmode_seconds=seconds, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def set_discussion_group(
        channel_id: int | str,
        group_id: int | str | None = None,
        account: str | None = None,
    ) -> str:
        """Link a supergroup as a channel's discussion/comments group (pass group_id=None to unlink)."""
        try:
            manager.config.ensure_write_allowed("set_discussion_group")
            client = await manager.get_client(account)
            ch = await resolve_entity(client, channel_id)
            manager.config.ensure_chat_allowed(get_peer_id(ch))
            if group_id is not None:
                grp = await resolve_entity(client, group_id)
                manager.config.ensure_chat_allowed(get_peer_id(grp))
                group_input: Any = await client.get_input_entity(grp)
            else:
                group_input = types.InputChannelEmpty()
            res = await client(
                functions.channels.SetDiscussionGroupRequest(
                    broadcast=await client.get_input_entity(ch),
                    group=group_input,
                )
            )
            return ok_json(channel_id=get_peer_id(ch), linked_group=group_id, updated=bool(res))
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def create_forum_topic(
        chat_id: int | str,
        title: str,
        icon_color: int | None = None,
        icon_emoji_id: int | str | None = None,
        account: str | None = None,
    ) -> str:
        """Create a new topic inside a Forum-enabled supergroup."""
        try:
            manager.config.ensure_write_allowed("create_forum_topic")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            emoji_id = int(icon_emoji_id) if icon_emoji_id is not None else None
            res = await client(
                functions.messages.CreateForumTopicRequest(
                    peer=await client.get_input_entity(entity),
                    title=title,
                    icon_color=icon_color,
                    icon_emoji_id=emoji_id,
                )
            )
            return ok_json(chat_id=get_peer_id(entity), title=title, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_forum_topics(
        chat_id: int | str,
        limit: int = 50,
        account: str | None = None,
    ) -> str:
        """List topics in a Forum-enabled supergroup."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            res = await client(
                functions.messages.GetForumTopicsRequest(
                    peer=await client.get_input_entity(entity),
                    offset_date=None,
                    offset_id=0,
                    offset_topic=0,
                    limit=limit,
                )
            )
            topics = [
                {
                    "id": t.id,
                    "title": getattr(t, "title", None),
                    "closed": bool(getattr(t, "closed", False)),
                    "pinned": bool(getattr(t, "pinned", False)),
                    "unread_count": getattr(t, "unread_count", 0),
                }
                for t in getattr(res, "topics", [])
            ]
            return ok_json(count=len(topics), topics=topics)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_admins(
        chat_id: int | str,
        account: str | None = None,
    ) -> str:
        """List all administrators in a channel or group."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            admins = await client.get_participants(
                entity, filter=types.ChannelParticipantsAdmins()
            )
            return ok_json(
                count=len(admins),
                admins=[format_entity_summary(a) for a in admins],
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def promote_admin(
        chat_id: int | str,
        user_id: int | str,
        rank: str = "Admin",
        change_info: bool = True,
        post_messages: bool = True,
        edit_messages: bool = True,
        delete_messages: bool = True,
        ban_users: bool = True,
        invite_users: bool = True,
        pin_messages: bool = True,
        add_admins: bool = False,
        manage_call: bool = True,
        post_stories: bool = True,
        edit_stories: bool = True,
        delete_stories: bool = True,
        account: str | None = None,
    ) -> str:
        """Promote a user/bot to admin or edit an existing admin's granular permissions."""
        try:
            manager.config.ensure_write_allowed("promote_admin")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            user = await resolve_entity(client, user_id)

            rights = types.ChatAdminRights(
                change_info=change_info,
                post_messages=post_messages,
                edit_messages=edit_messages,
                delete_messages=delete_messages,
                ban_users=ban_users,
                invite_users=invite_users,
                pin_messages=pin_messages,
                add_admins=add_admins,
                manage_call=manage_call,
                post_stories=post_stories,
                edit_stories=edit_stories,
                delete_stories=delete_stories,
            )
            res = await client(
                functions.channels.EditAdminRequest(
                    channel=await client.get_input_entity(entity),
                    user_id=await client.get_input_entity(user),
                    admin_rights=rights,
                    rank=rank,
                )
            )
            return ok_json(chat_id=get_peer_id(entity), user_id=user.id, rank=rank, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def demote_admin(
        chat_id: int | str,
        user_id: int | str,
        account: str | None = None,
    ) -> str:
        """Revoke all admin rights from a user or bot in a channel/supergroup."""
        try:
            manager.config.ensure_write_allowed("demote_admin")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            user = await resolve_entity(client, user_id)

            res = await client(
                functions.channels.EditAdminRequest(
                    channel=await client.get_input_entity(entity),
                    user_id=await client.get_input_entity(user),
                    admin_rights=types.ChatAdminRights(),
                    rank="",
                )
            )
            return ok_json(chat_id=get_peer_id(entity), user_id=user.id, demoted=True, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def list_participants(
        chat_id: int | str,
        limit: int = 100,
        search: str = "",
        account: str | None = None,
    ) -> str:
        """List or search members/subscribers of a channel or group."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            users = await client.get_participants(entity, limit=limit, search=search)
            return ok_json(
                count=len(users),
                participants=[format_entity_summary(u) for u in users],
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def ban_user(
        chat_id: int | str,
        user_id: int | str,
        duration_minutes: int | None = None,
        account: str | None = None,
    ) -> str:
        """Ban a user from a channel or supergroup (permanently or for duration_minutes)."""
        try:
            manager.config.ensure_write_allowed("ban_user")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            user = await resolve_entity(client, user_id)

            until_date = (
                datetime.now(timezone.utc) + timedelta(minutes=duration_minutes)
                if duration_minutes
                else None
            )
            rights = types.ChatBannedRights(until_date=until_date, view_messages=True)
            res = await client(
                functions.channels.EditBannedRequest(
                    channel=await client.get_input_entity(entity),
                    participant=await client.get_input_entity(user),
                    banned_rights=rights,
                )
            )
            return ok_json(chat_id=get_peer_id(entity), user_id=user.id, banned=True, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def unban_user(
        chat_id: int | str,
        user_id: int | str,
        account: str | None = None,
    ) -> str:
        """Unban a previously banned user from a channel or supergroup."""
        try:
            manager.config.ensure_write_allowed("unban_user")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            user = await resolve_entity(client, user_id)

            res = await client(
                functions.channels.EditBannedRequest(
                    channel=await client.get_input_entity(entity),
                    participant=await client.get_input_entity(user),
                    banned_rights=types.ChatBannedRights(until_date=None),
                )
            )
            return ok_json(chat_id=get_peer_id(entity), user_id=user.id, unbanned=True, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def kick_user(
        chat_id: int | str,
        user_id: int | str,
        account: str | None = None,
    ) -> str:
        """Remove a user from a channel/group WITHOUT permanently banning them."""
        try:
            manager.config.ensure_write_allowed("kick_user")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            user = await resolve_entity(client, user_id)
            await client.kick_participant(entity, user)
            return ok_json(chat_id=get_peer_id(entity), user_id=user.id, kicked=True)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def get_recent_actions(
        chat_id: int | str,
        limit: int = 30,
        account: str | None = None,
    ) -> str:
        """Fetch recent admin log events (Recent Actions) for a channel or supergroup."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            res = await client(
                functions.channels.GetAdminLogRequest(
                    channel=await client.get_input_entity(entity),
                    q="",
                    max_id=0,
                    min_id=0,
                    limit=limit,
                )
            )
            events = [
                {
                    "id": str(ev.id),
                    "date": ev.date,
                    "user_id": ev.user_id,
                    "action_type": ev.action.__class__.__name__,
                    "action": ev.action,
                }
                for ev in getattr(res, "events", [])
            ]
            return ok_json(count=len(events), events=events)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def get_channel_stats(
        chat_id: int | str,
        dark: bool = True,
        account: str | None = None,
    ) -> str:
        """Retrieve Telegram broadcast channel statistics (followers, views/post, notifications, recent posts)."""
        try:
            client = await manager.get_client(account)
            entity = await resolve_entity(client, chat_id)
            st = await client(
                functions.stats.GetBroadcastStatsRequest(
                    channel=await client.get_input_entity(entity),
                    dark=dark,
                )
            )
            return ok_json(
                period=st.period,
                followers=st.followers,
                views_per_post=st.views_per_post,
                shares_per_post=st.shares_per_post,
                reactions_per_post=st.reactions_per_post,
                views_per_story=getattr(st, "views_per_story", None),
                enabled_notifications=st.enabled_notifications,
            )
        except Exception as exc:
            return format_error(exc)
