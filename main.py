import os
import re
import sys
import glob
import json
import time
import html
import random
import string
import socket
import asyncio
import sqlite3
import logging
import argparse
import importlib

try:
    import psutil
    HAS_PSUTIL = True
except Exception:
    HAS_PSUTIL = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
MODULES_DIR = os.path.join(BASE_DIR, "modules")
os.makedirs(MODULES_DIR, exist_ok=True)
if MODULES_DIR not in sys.path:
    sys.path.insert(0, MODULES_DIR)

from aiohttp import web
from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.network.connection.tcpmtproxy import ConnectionTcpMTProxyRandomizedIntermediate
from telethon.network.connection.tcpobfuscated import ConnectionTcpObfuscated

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


class _TelethonNoiseFilter(logging.Filter):
    def filter(self, record):
        if record.name.startswith("telethon"):
            msg = record.getMessage()
            noise_markers = (
                "Remaining bytes:",
                "remaining data",
                "Could not find a matching Constructor ID",
                "Got difference for",
                "Unhandled error while processing msgs",
            )
            if any(m in msg for m in noise_markers):
                return False
            if record.exc_info and record.exc_info[0] and "TypeNotFoundError" in record.exc_info[0].__name__:
                return False
        return True


for _handler in logging.getLogger().handlers:
    _handler.addFilter(_TelethonNoiseFilter())


# Runtime globals (initialized in run_from_cli)
DATA_ROOT = BASE_DIR
START_TS = time.time()
LOADED_MODULES = 0
app = None
bot = None
web_runner = None


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nightmare",
        description="Nightmare Core (Cross Userbot) — Hikka-compatible headless launcher",
    )
    parser.add_argument(
        "--no-web",
        action="store_true",
        default=False,
        help="Disable the built-in status web panel and /health endpoint.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port for the status web panel (/, /panel) and /health endpoint (overrides SERVER_PORT/PORT).",
    )
    parser.add_argument(
        "--root",
        action="store_true",
        default=False,
        help="Allow running as root (Hikka compatibility flag).",
    )
    parser.add_argument(
        "--no-root",
        action="store_true",
        default=False,
        help="Compatibility flag (no-op).",
    )
    parser.add_argument(
        "--proxy-pass",
        action="store_true",
        default=False,
        help="Compatibility flag for reverse-proxied deployments (no-op).",
    )
    parser.add_argument(
        "--data-root",
        type=str,
        default=None,
        help="Directory for .env, session files, and runtime JSON configs.",
    )
    parser.add_argument(
        "--api-id",
        type=int,
        default=None,
        help="Telegram API_ID override (takes precedence over environment/.env).",
    )
    parser.add_argument(
        "--api-hash",
        type=str,
        default=None,
        help="Telegram API_HASH override (takes precedence over environment/.env).",
    )
    parser.add_argument(
        "--session",
        type=str,
        default=None,
        help="Telethon StringSession or .session path override.",
    )
    parser.add_argument(
        "--bot-token",
        type=str,
        default=None,
        help="Assistant BOT_TOKEN override.",
    )
    return parser


def parse_cli_args(argv=None):
    parser = build_arg_parser()
    args, unknown = parser.parse_known_args(argv)
    if unknown:
        print(f"[INFO] Ignoring unknown hosting flags: {' '.join(unknown)}", flush=True)
    return args


def _resolve_session(session_value: str, data_root: str):
    """Supports both Telethon StringSession strings and .session file paths."""
    val = (session_value or "nightmare_session").strip()
    is_path = (
        val.endswith(".session")
        or os.path.exists(val)
        or os.path.exists(f"{val}.session")
        or os.path.exists(os.path.join(data_root, val))
        or os.path.exists(os.path.join(data_root, f"{val}.session"))
        or "/" in val
        or "\\" in val
    )
    if not is_path and len(val) > 50:
        try:
            return StringSession(val)
        except Exception as e:
            print(f"[CRITICAL] Invalid Telethon StringSession in SESSION: {e}", flush=True)
            sys.exit(1)
    if not os.path.isabs(val):
        return os.path.join(data_root, val)
    return val


def _harden_sqlite_session(client, label: str):
    """Protects SQLite session writes against transient disk-full / locked errors."""
    sess = getattr(client, "session", None)
    if not sess:
        return
    for method_name in ("process_entities", "save", "set_update_state"):
        orig = getattr(sess, method_name, None)
        if not callable(orig):
            continue

        def _make_safe(fn, mname):
            def _wrapped(*args, **kwargs):
                try:
                    return fn(*args, **kwargs)
                except sqlite3.OperationalError as e:
                    if "full" in str(e).lower() or "locked" in str(e).lower():
                        logging.warning(f"[SAFE-SQLITE] {label}.{mname} skipped transient DB error: {e}")
                        return None
                    raise
            return _wrapped

        setattr(sess, method_name, _make_safe(orig, method_name))


def _load_saved_bot_token(cli_bot_token=None) -> str:
    if cli_bot_token and str(cli_bot_token).strip():
        return str(cli_bot_token).strip()
    token = (os.getenv("BOT_TOKEN") or "").strip()
    if token:
        return token
    for base in (DATA_ROOT, BASE_DIR):
        token_file = os.path.join(base, "bot_token.txt")
        if os.path.exists(token_file):
            try:
                with open(token_file, "r", encoding="utf-8") as f:
                    saved = f.read().strip()
                    if saved:
                        return saved
            except Exception:
                pass
    return ""


def _persist_bot_token(token: str):
    """Saves auto-created BOT_TOKEN to .env (or bot_token.txt fallback) so bootstrap runs once."""
    if not token:
        return
    os.environ["BOT_TOKEN"] = token
    env_path = os.path.join(DATA_ROOT, ".env")
    try:
        lines = []
        updated = False
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
            new_lines = []
            for line in lines:
                if line.strip().startswith("BOT_TOKEN="):
                    new_lines.append(f"BOT_TOKEN={token}")
                    updated = True
                else:
                    new_lines.append(line)
            lines = new_lines
        if not updated:
            lines.append(f"BOT_TOKEN={token}")
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print("[OK] Saved auto-created BOT_TOKEN to .env", flush=True)
        return
    except Exception as e:
        logging.warning(f"[WARN] Could not write BOT_TOKEN to .env ({e}), falling back to bot_token.txt")

    try:
        with open(os.path.join(DATA_ROOT, "bot_token.txt"), "w", encoding="utf-8") as f:
            f.write(token + "\n")
        print("[OK] Saved auto-created BOT_TOKEN to bot_token.txt", flush=True)
    except Exception as e:
        logging.warning(f"[WARN] Could not persist BOT_TOKEN: {e}")


async def auto_create_bot(client) -> str:
    """Creates an inline Assistant Bot via @BotFather on first launch."""
    print("[INFO] BOT_TOKEN not provided. Attempting auto-creation via @BotFather...", flush=True)
    try:
        async with client.conversation("@BotFather", timeout=15) as conv:
            try:
                await conv.send_message("/cancel")
                await conv.get_response()
            except Exception:
                pass

            await conv.send_message("/newbot")
            resp = await conv.get_response()
            resp_text = resp.text or ""
            if "20 bots" in resp_text or "Sorry" in resp_text:
                print(f"[WARN] @BotFather rejected /newbot (limit or restriction): {resp_text[:120]}", flush=True)
                return ""

            await conv.send_message("Nightmare Assistant")
            await conv.get_response()

            for _ in range(5):
                rand_str = "".join(random.choices(string.ascii_letters + string.digits, k=8))
                username = f"Nghtmr_{rand_str}_bot"
                await conv.send_message(username)
                resp = await conv.get_response()

                match = re.search(r"(\d+:[a-zA-Z0-9_-]+)", resp.text or "")
                if match:
                    token = match.group(1)
                    try:
                        await conv.send_message("/setinline")
                        await conv.get_response()
                        await conv.send_message(f"@{username}")
                        await conv.get_response()
                        await conv.send_message("Nightmare Core")
                        await conv.get_response()
                    except Exception:
                        pass
                    print(f"[OK] Assistant Bot @{username} created via @BotFather.", flush=True)
                    return token
    except Exception as e:
        print(f"[WARN] @BotFather auto-create failed: {e}", flush=True)
        return ""
    print("[WARN] @BotFather did not return a token after 5 attempts.", flush=True)
    return ""


async def _bootstrap_clients(cli_bot_token=None):
    await app.connect()
    if not await app.is_user_authorized():
        print(
            "[CRITICAL] User session is not authorized! "
            "Provide a valid Telethon StringSession in SESSION or a pre-authorized .session file.",
            flush=True,
        )
        await app.disconnect()
        sys.exit(1)

    me = await app.get_me()
    app.owner_id = me.id
    app.owner_name = f"@{me.username}" if me.username else (me.first_name or "User")
    print(f"[OK] Authorized as {app.owner_name} (ID: {app.owner_id})", flush=True)

    bot_token = _load_saved_bot_token(cli_bot_token)
    if not bot_token:
        bot_token = await auto_create_bot(app)
        if bot_token:
            _persist_bot_token(bot_token)

    if bot_token:
        try:
            await bot.start(bot_token=bot_token)
            app.bot = bot
            print("[OK] Assistant Bot connected.", flush=True)
        except Exception as e:
            app.bot = None
            print(f"[WARN] Failed to start Assistant Bot (continuing without inline panel): {e}", flush=True)
    else:
        print("[WARN] Assistant Bot disabled (no BOT_TOKEN). Userbot will run without .menu.", flush=True)


def _format_uptime(seconds: int) -> str:
    days, rem = divmod(max(0, int(seconds)), 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    if minutes or hours or days:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


def _get_ram_usage_str() -> str:
    if HAS_PSUTIL:
        try:
            proc = psutil.Process(os.getpid())
            rss_mb = proc.memory_info().rss / (1024 * 1024)
            vm = psutil.virtual_memory()
            tot_mb = vm.total / (1024 * 1024)
            return f"{rss_mb:.1f} MB (process) / {tot_mb:.0f} MB (host)"
        except Exception:
            pass
    if os.path.exists("/proc/self/status"):
        try:
            with open("/proc/self/status", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        kb = int(line.split()[1])
                        return f"{kb / 1024:.1f} MB (process)"
        except Exception:
            pass
    return "N/A"


def _render_status_panel() -> str:
    connected = bool(app is not None and app.is_connected())
    assistant_ok = bool(app is not None and app.bot is not None and app.bot.is_connected())
    uptime_sec = int(time.time() - START_TS)
    uptime_human = _format_uptime(uptime_sec)
    ram_str = _get_ram_usage_str()
    owner_label = html.escape(getattr(app, "owner_name", "N/A") if app is not None else "N/A")

    status_badge = "[ONLINE]" if connected else "[OFFLINE]"
    status_class = "badge-ok" if connected else "badge-err"
    bot_badge = "[OK]" if assistant_ok else "[DISABLED]"
    bot_class = "badge-ok" if assistant_ok else "badge-muted"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="15">
<title>NIGHTMARE CORE // STATUS PANEL</title>
<style>
  :root {{
    --bg: #0b0c10;
    --panel: #12141a;
    --border: #242834;
    --text: #e4e7ef;
    --muted: #8b93a7;
    --ok: #2ecc71;
    --err: #e74c3c;
    --accent: #c0392b;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: var(--bg);
    color: var(--text);
    font-family: "JetBrains Mono", "Fira Code", Consolas, "Courier New", monospace;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }}
  .card {{
    width: 100%;
    max-width: 680px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-top: 2px solid var(--accent);
    padding: 28px;
  }}
  .header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding-bottom: 18px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 20px;
  }}
  .title {{
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 0.08em;
  }}
  .badge {{
    font-size: 12px;
    font-weight: 700;
    padding: 4px 10px;
    border: 1px solid currentColor;
    letter-spacing: 0.06em;
  }}
  .badge-ok {{ color: var(--ok); }}
  .badge-err {{ color: var(--err); }}
  .badge-muted {{ color: var(--muted); }}
  .grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
  }}
  @media (max-width: 540px) {{
    .grid {{ grid-template-columns: 1fr; }}
  }}
  .metric {{
    background: #0e1016;
    border: 1px solid var(--border);
    padding: 14px 16px;
  }}
  .label {{
    font-size: 11px;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-bottom: 6px;
  }}
  .value {{
    font-size: 14px;
    font-weight: 600;
    word-break: break-word;
  }}
  .footer {{
    margin-top: 22px;
    padding-top: 16px;
    border-top: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    font-size: 12px;
    color: var(--muted);
  }}
  a {{
    color: var(--text);
    text-decoration: none;
    border-bottom: 1px dashed var(--muted);
  }}
  a:hover {{ color: var(--ok); border-color: var(--ok); }}
</style>
</head>
<body>
  <main class="card">
    <header class="header">
      <div class="title">NIGHTMARE CORE // STATUS PANEL</div>
      <div class="badge {status_class}">{status_badge}</div>
    </header>
    <section class="grid">
      <div class="metric">
        <div class="label">Telegram Connection</div>
        <div class="value"><span class="{status_class}">{status_badge}</span> ({owner_label})</div>
      </div>
      <div class="metric">
        <div class="label">Assistant Bot</div>
        <div class="value"><span class="{bot_class}">{bot_badge}</span></div>
      </div>
      <div class="metric">
        <div class="label">Uptime</div>
        <div class="value">{uptime_human} ({uptime_sec}s)</div>
      </div>
      <div class="metric">
        <div class="label">Loaded Modules</div>
        <div class="value">[OK] {LOADED_MODULES}</div>
      </div>
      <div class="metric">
        <div class="label">Memory Usage</div>
        <div class="value">{html.escape(ram_str)}</div>
      </div>
      <div class="metric">
        <div class="label">Health Endpoint</div>
        <div class="value"><a href="/health">GET /health (JSON)</a></div>
      </div>
    </section>
    <footer class="footer">
      <span>CORE: NIGHTMARE // AUTHOR: @yaficus</span>
      <span>AUTO-REFRESH: 15s</span>
    </footer>
  </main>
</body>
</html>"""


async def _handle_health(request):
    connected = bool(app is not None and app.is_connected())
    payload = {
        "status": "ok",
        "bot": "nightmare-core",
        "connected": connected,
        "modules": LOADED_MODULES,
        "uptime_sec": int(time.time() - START_TS),
    }
    return web.json_response(payload)


async def _handle_panel(request):
    return web.Response(text=_render_status_panel(), content_type="text/html", charset="utf-8")


async def start_web_server(port: int, no_web: bool = False):
    global web_runner
    if no_web:
        print("[INFO] Web server disabled via --no-web.", flush=True)
        return
    if not port or port <= 0:
        return
    try:
        app_web = web.Application()
        app_web.router.add_get("/", _handle_panel)
        app_web.router.add_get("/panel", _handle_panel)
        app_web.router.add_get("/health", _handle_health)
        runner = web.AppRunner(app_web)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", port)
        await site.start()
        web_runner = runner
        print(f"[OK] Status panel listening on http://0.0.0.0:{port}/panel (health: /health)", flush=True)
    except OSError as e:
        if getattr(e, "errno", None) == 98:
            print(f"[INFO] Port {port} already in use; skipping status web-server.", flush=True)
        else:
            logging.exception(f"[ERR] start_web_server failed: {e}")
    except Exception as e:
        logging.exception(f"[ERR] start_web_server failed: {e}")


async def on_startup(web_port: int, no_web: bool):
    await start_web_server(web_port, no_web=no_web)
    restart_file = os.path.join(DATA_ROOT, ".restart_msg")
    if os.path.exists(restart_file):
        try:
            with open(restart_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            await app.edit_message(
                data["chat_id"],
                data["msg_id"],
                "🩸 **Cross восстал из пепла. Перезагрузка завершена.**",
            )
            os.remove(restart_file)
        except Exception as e:
            logging.exception(f"[ERR] Failed to process restart message: {e}")

    if app.bot is not None and app.bot.is_connected():
        try:
            bot_me = await app.bot.get_me()
            await app.send_message(bot_me.username, "/start", silent=True)
        except Exception as e:
            logging.warning(f"[WARN] Failed to send /start to assistant bot: {e}")


async def _connection_watchdog():
    """Exits with code 1 if Telethon stays disconnected >30s so Docker/LumiHost restarts it."""
    disconnected_sec = 0
    while True:
        await asyncio.sleep(5)
        if app.is_connected():
            disconnected_sec = 0
        else:
            disconnected_sec += 5
            logging.warning(f"[WATCHDOG] Userbot disconnected for {disconnected_sec}s...")
            if disconnected_sec >= 30:
                logging.error("[WATCHDOG] Disconnected >= 30s -> exiting for supervisor restart.")
                os._exit(1)


def _load_modules() -> int:
    global LOADED_MODULES
    loaded = 0
    core_glob = os.path.join(BASE_DIR, "core", "*.py")
    for file in sorted(glob.glob(core_glob)):
        module_name = os.path.basename(file)[:-3]
        if module_name != "__init__":
            try:
                mod = importlib.import_module(f"core.{module_name}")
                if hasattr(mod, "register"):
                    mod.register(app)
                    loaded += 1
            except Exception as e:
                print(f"[ERR] Failed to load core.{module_name}: {e}", flush=True)

    modules_glob = os.path.join(MODULES_DIR, "*.py")
    for file in sorted(glob.glob(modules_glob)):
        module_name = os.path.basename(file)[:-3]
        if module_name != "__init__":
            try:
                mod = importlib.import_module(f"modules.{module_name}")
                if hasattr(mod, "register"):
                    mod.register(app)
                    loaded += 1
            except Exception as e:
                print(f"[ERR] Failed to load modules.{module_name}: {e}", flush=True)

    LOADED_MODULES = loaded
    print(f"[OK] Modules loaded: {loaded}", flush=True)
    return loaded


def run_from_cli(argv=None):
    global DATA_ROOT, START_TS, app, bot, web_runner

    args = parse_cli_args(argv)
    START_TS = time.time()

    in_container = (
        os.getenv("LUMIHOST", "").strip().lower() in ("true", "1", "yes")
        or os.getenv("DOCKER", "").strip().lower() in ("true", "1", "yes")
        or os.path.exists("/.dockerenv")
    )

    if args.data_root:
        DATA_ROOT = os.path.abspath(os.path.expanduser(args.data_root))
        os.makedirs(DATA_ROOT, exist_ok=True)
    elif in_container and os.path.isdir("/data"):
        DATA_ROOT = "/data"
    else:
        DATA_ROOT = BASE_DIR

    os.chdir(DATA_ROOT)

    # Load .env from DATA_ROOT first, then BASE_DIR fallback
    env_in_data = os.path.join(DATA_ROOT, ".env")
    env_in_base = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_in_data):
        load_dotenv(env_in_data)
    if env_in_base != env_in_data and os.path.exists(env_in_base):
        load_dotenv(env_in_base)
    load_dotenv()

    # Resolve API credentials (CLI overrides env/.env)
    api_id_raw = str(args.api_id) if args.api_id is not None else (os.getenv("API_ID") or "").strip()
    api_hash = args.api_hash.strip() if args.api_hash else (os.getenv("API_HASH") or "").strip()

    if not api_id_raw or not api_hash or api_id_raw == "YOUR_API_ID" or not api_id_raw.isdigit():
        print("[CRITICAL] API_ID (integer) and API_HASH must be set via CLI (--api-id/--api-hash), environment, or .env!", flush=True)
        sys.exit(1)

    api_id = int(api_id_raw)

    # Proxy configuration (disabled by default for headless server/Docker deployments)
    proxy_type = os.getenv("PROXY_TYPE", "mtproto").strip().lower()
    proxy_host = os.getenv("PROXY_HOST", "127.0.0.1").strip()
    proxy_port = int(os.getenv("PROXY_PORT", "1443") or "1443")
    proxy_secret = os.getenv("PROXY_SECRET", "").strip()
    use_proxy = os.getenv("USE_PROXY", "False").strip().lower() in ("true", "1", "yes")

    if use_proxy and proxy_host in ("127.0.0.1", "localhost"):
        _sock = socket.socket()
        _sock.settimeout(1.5)
        try:
            _sock.connect((proxy_host, proxy_port))
            _sock.close()
        except Exception:
            print(f"[INFO] Local proxy {proxy_host}:{proxy_port} unreachable. Falling back to direct connection.", flush=True)
            use_proxy = False

    client_kwargs = {}
    if use_proxy:
        if proxy_type == "mtproto":
            client_kwargs["proxy"] = (proxy_host, proxy_port, proxy_secret)
            client_kwargs["connection"] = ConnectionTcpMTProxyRandomizedIntermediate
            print(f"[INFO] Using MTProto proxy {proxy_host}:{proxy_port}", flush=True)
        elif proxy_type in ("socks5", "socks4", "http"):
            client_kwargs["proxy"] = (proxy_type, proxy_host, proxy_port)
            print(f"[INFO] Using {proxy_type.upper()} proxy {proxy_host}:{proxy_port}", flush=True)
    else:
        client_kwargs["connection"] = ConnectionTcpObfuscated
        print("[INFO] Direct connection mode (TcpObfuscated).", flush=True)

    session_raw = args.session if args.session else os.getenv("SESSION", "").strip()
    if not session_raw:
        # Auto-discover existing user .session in DATA_ROOT (e.g. LumiHost /data/*.session)
        candidates = [
            f for f in sorted(glob.glob(os.path.join(DATA_ROOT, "*.session")))
            if os.path.basename(f) != "bot_session.session"
        ]
        session_raw = candidates[0] if candidates else "nightmare_session"
        if candidates:
            print(f"[INFO] Auto-detected session file: {os.path.basename(session_raw)}", flush=True)
    session_obj = _resolve_session(session_raw, DATA_ROOT)
    bot_session_path = os.path.join(DATA_ROOT, "bot_session")

    app = TelegramClient(
        session_obj,
        api_id,
        api_hash,
        **client_kwargs,
    )
    bot = TelegramClient(
        bot_session_path,
        api_id,
        api_hash,
        **client_kwargs,
    )

    _harden_sqlite_session(app, "user_session")
    _harden_sqlite_session(bot, "bot_session")
    app.bot = None

    # Resolve web panel port (--port overrides SERVER_PORT / PORT; default 8080 inside LumiHost/Docker)
    if args.port is not None:
        web_port = args.port
    else:
        port_raw = os.getenv("SERVER_PORT") or os.getenv("PORT") or ("8080" if in_container else "0")
        web_port = int(port_raw) if str(port_raw).isdigit() else 0

    print("=" * 48, flush=True)
    print("  Nightmare Core (Cross Userbot) - Headless", flush=True)
    print("=" * 48, flush=True)

    app.loop.run_until_complete(_bootstrap_clients(cli_bot_token=args.bot_token))
    _load_modules()
    app.loop.run_until_complete(on_startup(web_port=web_port, no_web=args.no_web))
    app.loop.create_task(_connection_watchdog())

    print("[OK] Nightmare Core started. Type .help or .menu in any chat.", flush=True)
    exit_code = 0
    try:
        app.run_until_disconnected()
        print("[WARN] Userbot disconnected -> triggering supervisor restart.", flush=True)
        exit_code = 1
    except KeyboardInterrupt:
        print("[INFO] Shutdown requested via KeyboardInterrupt.", flush=True)
    except Exception as e:
        logging.exception(f"[FATAL] Userbot crashed: {e}")
        exit_code = 1
    finally:
        if web_runner is not None:
            try:
                app.loop.run_until_complete(web_runner.cleanup())
            except Exception as e:
                logging.exception(f"[ERR] Web-server cleanup failed: {e}")
    if exit_code:
        sys.exit(exit_code)


def main():
    run_from_cli()


if __name__ == "__main__":
    run_from_cli()
