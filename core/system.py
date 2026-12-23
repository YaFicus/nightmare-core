# ©️ Cross Userbot - Core System Module (Gothic / Dark Edition)
import os
import sys
import re
import glob
import time
import json
import html
import shutil
import asyncio
import platform
import urllib.parse
import importlib.util
import aiohttp
from telethon import events
from telethon.errors import FloodWaitError

try:
    import psutil
    HAS_PSUTIL = True
except Exception:
    HAS_PSUTIL = False

START_TIME = time.time()


async def safe_edit(event, text, **kwargs):
    try:
        return await event.edit(text, **kwargs)
    except FloodWaitError as e:
        await asyncio.sleep(e.seconds + 1)
        return await event.edit(text, **kwargs)


def load_config():
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def pe(doc_id: int, fallback: str) -> str:
    return f'<tg-emoji emoji-id="{doc_id}">{fallback}</tg-emoji>'


def get_visual_emojis():
    cfg = load_config()
    return {
        "cross": pe(cfg.get("emo_cross", 5442888273263354681), "✝"),
        "blood": pe(cfg.get("emo_blood", 5445205163306410132), "🩸"),
        "skull": pe(cfg.get("emo_skull", 5442699732788996245), "☠️"),
        "heart": pe(cfg.get("emo_heart", 5442673881380840836), "🖤"),
        "star": pe(cfg.get("emo_star", 5443063933130793745), "🌟"),
    }


def get_system_stats():
    """Сбор информации о сервере и железе (чистый Python + Linux /proc для контейнеров)."""
    stats = {}

    system_name = platform.system()
    release = platform.release()
    stats["os"] = f"{system_name} {release}"
    stats["python"] = platform.python_version()

    try:
        tot_d, used_d, _ = shutil.disk_usage(".")
        stats["disk_used_gb"] = round(used_d / (1024**3), 2)
        stats["disk_total_gb"] = round(tot_d / (1024**3), 2)
        stats["disk_pct"] = round((used_d / tot_d) * 100, 1) if tot_d else 0
    except Exception:
        pass

    cores = os.cpu_count() or 1
    stats["cpu_cores"] = cores
    cpu_model = ""

    if HAS_PSUTIL:
        try:
            stats["cpu_pct"] = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            stats["ram_used_mb"] = round(mem.used / (1024 * 1024), 1)
            stats["ram_total_mb"] = round(mem.total / (1024 * 1024), 1)
            stats["ram_pct"] = mem.percent
        except Exception:
            pass

    if "ram_total_mb" not in stats and os.path.exists("/proc/meminfo"):
        try:
            meminfo = {}
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.split(":")
                    if len(parts) == 2:
                        k = parts[0].strip()
                        v = parts[1].strip().split()[0]
                        if v.isdigit():
                            meminfo[k] = int(v) * 1024

            total_ram = meminfo.get("MemTotal", 0)
            avail_ram = meminfo.get("MemAvailable", meminfo.get("MemFree", 0))
            used_ram = total_ram - avail_ram

            for lim_f in ["/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"]:
                if os.path.exists(lim_f):
                    try:
                        with open(lim_f, "r", encoding="utf-8") as cf:
                            c_lim = cf.read().strip()
                            if c_lim.isdigit() and 0 < int(c_lim) < total_ram:
                                total_ram = int(c_lim)
                    except Exception:
                        pass

            for use_f in ["/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory/memory.usage_in_bytes"]:
                if os.path.exists(use_f):
                    try:
                        with open(use_f, "r", encoding="utf-8") as cf:
                            c_use = cf.read().strip()
                            if c_use.isdigit() and int(c_use) > 0:
                                used_ram = int(c_use)
                    except Exception:
                        pass

            if total_ram > 0:
                stats["ram_used_mb"] = round(used_ram / (1024 * 1024), 1)
                stats["ram_total_mb"] = round(total_ram / (1024 * 1024), 1)
                stats["ram_pct"] = round((used_ram / total_ram) * 100, 1)
        except Exception:
            pass

    if os.path.exists("/proc/cpuinfo"):
        try:
            with open("/proc/cpuinfo", "r", encoding="utf-8") as f:
                for line in f:
                    if "model name" in line:
                        cpu_model = line.split(":", 1)[1].strip()
                        break
        except Exception:
            pass

    if hasattr(os, "getloadavg"):
        try:
            load1, _, _ = os.getloadavg()
            stats["load_avg"] = round(load1, 2)
        except Exception:
            pass

    if cpu_model:
        stats["cpu_model"] = cpu_model

    return stats


def register(app):
    @app.on(events.NewMessage(pattern=r"^\.help$", outgoing=True))
    async def help_cmd(event):
        def parse_commands(filepath):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()
                return list(set(re.findall(r"pattern\s*=\s*r['\"].*?\.([a-zA-Z0-9_]+)", content)))
            except Exception:
                return []

        core_files = [
            f.replace("\\", "/").split("/")[-1][:-3]
            for f in glob.glob("core/*.py")
            if not f.endswith("__init__.py") and not f.endswith("system.py")
        ]
        user_files = [f for f in glob.glob("modules/*.py") if not f.endswith("__init__.py")]

        total = len(core_files) + len(user_files) + 1
        emos = get_visual_emojis()
        text = (
            f"{emos['cross']} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕮𝖔𝖗𝖊</b> · <code>2.0.0</code> {emos['cross']}\n\n"
            f"† <b>𝕸𝖔𝖉𝖚𝖑𝖊𝖘:</b> <code>{total}</code> {emos['blood']}\n"
            f"† <b>𝕾𝖞𝖘𝖙𝖊𝖒:</b> <code>𝕬𝖈𝖙𝖎𝖛𝖊</code> {emos['cross']}\n\n"
            "📜 <b>𝕮𝖔𝖒𝖒𝖆𝖓𝖉𝖘:</b>\n"
            "† <code>.menu</code> — Инлайн-панель управления\n"
            "† <code>.help</code> — Меню помощи 📜\n"
            "† <code>.ping</code> — Отклик ядра ⚡️\n"
            "† <code>.serverinfo</code> — Состояние сервера 🖥\n"
            "† <code>.restart</code> — Воскресить Cross 🌑\n"
            "† <code>.e</code> / <code>.sh</code> — Python Eval / Shell\n"
            "† <code>.install</code> — Установка модуля (Hikka/FTG)\n"
            "† <code>.sm [имя]</code> — Поделиться модулем 📤\n"
            "† <code>.dlm [url]</code> — Скачать модуль 📥\n"
            "† <code>.lm</code> — Установить модуль (ответ на файл) 📦\n"
            "† <code>.ulm [имя]</code> — Удалить модуль 🗑\n\n"
        )

        if user_files:
            text += "📁 <b>𝖀𝖘𝖊𝖗 𝕸𝖔𝖉𝖚𝖑𝖊𝖘:</b>\n"
            for file in user_files:
                name = file.replace("\\", "/").split("/")[-1][:-3]
                cmds = parse_commands(file)
                if cmds:
                    cmds_str = ", ".join([f"<code>.{c}</code>" for c in cmds])
                    text += f"† <code>{html.escape(name)}</code>: {cmds_str}\n"
                else:
                    text += f"† <code>{html.escape(name)}</code>\n"
        else:
            text += "📁 <b>𝖀𝖘𝖊𝖗 𝕸𝖔𝖉𝖚𝖑𝖊𝖘:</b> <i>Пусто</i> 🌑"

        await safe_edit(event, text, parse_mode="html")

    @app.on(events.NewMessage(pattern=r"^\.ping$", outgoing=True))
    async def ping_cmd(event):
        start = time.time()
        try:
            await safe_edit(event, "🩸 <i>𝕮𝖍𝖊𝖈𝖐𝖎𝖓𝖌...</i>", parse_mode="html")
        except Exception:
            pass

        end = time.time()
        ping_ms = round((end - start) * 1000, 2)

        uptime_seconds = int(time.time() - START_TIME)
        hours, remainder = divmod(uptime_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        days, hours = divmod(hours, 24)
        uptime_str = f"{days}д {hours}ч {minutes}м {seconds}с" if days > 0 else f"{hours}ч {minutes}м {seconds}с"

        emos = get_visual_emojis()
        text = (
            f"{emos['cross']} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕮𝖔𝖗𝖊</b> · <b>𝕻𝖔𝖓𝖌!</b> {emos['cross']}\n\n"
            f"† <b>𝕻𝖎𝖓𝖌:</b> <code>{ping_ms} ms</code> ⚡️\n"
            f"† <b>𝖀𝖕𝖙𝖎𝖒𝖊:</b> <code>{uptime_str}</code> {emos['heart']}\n"
            f"† <b>𝕾𝖙𝖆𝖙𝖚𝖘:</b> <code>𝕬𝖈𝖙𝖎𝖛𝖊</code> {emos['blood']}"
        )
        try:
            await safe_edit(event, text, parse_mode="html")
        except Exception:
            pass

    @app.on(events.NewMessage(pattern=r"^\.(serverinfo|server|си|stats)$", outgoing=True))
    async def serverinfo_cmd(event):
        start = time.time()
        try:
            await safe_edit(event, "🩸 <i>𝕷𝖔𝖆𝖉𝖎𝖓𝖌 𝖒𝖊𝖙𝖗𝖎𝖈𝖘...</i>", parse_mode="html")
        except Exception:
            pass

        end = time.time()
        ping_ms = round((end - start) * 1000, 1)

        uptime_seconds = int(time.time() - START_TIME)
        hours, remainder = divmod(uptime_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        days, hours = divmod(hours, 24)
        uptime_str = f"{days}д {hours}ч {minutes}м {seconds}с" if days > 0 else f"{hours}ч {minutes}м {seconds}с"

        stats = get_system_stats()

        cores = stats.get("cpu_cores", 1)
        if "cpu_pct" in stats:
            cpu_str = f"<code>{stats['cpu_pct']}%</code> ({cores} ядер)"
        elif "load_avg" in stats:
            cpu_str = f"Load: <code>{stats['load_avg']}</code> ({cores} ядер)"
        else:
            cpu_str = f"<code>{cores} ядер</code>"

        if "cpu_model" in stats:
            cpu_str += f"\n   └ <i>{html.escape(stats['cpu_model'][:25])}</i>"

        if "ram_used_mb" in stats:
            ram_str = f"<code>{stats['ram_used_mb']} / {stats['ram_total_mb']} MB</code> (<b>{stats['ram_pct']}%</b>)"
        else:
            ram_str = "<code>Доступно</code>"

        if "disk_used_gb" in stats:
            disk_str = f"<code>{stats['disk_used_gb']} / {stats['disk_total_gb']} GB</code> (<b>{stats['disk_pct']}%</b>)"
        else:
            disk_str = "<code>Доступно</code>"

        os_str = html.escape(stats.get("os", "Linux"))
        py_str = html.escape(stats.get("python", sys.version.split()[0]))

        emos = get_visual_emojis()
        text = (
            f"{emos['cross']} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕮𝖔𝖗𝖊</b> · <b>𝕾𝖊𝖗𝖛𝖊𝖗 𝕾𝖙𝖆𝖙𝖚𝖘</b> {emos['cross']}\n\n"
            f"† <b>𝕻𝖎𝖓𝖌:</b> <code>{ping_ms} ms</code> ⚡️\n"
            f"† <b>𝖀𝖕𝖙𝖎𝖒𝖊:</b> <code>{uptime_str}</code> {emos['heart']}\n"
            f"† <b>𝕺𝕾:</b> <code>{os_str}</code> 🦇\n"
            f"† <b>𝕻𝖞𝖙𝖍𝖔𝖓:</b> <code>{py_str}</code> 🐍\n\n"
            f"† <b>𝕮𝕻𝖀:</b> {cpu_str} 🧠\n"
            f"† <b>𝕽𝕬𝕸:</b> {ram_str} {emos['blood']}\n"
            f"† <b>𝕯𝖎𝖘𝖐:</b> {disk_str} 💾"
        )
        try:
            await safe_edit(event, text, parse_mode="html")
        except Exception:
            pass

    @app.on(events.NewMessage(pattern=r"^\.restart$", outgoing=True))
    async def restart_cmd(event):
        await safe_edit(event, "🌑 <b>𝕻𝖔𝖌𝖗𝖚𝖟𝖍𝖆𝖞𝖚𝖘' 𝖛𝖔 𝖙'𝖒𝖚... 𝕽𝖊𝖘𝖙𝖆𝖗𝖙𝖎𝖓𝖌...</b>", parse_mode="html")
        try:
            with open(".restart_msg", "w", encoding="utf-8") as f:
                json.dump({"chat_id": event.chat_id, "msg_id": event.id}, f)
        except Exception:
            pass

        try:
            await app.disconnect()
            if getattr(app, "bot", None):
                await app.bot.disconnect()
        except Exception:
            pass

        main_script = "main.py" if os.path.exists("main.py") else sys.argv[0]
        os.execl(sys.executable, sys.executable, main_script)

    def load_module_dynamically(client, filename):
        mod_name = filename[:-3]
        filepath = os.path.join("modules", filename)

        for callback, ev in client.list_event_handlers():
            cb_mod = getattr(callback, "__module__", "")
            if cb_mod == f"modules.{mod_name}" or cb_mod == mod_name:
                client.remove_event_handler(callback, ev)

        if f"modules.{mod_name}" in sys.modules:
            del sys.modules[f"modules.{mod_name}"]
        if mod_name in sys.modules:
            del sys.modules[mod_name]

        spec = importlib.util.spec_from_file_location(f"modules.{mod_name}", filepath)
        module = importlib.util.module_from_spec(spec)
        sys.modules[f"modules.{mod_name}"] = module
        spec.loader.exec_module(module)
        if hasattr(module, "register"):
            module.register(client)

    @app.on(events.NewMessage(pattern=r"^\.dlm(?: |$)(.*)", outgoing=True))
    async def dlm_cmd(event):
        url = event.pattern_match.group(1).strip()
        if not url:
            return await safe_edit(event, "🩸 <i>Укажи ссылку на <code>.py</code> файл.</i>", parse_mode="html")
        if not url.startswith(("http://", "https://")):
            return await safe_edit(event, "[ERR] <i>Некорректная ссылка: требуется http:// или https://</i>", parse_mode="html")

        parsed_url = urllib.parse.urlparse(url)
        raw_name = os.path.basename(parsed_url.path) or "downloaded_mod.py"
        filename = re.sub(r"[^a-zA-Z0-9_\.]", "", raw_name)
        if not filename.endswith(".py"):
            filename += ".py"

        os.makedirs("modules", exist_ok=True)
        await safe_edit(event, f"📥 <i>Скачиваю <code>{html.escape(filename)}</code>...</i>", parse_mode="html")
        try:
            timeout = aiohttp.ClientTimeout(total=15)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        code = await resp.text()
                        with open(os.path.join("modules", filename), "w", encoding="utf-8") as f:
                            f.write(code)
                        load_module_dynamically(app, filename)
                        await safe_edit(
                            event,
                            f"✅ <b>𝕸𝖔𝖉𝖚𝖑𝖊 <code>{html.escape(filename)}</code> 𝖎𝖓𝖘𝖙𝖆𝖑𝖑𝖊𝖉!</b>\n⚡️ Перезагрузка НЕ требуется.",
                            parse_mode="html",
                        )
                    else:
                        await safe_edit(event, f"❌ <b>Ошибка скачивания:</b> <code>{resp.status}</code>", parse_mode="html")
        except Exception as e:
            await safe_edit(event, f"❌ <b>Ошибка:</b> <code>{html.escape(str(e))}</code>", parse_mode="html")

    @app.on(events.NewMessage(pattern=r"^\.lm$", outgoing=True))
    async def lm_cmd(event):
        reply = await event.get_reply_message()
        if not reply or not reply.file:
            return await safe_edit(event, "🩸 <i>Ответь на файл <code>.py</code> командой <code>.lm</code></i>", parse_mode="html")

        if not reply.file.name or not reply.file.name.endswith(".py"):
            return await safe_edit(event, "❌ <i>Это не Python файл (не <code>.py</code>)!</i>", parse_mode="html")

        os.makedirs("modules", exist_ok=True)
        safe_name = os.path.basename(reply.file.name)
        await safe_edit(event, f"📥 <i>Устанавливаю <code>{html.escape(safe_name)}</code>...</i>", parse_mode="html")
        await reply.download_media(file=os.path.join("modules", safe_name))

        try:
            load_module_dynamically(app, safe_name)
            await safe_edit(
                event,
                f"✅ <b>𝕸𝖔𝖉𝖚𝖑𝖊 <code>{html.escape(safe_name)}</code> 𝖎𝖓𝖘𝖙𝖆𝖑𝖑𝖊𝖉!</b>\n⚡️ Перезагрузка НЕ требуется.",
                parse_mode="html",
            )
        except Exception as e:
            await safe_edit(event, f"❌ <b>Ошибка при загрузке:</b>\n<code>{html.escape(str(e))}</code>", parse_mode="html")

    @app.on(events.NewMessage(pattern=r"^\.ulm(?: |$)(.*)", outgoing=True))
    async def ulm_cmd(event):
        name = os.path.basename(event.pattern_match.group(1).strip())
        if not name or name == "__init__.py":
            return await safe_edit(event, "🩸 <i>Укажи имя модуля для удаления.</i>", parse_mode="html")

        if not name.endswith(".py"):
            name += ".py"

        if name == "__init__.py":
            return await safe_edit(event, "❌ <b>Ошибка:</b> системный файл нельзя удалять!", parse_mode="html")

        filepath = os.path.join("modules", name)
        corepath = os.path.join("core", name)
        safe_name_html = html.escape(name)

        if os.path.exists(corepath):
            return await safe_edit(
                event,
                f"❌ <b>Ошибка:</b> <code>{safe_name_html}</code> — системный модуль ядра, его нельзя удалять!",
                parse_mode="html",
            )

        if os.path.exists(filepath):
            mod_name = name[:-3]

            removed = 0
            for callback, ev in app.list_event_handlers():
                cb_mod = getattr(callback, "__module__", "")
                if cb_mod == f"modules.{mod_name}" or cb_mod == mod_name:
                    app.remove_event_handler(callback, ev)
                    removed += 1
            if getattr(app, "bot", None):
                for callback, ev in app.bot.list_event_handlers():
                    cb_mod = getattr(callback, "__module__", "")
                    if cb_mod == f"modules.{mod_name}" or cb_mod == mod_name:
                        app.bot.remove_event_handler(callback, ev)
                        removed += 1

            if f"modules.{mod_name}" in sys.modules:
                del sys.modules[f"modules.{mod_name}"]
            if mod_name in sys.modules:
                del sys.modules[mod_name]

            os.remove(filepath)
            await safe_edit(
                event,
                f"🗑 <b>𝕸𝖔𝖉𝖚𝖑𝖊 <code>{safe_name_html}</code> 𝖉𝖊𝖑𝖊𝖙𝖊𝖉!</b>\n"
                f"⚡️ Снято хуков: <code>{removed}</code>. Перезагрузка НЕ требуется.",
                parse_mode="html",
            )
        else:
            await safe_edit(
                event,
                f"❌ <i>Модуль <code>{safe_name_html}</code> не найден в папке modules.</i>",
                parse_mode="html",
            )
