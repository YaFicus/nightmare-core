import os
import sys
import re
import asyncio
from telethon import events

# Авто-адаптер для совместимости с Hikka/FTG модулями
MAGIC_WRAPPER = """

# ==========================================
# 🩸 АВТО-АДАПТЕР NIGHTMARE CORE 🩸
# ==========================================
def register(app):
    import inspect
    from telethon import events

    mod_class = None
    for name, obj in globals().items():
        if isinstance(obj, type) and hasattr(obj, "__bases__"):
            for base in obj.__bases__:
                if base.__name__ == "Module":
                    mod_class = obj
                    break

    if not mod_class:
        return

    instance = mod_class()
    instance.client = app

    if hasattr(instance, "client_ready"):
        app.loop.create_task(instance.client_ready(app, None))

    for method_name, method in inspect.getmembers(instance, predicate=inspect.ismethod):
        if method_name.endswith("cmd"):
            cmd = method_name[:-3]

            async def wrapper(event, m=method):
                try:
                    await m(event)
                except Exception as e:
                    await event.edit(f"☠️ <b>Hikka Adapter Error:</b>\\n<code>{e}</code>", parse_mode="html")

            app.on(events.NewMessage(pattern=f"^\\\\.{cmd}(?: |$)", outgoing=True))(wrapper)
"""

HIKKA_LOADER_CODE = """
class Module:
    def __init__(self):
        self.config = None
        self.strings = {}
"""

HIKKA_UTILS_CODE = """
async def answer(message, text, **kwargs):
    return await message.edit(text)

def get_args_raw(message):
    return message.text.split(" ", 1)[1] if " " in message.text else ""

def get_args(message):
    return get_args_raw(message).split()

def escape_html(text):
    import html
    return html.escape(text)
"""


def create_hikka_emulators():
    os.makedirs("modules", exist_ok=True)
    if not os.path.exists("modules/hikka_loader.py"):
        with open("modules/hikka_loader.py", "w", encoding="utf-8") as f:
            f.write(HIKKA_LOADER_CODE)
    if not os.path.exists("modules/hikka_utils.py"):
        with open("modules/hikka_utils.py", "w", encoding="utf-8") as f:
            f.write(HIKKA_UTILS_CODE)


def register(app):
    @app.on(events.NewMessage(pattern=r"^\.install$", outgoing=True))
    async def install_cmd(event):
        if not event.is_reply:
            return await event.edit("🩸 **Ошибка:** Ответь командой `.install` на Python-файл (.py)")

        reply = await event.get_reply_message()
        if not reply or not reply.file or not getattr(reply.file, "name", None) or not reply.file.name.endswith(".py"):
            return await event.edit("☠️ **Это не модуль!** Мне нужен файл с расширением `.py`")

        os.makedirs("modules", exist_ok=True)
        filename = os.path.basename(reply.file.name)
        filepath = os.path.join("modules", filename)

        await event.edit(f"👁‍🗨 `Поглощаю код {filename}...`")
        await reply.download_media(file=filepath)

        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        is_hikka = False
        if "loader.Module" in content or "from .. import loader" in content or "from .. import utils" in content:
            is_hikka = True

        if is_hikka:
            await event.edit("👁‍🗨 `Обнаружен чужой код (Hikka/FTG)! Внедряю нейро-адаптер...`")
            create_hikka_emulators()

            content = re.sub(r"from \.\.\s*import\s*(.*?)loader(.*?)", r"import hikka_loader as loader", content)
            content = re.sub(r"from \.\.\s*import\s*(.*?)utils(.*?)", r"import hikka_utils as utils", content)
            content += MAGIC_WRAPPER

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)

        req_match = re.search(r"#\s*requires:\s*(.+)", content, re.IGNORECASE)
        installed_libs = []
        if req_match:
            libs = req_match.group(1).strip().split()
            invalid_libs = [lib for lib in libs if not re.fullmatch(r"[A-Za-z0-9._-]+", lib)]
            if invalid_libs:
                return await event.edit(
                    f"[ERR] <b>Недопустимые имена зависимостей:</b> <code>{', '.join(invalid_libs)}</code>",
                    parse_mode="html",
                )
            await event.edit(f"⚙️ `Устанавливаю зависимости: {', '.join(libs)}...`")
            try:
                proc = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-m",
                    "pip",
                    "install",
                    *libs,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await proc.communicate()
                if proc.returncode == 0:
                    installed_libs = libs
                else:
                    err_msg = stderr.decode("utf-8", errors="ignore")[:200]
                    return await event.edit(f"☠️ **Ошибка при установке библиотек:**\n`{err_msg}`")
            except Exception as e:
                return await event.edit(f"☠️ **Ошибка при установке библиотек:**\n`{e}`")

        msg = f"⸸ **Модуль `{filename}` успешно внедрен в Ядро!**\n\n"
        if is_hikka:
            msg += "🦇 `Hikka-адаптер: Успешно применен`\n\n"
        if installed_libs:
            msg += f"🩸 **Установлены библиотеки:** `{', '.join(installed_libs)}`\n\n"

        msg += "Напиши `.lm` (или `.restart`), чтобы код ожил."
        await event.edit(msg)
