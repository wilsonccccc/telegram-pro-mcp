# Security Policy

## Protecting Your Telegram Session
- **Never commit** `.env`, `*.session`, or `TELEGRAM_SESSION_STRING` to Git.
- Use `TELEGRAM_READ_ONLY=true` if you only want AI agents to read/analyze chats without mutating anything.
- Use `TELEGRAM_ALLOWED_CHATS=-100...` to restrict write access to specific chats/channels.
- Set `TELEGRAM_ALLOW_RAW_MTPROTO=false` if you want to disable the universal `mtproto_invoke` tool.

## Reporting Vulnerabilities
Please open a private security advisory on GitHub rather than a public issue.
