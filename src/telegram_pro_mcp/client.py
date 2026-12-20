"""Multi-account Telethon client manager with lazy connections."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from telethon import TelegramClient
from telethon.sessions import StringSession

from .config import Config
from .helpers import format_entity_summary


class ClientManager:
    """Manages one or more authenticated Telethon clients by account name."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self._clients: dict[str, TelegramClient] = {}
        self._lock = asyncio.Lock()

    def session_path(self, account: str) -> Path:
        self.config.session_dir.mkdir(parents=True, exist_ok=True)
        safe_name = "".join(c for c in account if c.isalnum() or c in {"-", "_"}) or "default"
        return self.config.session_dir / f"{safe_name}.session"

    def list_local_accounts(self) -> list[str]:
        accounts: set[str] = set()
        if self.config.session_string:
            accounts.add(self.config.default_account)
        if self.config.session_dir.exists():
            for p in self.config.session_dir.glob("*.session"):
                accounts.add(p.stem)
        return sorted(accounts)

    async def get_client(self, account: str | None = None) -> TelegramClient:
        name = (account or self.config.default_account).strip() or "default"

        async with self._lock:
            existing = self._clients.get(name)
            if existing is not None:
                if not existing.is_connected():
                    await existing.connect()
                return existing

            self.config.ensure_credentials()

            if name == self.config.default_account and self.config.session_string:
                session: Any = StringSession(self.config.session_string)
            else:
                path = self.session_path(name)
                if not path.exists():
                    raise RuntimeError(
                        f"No session found for account '{name}' at {path}. "
                        f"Run `tg-mcp-pro login --account {name}` first."
                    )
                session = str(path.with_suffix(""))

            client = TelegramClient(session, self.config.api_id, self.config.api_hash)
            try:
                await client.connect()
                if not await client.is_user_authorized():
                    await client.disconnect()
                    raise RuntimeError(
                        f"Telegram account '{name}' is not authorized. "
                        f"Run `tg-mcp-pro login --account {name}` to sign in."
                    )
            except Exception:
                if client.is_connected():
                    await client.disconnect()
                raise

            self._clients[name] = client
            return client

    async def get_accounts_info(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for name in self.list_local_accounts():
            try:
                client = await self.get_client(name)
                me = await client.get_me()
                info = format_entity_summary(me)
                info["account"] = name
                info["default"] = name == self.config.default_account
                info["connected"] = True
                results.append(info)
            except Exception as exc:
                results.append(
                    {
                        "account": name,
                        "default": name == self.config.default_account,
                        "connected": False,
                        "error": str(exc),
                    }
                )
        return results

    async def disconnect_all(self) -> None:
        async with self._lock:
            for client in self._clients.values():
                if client.is_connected():
                    await client.disconnect()
            self._clients.clear()
