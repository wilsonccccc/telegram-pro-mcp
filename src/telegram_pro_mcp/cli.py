"""CLI for telegram-pro-mcp: bulletproof browser-SVG QR & phone login, setup UI, and MCP server."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import inspect
import json
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

from telethon import TelegramClient
from telethon.errors import (
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)
from telethon.sessions import StringSession

from . import __version__
from .client import ClientManager
from .compat import MCPServer
from .config import Config
from .server import create_server


def _make_qr_svg(url: str) -> str:
    import qrcode
    from qrcode.image.svg import SvgPathImage

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(image_factory=SvgPathImage)
    return img.to_string(encoding="unicode")


class _LiveQRServer:
    """Tiny local HTTP server displaying an auto-refreshing, crisp black-on-white SVG QR."""

    def __init__(self) -> None:
        self.state: dict[str, Any] = {
            "status": "waiting",
            "version": 0,
            "svg": "",
            "message": "Scan with Telegram -> Settings -> Devices -> Link Desktop Device",
        }
        self._lock = threading.Lock()
        self._server: HTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.url: str = ""

    def update_qr(self, tg_url: str) -> None:
        svg = _make_qr_svg(tg_url)
        with self._lock:
            self.state["status"] = "waiting"
            self.state["version"] += 1
            self.state["svg"] = svg
            self.state["message"] = (
                "Telegram -> Settings -> Devices -> Link Desktop Device"
            )

    def set_status(self, status: str, message: str) -> None:
        with self._lock:
            self.state["status"] = status
            self.state["version"] += 1
            self.state["message"] = message

    def start(self) -> str:
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                if self.path.startswith("/status"):
                    with parent._lock:
                        payload = json.dumps(parent.state).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return

                html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>telegram-pro-mcp — QR Login</title>
  <style>
    body { margin:0; min-height:100vh; display:flex; align-items:center; justify-content:center;
           background:#070b14; color:#f8fafc; font-family:system-ui,-apple-system,Segoe UI,sans-serif; }
    .card { background:#0f172a; border:1px solid #1e293b; border-radius:20px; padding:28px 32px;
            text-align:center; max-width:420px; width:92%; box-shadow:0 20px 60px rgba(0,0,0,0.45); }
    h1 { margin:0 0 8px; font-size:20px; color:#38bdf8; }
    p { margin:0 0 18px; font-size:13px; color:#94a3b8; line-height:1.5; }
    .qr-box { background:#ffffff; border-radius:16px; padding:16px; display:inline-flex;
              align-items:center; justify-content:center; width:280px; height:280px; }
    .qr-box svg { width:100%; height:100%; display:block; }
    .status { margin-top:16px; font-size:13px; font-weight:600; color:#e2e8f0; }
    .status.ok { color:#10b981; }
    .status.twofa { color:#f59e0b; }
  </style>
</head>
<body>
  <div class="card">
    <h1>⚡ telegram-pro-mcp QR Login</h1>
    <p>Open Telegram on your phone:<br/><strong>Settings → Devices → Link Desktop Device</strong></p>
    <div id="qr" class="qr-box">Loading QR...</div>
    <div id="st" class="status">Waiting for scan (auto-refreshes automatically)...</div>
  </div>
  <script>
    let lastVer = -1;
    async function poll() {
      try {
        const r = await fetch('/status', { cache: 'no-store' });
        const d = await r.json();
        if (d.version !== lastVer) {
          lastVer = d.version;
          const qr = document.getElementById('qr');
          const st = document.getElementById('st');
          if (d.status === 'waiting') {
            qr.innerHTML = d.svg;
            st.className = 'status';
            st.textContent = 'Ready to scan (auto-refreshes every 25s)...';
          } else if (d.status === '2fa') {
            qr.innerHTML = '<div style="color:#0f172a;font-size:18px;font-weight:700;">✅ QR Scanned!<br/><br/>Enter your 2FA password in the terminal.</div>';
            st.className = 'status twofa';
            st.textContent = d.message;
          } else if (d.status === 'done') {
            qr.innerHTML = '<div style="color:#059669;font-size:20px;font-weight:700;">🎉 Signed In!<br/><br/>You can close this tab.</div>';
            st.className = 'status ok';
            st.textContent = d.message;
            return;
          }
        }
      } catch (e) {}
      setTimeout(poll, 1000);
    }
    poll();
  </script>
</body>
</html>""".encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)

            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        port = self._server.server_address[1]
        self.url = f"http://127.0.0.1:{port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


def _normalize_phone(raw: str) -> str:
    cleaned = "".join(ch for ch in raw.strip() if ch.isdigit() or ch == "+")
    return cleaned


async def _sign_in_2fa(client: TelegramClient, show_password: bool) -> None:
    for attempt in range(1, 4):
        prompt = f"2FA Cloud Password (attempt {attempt}/3): "
        raw = input(prompt) if show_password else getpass.getpass(prompt)
        pwd = raw.rstrip("\r\n")
        try:
            await client.sign_in(password=pwd)
            return
        except PasswordHashInvalidError:
            print(
                "Invalid 2FA password. Try again "
                "(tip: pass --show-password if pasting in Windows terminal)."
            )
    raise SystemExit("Too many failed 2FA password attempts. Login aborted.")


async def _interactive_login(
    account: str,
    export_string: bool,
    use_qr: bool,
    show_password: bool,
    no_browser: bool = False,
) -> None:
    cfg = Config.from_env()

    api_id = cfg.api_id
    api_hash = cfg.api_hash

    if not api_id:
        while True:
            raw_id = input("Enter TELEGRAM_API_ID (from https://my.telegram.org/apps): ").strip()
            if raw_id.isdigit():
                api_id = int(raw_id)
                break
            print("TELEGRAM_API_ID must be a number.")
    if not api_hash:
        api_hash = input("Enter TELEGRAM_API_HASH: ").strip()

    cfg.session_dir.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(c for c in account if c.isalnum() or c in {"-", "_"}) or "default"
    session_file = cfg.session_dir / safe_name

    session = StringSession() if export_string else str(session_file)
    client = TelegramClient(session, api_id, api_hash)
    await client.connect()

    qr_server: _LiveQRServer | None = None
    try:
        if not await client.is_user_authorized():
            if use_qr:
                qr_server = _LiveQRServer()
                qr_page_url = qr_server.start()
                print(f"\nOpening crisp live QR login page: {qr_page_url}")
                print("Scan with Telegram -> Settings -> Devices -> Link Desktop Device\n")
                qr_login = await client.qr_login()
                qr_server.update_qr(qr_login.url)
                if not no_browser:
                    webbrowser.open(qr_page_url)

                for refresh in range(1, 12):
                    try:
                        await qr_login.wait(timeout=25)
                        break
                    except asyncio.TimeoutError:
                        print(f"QR refreshed ({refresh}/11) - browser QR updated automatically.")
                        await qr_login.recreate()
                        qr_server.update_qr(qr_login.url)
                    except SessionPasswordNeededError:
                        qr_server.set_status("2fa", "QR Scanned! Enter your 2FA password in the terminal.")
                        print("\nQR scanned! Two-Step Verification (2FA) is enabled.")
                        await _sign_in_2fa(client, show_password)
                        break
                else:
                    raise SystemExit("QR login timed out. Run `tg-mcp-pro login --qr` again.")
            else:
                while True:
                    raw_phone = input(
                        "Phone number WITH country code (must start with +, e.g. +15550001234): "
                    )
                    phone = _normalize_phone(raw_phone)
                    if not phone.startswith("+") or len(phone) < 10:
                        print("Please include '+' and your country code (example: +15550001234).")
                        continue
                    try:
                        await client.send_code_request(phone)
                        break
                    except PhoneNumberInvalidError:
                        print(f"Invalid phone number '{phone}'. Include +country code and try again.")
                    except FloodWaitError as fw:
                        raise SystemExit(
                            f"Telegram rate limit hit. Wait {fw.seconds}s or use `tg-mcp-pro login --qr`."
                        )

                for attempt in range(1, 4):
                    code = input(f"Telegram login code (attempt {attempt}/3): ").strip()
                    try:
                        await client.sign_in(phone, code)
                        break
                    except PhoneCodeInvalidError:
                        print("Invalid code. Please try again.")
                    except PhoneCodeExpiredError:
                        print("Code expired. Sending a new code...")
                        await client.send_code_request(phone)
                    except SessionPasswordNeededError:
                        await _sign_in_2fa(client, show_password)
                        break
                else:
                    raise SystemExit("Too many invalid code attempts. Login aborted.")

        me = await client.get_me()
        if qr_server is not None:
            qr_server.set_status("done", f"Signed in as {me.first_name} (@{me.username})!")
            await asyncio.sleep(1.5)

        print(f"\nSigned in as: {me.first_name} (@{me.username}) [id={me.id}]")

        if export_string:
            print("\nTELEGRAM_SESSION_STRING (keep secret!):")
            print(client.session.save())
        else:
            print(f"Session saved to: {session_file}.session")

        snippet = {
            "mcpServers": {
                "telegram-pro": {
                    "command": "tg-mcp-pro",
                    "args": ["serve"],
                    "env": {
                        "TELEGRAM_API_ID": str(api_id),
                        "TELEGRAM_API_HASH": api_hash,
                        "TELEGRAM_DEFAULT_ACCOUNT": safe_name,
                    },
                }
            }
        }
        print("\nAdd this to your MCP client config (Antigravity / Claude / Cursor):")
        print(json.dumps(snippet, indent=2))
    finally:
        if qr_server is not None:
            qr_server.stop()
        await client.disconnect()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="tg-mcp-pro",
        description="telegram-pro-mcp — Full-spectrum Telegram MTProto MCP Server",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    login_p = sub.add_parser(
        "login",
        help="Sign in to a Telegram account (browser SVG QR or phone) and save session",
    )
    login_p.add_argument("--account", default="default", help="Account alias (default: default)")
    login_p.add_argument(
        "--qr",
        action="store_true",
        help="Open a live auto-refreshing SVG QR code in your browser",
    )
    login_p.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not auto-open browser when using --qr (prints local URL instead)",
    )
    login_p.add_argument(
        "--show-password",
        action="store_true",
        help="Echo 2FA password while typing (helpful if pasting in Windows terminals)",
    )
    login_p.add_argument(
        "--string-session",
        action="store_true",
        help="Print a StringSession instead of saving a .session file",
    )

    sub.add_parser("accounts", help="List saved local Telegram accounts")

    ui_p = sub.add_parser("ui", help="Launch local web Setup & Config Dashboard in your browser")
    ui_p.add_argument("--port", type=int, default=8765, help="Local port (default: 8765)")
    ui_p.add_argument("--no-browser", action="store_true", help="Do not auto-open browser")

    serve_p = sub.add_parser("serve", help="Run the MCP server (default)")
    serve_p.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default=None,
        help="MCP transport mode (overrides TELEGRAM_MCP_TRANSPORT)",
    )
    serve_p.add_argument("--env", default=None, help="Optional path to .env file")

    args = parser.parse_args(argv)

    if args.command == "login":
        try:
            asyncio.run(
                _interactive_login(
                    args.account,
                    args.string_session,
                    args.qr,
                    args.show_password,
                    args.no_browser,
                )
            )
        except KeyboardInterrupt:
            print("\nLogin cancelled.")
        return

    if args.command == "accounts":
        cfg = Config.from_env()
        accounts = ClientManager(cfg).list_local_accounts()
        if not accounts:
            print("No saved accounts yet. Run `tg-mcp-pro login --qr`.")
            return
        print(f"Configured accounts ({cfg.session_dir}):")
        for acc in accounts:
            mark = " (default)" if acc == cfg.default_account else ""
            src = " [StringSession]" if acc == cfg.default_account and cfg.session_string else ""
            print(f"  - {acc}{mark}{src}")
        return

    if args.command == "ui":
        from .web_ui import run_ui

        cfg = Config.from_env()
        run_ui(cfg, port=args.port, open_browser=not args.no_browser)
        return

    env_path = Path(args.env) if getattr(args, "env", None) else None
    cfg = Config.from_env(env_path)
    if getattr(args, "transport", None):
        cfg.transport = args.transport

    mcp = create_server(cfg)
    if cfg.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        run_kwargs: dict[str, Any] = {}
        if "host" not in inspect.signature(MCPServer.__init__).parameters:
            run_kwargs["host"] = cfg.host
            run_kwargs["port"] = cfg.port
        mcp.run(transport=cfg.transport, **run_kwargs)


if __name__ == "__main__":
    main(sys.argv[1:])
