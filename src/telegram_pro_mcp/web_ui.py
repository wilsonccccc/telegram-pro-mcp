"""Zero-dependency local Web Setup & Config Dashboard (`tg-mcp-pro ui`)."""

from __future__ import annotations

import html
import json
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from . import __version__
from .client import ClientManager
from .config import Config


def _build_html(cfg: Config, accounts: list[str]) -> str:
    mcp_config = json.dumps(
        {
            "mcpServers": {
                "telegram-pro": {
                    "command": "tg-mcp-pro",
                    "args": ["serve"],
                    "env": {
                        "TELEGRAM_API_ID": str(cfg.api_id or "YOUR_API_ID"),
                        "TELEGRAM_API_HASH": cfg.api_hash or "YOUR_API_HASH",
                        "TELEGRAM_DEFAULT_ACCOUNT": cfg.default_account,
                        "TELEGRAM_READ_ONLY": str(cfg.read_only).lower(),
                        "TELEGRAM_ALLOW_RAW_MTPROTO": str(cfg.allow_raw_mtproto).lower(),
                    },
                }
            }
        },
        indent=2,
    )
    acc_badges = "".join(
        f'<span class="pill">👤 {html.escape(a)}{" (default)" if a == cfg.default_account else ""}</span>'
        for a in accounts
    ) or '<span class="pill warn">No local sessions yet — run `tg-mcp-pro login --qr`</span>'
    safe_transport = html.escape(cfg.transport)
    safe_mcp_config = html.escape(mcp_config)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>telegram-pro-mcp v{__version__} — Control Panel</title>
  <style>
    :root {{ --bg:#070b14; --card:#0f172a; --border:#1e293b; --fg:#f8fafc; --muted:#94a3b8; --accent:#06b6d4; --ok:#10b981; --warn:#f59e0b; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--fg); padding:24px; }}
    .wrap {{ max-width:860px; margin:0 auto; display:grid; gap:16px; }}
    .card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:18px 20px; }}
    h1 {{ margin:0 0 6px; font-size:22px; }}
    h2 {{ margin:0 0 10px; font-size:15px; color:var(--accent); }}
    p {{ margin:0; color:var(--muted); font-size:13px; }}
    .row {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:10px; }}
    .pill {{ background:#1e293b; border:1px solid #334155; padding:5px 10px; border-radius:999px; font-size:12px; }}
    .pill.ok {{ border-color:var(--ok); color:var(--ok); }}
    .pill.warn {{ border-color:var(--warn); color:var(--warn); }}
    pre {{ background:#020617; border:1px solid var(--border); border-radius:10px; padding:14px; overflow-x:auto; font-size:12px; color:#e2e8f0; }}
    button {{ background:var(--accent); color:#042f2e; font-weight:700; border:none; border-radius:8px; padding:8px 14px; cursor:pointer; font-size:13px; }}
    button:hover {{ opacity:0.9; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h1>⚡ telegram-pro-mcp <span class="pill ok">v{__version__}</span></h1>
      <p>Full-Spectrum Telegram MTProto MCP Server · 92 Native Tools + 1,000+ Raw MTProto APIs</p>
      <div class="row">
        <span class="pill {'ok' if cfg.api_id else 'warn'}">API Credentials: {'Configured' if cfg.api_id else 'Missing'}</span>
        <span class="pill">READ_ONLY: {str(cfg.read_only).lower()}</span>
        <span class="pill">RAW_MTPROTO: {str(cfg.allow_raw_mtproto).lower()}</span>
        <span class="pill">Transport: {safe_transport}</span>
      </div>
    </div>

    <div class="card">
      <h2>Saved Telegram Accounts</h2>
      <div class="row">{acc_badges}</div>
    </div>

    <div class="card">
      <h2>Drop-In MCP Config (Antigravity / Claude / Cursor / Windsurf)</h2>
      <pre id="cfg">{safe_mcp_config}</pre>
      <button onclick="navigator.clipboard.writeText(document.getElementById('cfg').textContent); this.textContent='Copied!'; setTimeout(()=>this.textContent='Copy JSON Config',1500);">Copy JSON Config</button>
    </div>

    <div class="card">
      <h2>Quick CLI Commands</h2>
      <pre>tg-mcp-pro login --qr               # Fast QR code login
tg-mcp-pro login --account work     # Add a second Telegram account
tg-mcp-pro accounts                 # List saved accounts
tg-mcp-pro serve                    # Run MCP server (stdio)</pre>
    </div>
  </div>
</body>
</html>"""


def run_ui(cfg: Config, host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    manager = ClientManager(cfg)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            html = _build_html(cfg, manager.list_local_accounts()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    server = HTTPServer((host, port), Handler)
    url = f"http://{host}:{port}"
    print(f"telegram-pro-mcp Setup UI running at {url} (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped UI server.")
    finally:
        server.server_close()
