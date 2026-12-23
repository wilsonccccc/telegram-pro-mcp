<p align="center">
  <img src="assets/banner.svg" alt="telegram-pro-mcp" width="100%" />
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.10%2B-18181B?style=flat-square&labelColor=09090B" alt="Python 3.10+" /></a>
  <a href="https://modelcontextprotocol.io"><img src="https://img.shields.io/badge/MCP-v1%20%26%20v2-18181B?style=flat-square&labelColor=09090B" alt="MCP v1 & v2" /></a>
  <a href="https://docs.telethon.dev/"><img src="https://img.shields.io/badge/Telethon-MTProto-229ED9?style=flat-square&labelColor=09090B" alt="Telethon MTProto" /></a>
  <a href="Dockerfile"><img src="https://img.shields.io/badge/Docker-ready-18181B?style=flat-square&labelColor=09090B" alt="Docker" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-18181B?style=flat-square&labelColor=09090B" alt="MIT License" /></a>
</p>

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-yunuswalsh-dev-telegram-pro-mcp-7c086d49/badge.svg)](https://www.tensorblock.co/mcp/servers/github-yunuswalsh-dev-telegram-pro-mcp-7c086d49)

---

**`telegram-pro-mcp`** is a full-spectrum Telegram MTProto [Model Context Protocol](https://modelcontextprotocol.io) server built on Telethon.

Most Telegram MCP servers only expose basic messaging. `telegram-pro-mcp` gives MCP clients (**Antigravity**, **Claude Desktop**, **Cursor**, **Windsurf**, **VS Code**) native Telegram app parity: **Channel & Account Stories**, **Boost Appearance (Lv.1–10)**, **Custom Emoji Reactions**, **Join Request Approvals**, **Stars & Native Voice Transcription**, **Real-Time Listeners**, **Multi-Account Sessions**, and a **Universal Raw MTProto Engine** covering **1,000+ official Telegram TL methods**.

## Feature Matrix

| Capability | Typical Telegram MCPs | `telegram-pro-mcp` |
|---|:---:|:---:|
| Messages, Search, Scheduling, Media, Polls | Yes | Yes |
| Channel & Account Stories (photo/MP4, pin, 6–48h) | No | **Yes** |
| Boost Appearance (colors, covers, emoji status, wallpaper) | No | **Yes** |
| Custom Emoji Reactions & 64-bit Pack ID Lookup | No | **Yes** |
| Join Requests (list, approve/decline single or bulk) | No | **Yes** |
| Stars, Star Gifts & Native Voice-to-Text | No | **Yes** |
| Real-Time Listeners (`wait_for_new_message`, `wait_for_join_request`) | No | **Yes** |
| Chat Export (Markdown/JSON) & Unread Digest | No | **Yes** |
| Browser SVG QR Login + Local Web Setup UI | No | **Yes** |
| MCP Prompts, Resources & Bundled `SKILL.md` | No | **Yes** |
| Multi-Account + Guardrails (`READ_ONLY`, `ALLOWED_CHATS`) | Partial | **Yes** |
| Universal Raw MTProto Engine (`1,000+` official TL calls) | No | **Yes** |

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="telegram-pro-mcp Architecture" width="100%" />
</p>

## Quickstart

### 1. Install

```bash
git clone https://github.com/yunuswalsh-dev/telegram-pro-mcp.git
cd telegram-pro-mcp
pip install -e .
```

### 2. Sign In

Get your `API_ID` and `API_HASH` from [my.telegram.org/apps](https://my.telegram.org/apps):

```bash
# Auto-refreshing browser SVG QR login (recommended)
tg-mcp-pro login --qr

# Phone number + login code + 2FA
tg-mcp-pro login

# Add additional accounts
tg-mcp-pro login --account work

# Print a StringSession for Docker / headless deployments
tg-mcp-pro login --string-session
```

### 3. Connect to Your MCP Client

<details open>
<summary><b>Antigravity / Claude Desktop / Cursor / Windsurf</b></summary>

```json
{
  "mcpServers": {
    "telegram-pro": {
      "command": "tg-mcp-pro",
      "args": ["serve"],
      "env": {
        "TELEGRAM_API_ID": "YOUR_API_ID",
        "TELEGRAM_API_HASH": "YOUR_API_HASH",
        "TELEGRAM_DEFAULT_ACCOUNT": "default"
      }
    }
  }
}
```
</details>

<details>
<summary><b>Docker Compose (Streamable HTTP)</b></summary>

```bash
cp .env.example .env
# Set TELEGRAM_API_ID, TELEGRAM_API_HASH, and TELEGRAM_SESSION_STRING
docker compose up -d
```
</details>

<details>
<summary><b>Local Web Setup Dashboard</b></summary>

```bash
tg-mcp-pro ui
# Opens http://127.0.0.1:8765 with account status and copyable client config
```
</details>

<details>
<summary><b>Bundled Agent Skill (<code>SKILL.md</code>)</b></summary>

Copy [`skills/telegram-pro/SKILL.md`](skills/telegram-pro/SKILL.md) into your agent's skills directory for guided Boost makeovers, Stories, Join Request triage, and Raw MTProto workflows.
</details>

## Tools Reference

**14 modules · 92 typed tools · 3 MCP prompts · 1 resource · 1,000+ raw MTProto methods**

| Module | Tools |
|---|---|
| **Stories** | `post_story`, `get_stories`, `edit_story_caption`, `delete_stories`, `react_to_story` |
| **Appearance** | `set_channel_color`, `set_channel_emoji_status`, `set_channel_reactions`, `set_channel_photo`, `delete_channel_photo`, `set_channel_wallpaper` |
| **Boosts** | `get_boost_status`, `list_boosters`, `get_my_boosts`, `apply_boost` |
| **Join Requests** | `list_join_requests`, `handle_join_request`, `handle_all_join_requests`, `create_invite_link`, `list_invite_links`, `revoke_invite_link` |
| **Channels & Admin** | `list_chats`, `get_chat_info`, `create_channel_or_group`, `edit_chat_title`, `edit_chat_about`, `set_channel_username`, `set_content_protection`, `set_slow_mode`, `set_discussion_group`, `create_forum_topic`, `list_forum_topics`, `list_admins`, `promote_admin`, `demote_admin`, `list_participants`, `ban_user`, `unban_user`, `kick_user`, `get_recent_actions`, `get_channel_stats` |
| **Messages & Media** | `get_messages`, `search_messages`, `send_message`, `list_scheduled_messages`, `delete_scheduled_messages`, `edit_message`, `delete_messages`, `forward_messages`, `pin_message`, `unpin_message`, `send_media`, `download_media`, `react_to_message`, `mark_as_read`, `save_draft` |
| **Interactive** | `create_poll`, `vote_poll`, `list_inline_buttons`, `press_inline_button`, `inline_bot_query` |
| **Account & Privacy** | `list_accounts`, `get_me`, `update_profile`, `set_profile_photo`, `set_my_emoji_status`, `set_privacy`, `list_active_sessions`, `block_user` |
| **Organization** | `list_folders`, `create_or_update_folder`, `delete_folder`, `archive_chat`, `mute_chat`, `join_or_leave_chat`, `list_contacts`, `list_custom_emoji_packs`, `get_custom_emoji_pack` |
| **Real-Time Events** | `wait_for_new_message`, `wait_for_join_request` |
| **Export & Digest** | `export_chat_history`, `get_unread_digest` |
| **Stars & Voice AI** | `get_stars_status`, `get_stars_transactions`, `list_star_gifts`, `transcribe_voice` |
| **Bulk & Mirror** | `find_inactive_chats`, `bulk_archive_chats`, `bulk_mute_chats`, `copy_messages` |
| **Raw MTProto** | `mtproto_search_methods`, `mtproto_invoke` |

- **MCP Prompts:** `channel_audit(chat_id)`, `boost_makeover(chat_id, theme)`, `daily_unread_brief()`
- **MCP Resources:** `telegram://accounts`
- **Examples:** See [`examples/README.md`](examples/README.md)

## Safety Guardrails

Configure optional protections via `.env` (see [`.env.example`](.env.example)):

| Variable | Effect |
|---|---|
| `TELEGRAM_READ_ONLY=true` | Blocks all write/mutating operations globally |
| `TELEGRAM_ALLOWED_CHATS=-100...` | Restricts mutating operations to an explicit chat ID allowlist |
| `TELEGRAM_ALLOW_RAW_MTPROTO=false` | Disables `mtproto_invoke` while keeping all 90+ typed tools active |

- All 64-bit Telegram IDs (`document_id`, `custom_emoji_id`, `icon_emoji_id`, `background_emoji_id`) accept `int | str` and serialize losslessly as strings to avoid JSON/JS precision loss.
- Structured `FloodWaitError` responses include `retry_after_seconds`.
- `.env` and `*.session` are gitignored — never commit session credentials.

## FAQ

**How is `telegram-pro-mcp` different from other Telegram MCP servers?**  
Standard Telegram MCP servers only expose basic message reading/sending. `telegram-pro-mcp` supports **Channel & Account Stories**, **Boost Appearance (Lv.1–10)**, **Custom Emoji Reactions**, **Join Request Approvals**, **Telegram Stars**, **Native Voice Transcription**, **Browser SVG QR Login**, and a **Universal Raw MTProto Engine (`mtproto_invoke`)** covering 1,000+ official Telethon TL methods.

**Does it work with Antigravity, Claude Desktop, Cursor, and Windsurf?**  
Yes. It supports both `mcp` v1 and `mcp` v2 over `stdio`, `sse`, and `streamable-http`.

**Can I run it safely in read-only mode or restrict it to one channel?**  
Yes. Set `TELEGRAM_READ_ONLY=true` to block all write actions globally, or `TELEGRAM_ALLOWED_CHATS=-100...` to restrict mutations to specific chat IDs.

**Does it require a Telegram Bot Token?**  
No. It uses your Telegram user account via **MTProto (Telethon)**, which unlocks features the Bot API cannot access (Stories, Boost appearance, folders, reading full histories, Stars, and raw TL calls).

## Development

```bash
pip install -e ".[dev]"
pytest -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Released under the [MIT License](LICENSE).

