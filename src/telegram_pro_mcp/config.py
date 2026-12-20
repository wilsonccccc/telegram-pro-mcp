"""Configuration and safety guardrails for telegram-pro-mcp."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int_set(value: str | None) -> set[int]:
    if not value or not value.strip():
        return set()
    result: set[int] = set()
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            result.add(int(part))
        except ValueError:
            continue
    return result


@dataclass(slots=True)
class Config:
    api_id: int
    api_hash: str
    session_string: str | None = None
    session_dir: Path = field(
        default_factory=lambda: Path.home() / ".telegram-pro-mcp" / "sessions"
    )
    default_account: str = "default"
    read_only: bool = False
    allowed_chats: set[int] = field(default_factory=set)
    allow_raw_mtproto: bool = True
    transport: str = "stdio"
    host: str = "127.0.0.1"
    port: int = 8765

    @classmethod
    def from_env(cls, env_path: str | Path | None = None) -> "Config":
        if env_path:
            load_dotenv(env_path)
        else:
            load_dotenv()

        api_id_raw = os.getenv("TELEGRAM_API_ID", "").strip()
        api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()
        api_id = int(api_id_raw) if api_id_raw.isdigit() else 0

        session_dir_raw = os.getenv("TELEGRAM_SESSION_DIR", "").strip()
        session_dir = (
            Path(session_dir_raw).expanduser()
            if session_dir_raw
            else Path.home() / ".telegram-pro-mcp" / "sessions"
        )

        return cls(
            api_id=api_id,
            api_hash=api_hash,
            session_string=os.getenv("TELEGRAM_SESSION_STRING", "").strip() or None,
            session_dir=session_dir,
            default_account=os.getenv("TELEGRAM_DEFAULT_ACCOUNT", "default").strip()
            or "default",
            read_only=_parse_bool(os.getenv("TELEGRAM_READ_ONLY"), False),
            allowed_chats=_parse_int_set(os.getenv("TELEGRAM_ALLOWED_CHATS")),
            allow_raw_mtproto=_parse_bool(os.getenv("TELEGRAM_ALLOW_RAW_MTPROTO"), True),
            transport=os.getenv("TELEGRAM_MCP_TRANSPORT", "stdio").strip().lower()
            or "stdio",
            host=os.getenv("TELEGRAM_MCP_HOST", "127.0.0.1").strip() or "127.0.0.1",
            port=int(os.getenv("TELEGRAM_MCP_PORT", "8765").strip() or "8765"),
        )

    def ensure_credentials(self) -> None:
        if not self.api_id or not self.api_hash:
            raise RuntimeError(
                "Missing TELEGRAM_API_ID or TELEGRAM_API_HASH. "
                "Get them from https://my.telegram.org/apps and set them in .env "
                "or run `tg-mcp-pro login`."
            )

    def ensure_write_allowed(self, action: str) -> None:
        if self.read_only:
            raise PermissionError(
                f"Blocked write action '{action}': TELEGRAM_READ_ONLY is enabled."
            )

    def ensure_chat_allowed(self, chat_id: int | None) -> None:
        if self.allowed_chats and chat_id is not None:
            if chat_id not in self.allowed_chats:
                raise PermissionError(
                    f"Chat {chat_id} is not in TELEGRAM_ALLOWED_CHATS allowlist."
                )

    def ensure_raw_mtproto_allowed(self) -> None:
        if not self.allow_raw_mtproto:
            raise PermissionError(
                "Raw MTProto invocation is disabled (TELEGRAM_ALLOW_RAW_MTPROTO=false)."
            )
