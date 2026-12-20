"""Telegram Stories tools (Channel & Personal Account Stories)."""

from __future__ import annotations

import json
import mimetypes
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ..compat import MCPServer
from telethon.tl import functions, types
from telethon.utils import get_peer_id

from ..client import ClientManager
from ..helpers import format_error, ok_json, resolve_entity, resolve_input_entity


def _probe_video_meta(path: Path) -> tuple[float, int, int]:
    """Return (duration_seconds, width, height) using ffprobe if available."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return (15.0, 1080, 1920)
    try:
        out = subprocess.check_output(
            [
                ffprobe,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,duration",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(path),
            ],
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
        data = json.loads(out.decode("utf-8", errors="ignore"))
        stream = (data.get("streams") or [{}])[0]
        w = int(stream.get("width") or 1080)
        h = int(stream.get("height") or 1920)
        dur_raw = stream.get("duration") or (data.get("format") or {}).get("duration") or 15.0
        return (max(1.0, float(dur_raw)), w, h)
    except Exception:
        return (15.0, 1080, 1920)


def _privacy_rules(privacy: str) -> list[Any]:
    mode = (privacy or "everyone").strip().lower()
    if mode == "contacts":
        return [types.InputPrivacyValueAllowContacts()]
    if mode == "close_friends":
        return [types.InputPrivacyValueAllowCloseFriends()]
    if mode == "nobody":
        return [types.InputPrivacyValueDisallowAll()]
    return [types.InputPrivacyValueAllowAll()]


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def post_story(
        file_path: str,
        peer: int | str = "me",
        caption: str = "",
        period_hours: int = 24,
        pinned: bool = False,
        noforwards: bool = False,
        privacy: str = "everyone",
        account: str | None = None,
    ) -> str:
        """Post a photo or MP4 video Story to a channel or personal account ('me').

        Args:
            file_path: Local absolute path to an image (.jpg/.png/.webp) or video (.mp4/.mov).
            peer: Channel ID/@username to post as a channel story, or 'me' for your account.
            caption: Optional story caption text.
            period_hours: Story duration in hours (6, 12, 24, or 48).
            pinned: If True, keep the story pinned on the profile/channel after expiry.
            noforwards: If True, prevent screenshots/forwarding of the story.
            privacy: 'everyone', 'contacts', 'close_friends', or 'nobody'.
            account: Optional account alias.
        """
        try:
            manager.config.ensure_write_allowed("post_story")
            path = Path(file_path).expanduser()
            if not path.is_file():
                raise FileNotFoundError(f"Story media file not found: {path}")

            client = await manager.get_client(account)
            entity = await resolve_entity(client, peer)
            peer_id = get_peer_id(entity)
            manager.config.ensure_chat_allowed(peer_id)
            input_peer = await client.get_input_entity(entity)

            uploaded = await client.upload_file(str(path))
            mime, _ = mimetypes.guess_type(str(path))
            is_video = bool(mime and mime.startswith("video/")) or path.suffix.lower() in {
                ".mp4",
                ".mov",
                ".mkv",
                ".webm",
            }

            if is_video:
                dur, w, h = _probe_video_meta(path)
                media: Any = types.InputMediaUploadedDocument(
                    file=uploaded,
                    mime_type=mime or "video/mp4",
                    attributes=[
                        types.DocumentAttributeVideo(
                            duration=dur,
                            w=w,
                            h=h,
                            supports_streaming=True,
                        )
                    ],
                    nosound_video=False,
                )
            else:
                media = types.InputMediaUploadedPhoto(file=uploaded)

            period_sec = max(6, min(48, int(period_hours))) * 3600

            result = await client(
                functions.stories.SendStoryRequest(
                    peer=input_peer,
                    media=media,
                    privacy_rules=_privacy_rules(privacy),
                    caption=caption or None,
                    pinned=pinned,
                    noforwards=noforwards,
                    period=period_sec,
                )
            )
            return ok_json(
                peer_id=peer_id,
                media_type="video" if is_video else "photo",
                pinned=pinned,
                period_hours=period_sec // 3600,
                result=result,
            )
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def get_stories(
        peer: int | str = "me",
        archived: bool = False,
        limit: int = 20,
        account: str | None = None,
    ) -> str:
        """List active or archived stories for a channel or user ('me')."""
        try:
            client = await manager.get_client(account)
            input_peer = await resolve_input_entity(client, peer)
            if archived:
                res = await client(
                    functions.stories.GetStoriesArchiveRequest(
                        peer=input_peer, offset_id=0, limit=limit
                    )
                )
                stories = getattr(res, "stories", [])
            else:
                res = await client(functions.stories.GetPeerStoriesRequest(peer=input_peer))
                peer_stories = getattr(res, "stories", None)
                stories = getattr(peer_stories, "stories", []) if peer_stories else []

            items = [
                {
                    "id": s.id,
                    "date": getattr(s, "date", None),
                    "expire_date": getattr(s, "expire_date", None),
                    "caption": getattr(s, "caption", None),
                    "pinned": bool(getattr(s, "pinned", False)),
                    "views": getattr(getattr(s, "views", None), "views_count", None),
                }
                for s in stories
            ]
            return ok_json(count=len(items), stories=items)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def edit_story_caption(
        story_id: int,
        caption: str,
        peer: int | str = "me",
        account: str | None = None,
    ) -> str:
        """Edit the caption of an existing Story."""
        try:
            manager.config.ensure_write_allowed("edit_story_caption")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, peer)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)
            res = await client(
                functions.stories.EditStoryRequest(
                    peer=input_peer,
                    id=story_id,
                    caption=caption,
                )
            )
            return ok_json(story_id=story_id, updated=True, result=res)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def delete_stories(
        story_ids: list[int],
        peer: int | str = "me",
        account: str | None = None,
    ) -> str:
        """Delete one or more Stories by ID from a channel or personal account."""
        try:
            manager.config.ensure_write_allowed("delete_stories")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, peer)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)
            deleted = await client(
                functions.stories.DeleteStoriesRequest(peer=input_peer, id=story_ids)
            )
            return ok_json(deleted_ids=deleted)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def react_to_story(
        peer: int | str,
        story_id: int,
        emoji: str | None = "❤️",
        custom_emoji_id: int | str | None = None,
        account: str | None = None,
    ) -> str:
        """React to a Story with a standard or custom emoji (pass emoji=None to remove)."""
        try:
            manager.config.ensure_write_allowed("react_to_story")
            client = await manager.get_client(account)
            entity = await resolve_entity(client, peer)
            manager.config.ensure_chat_allowed(get_peer_id(entity))
            input_peer = await client.get_input_entity(entity)

            if custom_emoji_id is not None:
                reaction: Any = types.ReactionCustomEmoji(document_id=int(custom_emoji_id))
            elif emoji:
                reaction = types.ReactionEmoji(emoticon=emoji)
            else:
                reaction = types.ReactionEmpty()

            res = await client(
                functions.stories.SendReactionRequest(
                    peer=input_peer,
                    story_id=story_id,
                    reaction=reaction,
                )
            )
            return ok_json(story_id=story_id, reacted=True, result=res)
        except Exception as exc:
            return format_error(exc)
