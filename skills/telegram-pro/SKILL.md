---
name: telegram-pro
description: Full-spectrum Telegram MTProto automation skill powered by telegram-pro-mcp. Use for posting channel/account Stories, customizing Boost Level 1-10 appearance (colors, covers, emoji status, wallpapers, custom reactions), managing join requests, auditing channels, interacting with inline bots, exporting chats, or invoking any raw MTProto method.
---

# Telegram Pro MCP — Agent Skill

## Core Workflows

### 1. Channel Boost & Appearance Makeover (Lv.1–10)
1. Call `get_boost_status(chat_id)` first to verify the channel's exact Boost level.
2. Call `list_custom_emoji_packs` + `get_custom_emoji_pack(short_name)` to retrieve valid `document_id` values.
3. Confirm destructive/visual changes with the user, then apply:
   - `set_channel_color(chat_id, color_id, background_emoji_id, for_profile=False)` (accent/quotes)
   - `set_channel_color(chat_id, color_id, background_emoji_id, for_profile=True)` (profile cover, Lv.5–7)
   - `set_channel_emoji_status(chat_id, custom_emoji_id)` (badge next to channel title, Lv.8+)
   - `set_channel_reactions(chat_id, mode="some", standard_emojis=[...], custom_emoji_ids=[...])`
   - `set_channel_photo(chat_id, file_path)` (local image or MP4 profile video)

### 2. Channel & Account Stories
- Use `post_story(file_path, peer=chat_id, caption=..., period_hours=24, pinned=True)` for 9:16 images or MP4 videos.
- Always double-check whether `peer` is the target **channel ID** or `"me"` before posting so channel promos never accidentally post to a personal account.

### 3. Join Request Triage & Debugging
- Call `list_join_requests(chat_id)` to inspect pending subscribers.
- If join requests mysteriously disappear, call `list_admins(chat_id)` and `get_recent_actions(chat_id)` to check whether an admin bot with `invite_users` is auto-declining or auto-approving requests.
- Approve/decline individually (`handle_join_request`) or in bulk (`handle_all_join_requests`).

### 4. Universal Raw MTProto Escape Hatch
- If a Telegram feature is not covered by the 92 high-level tools:
  1. Call `mtproto_search_methods(query)` to discover the exact Telethon TL request name and parameters.
  2. Call `mtproto_invoke(method, params)` to execute it directly.

## Safety Rules
- Ask for one confirmation before irreversible actions (bulk deletes, bans, revoking invite links, demoting admins, or posting public channel messages/stories).
- Respect `FloodWait` retry durations returned by the server.
