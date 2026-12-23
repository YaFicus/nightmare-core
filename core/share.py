from telethon import events
import os
import html


def register(app):
    @app.on(events.NewMessage(pattern=r"^\.sm(?: |$)(.*)", outgoing=True))
    async def share_cmd(event):
        name = os.path.basename(event.pattern_match.group(1).strip())
        if not name:
            return await event.edit(
                "🩸 <i>Укажи название модуля для отправки (например, <code>.sm example</code>).</i>",
                parse_mode="html",
            )

        if not name.endswith(".py"):
            name += ".py"

        user_path = os.path.join("modules", name)
        core_path = os.path.join("core", name)
        safe_name = html.escape(name)

        file_to_send = None
        if os.path.exists(user_path):
            file_to_send = user_path
        elif os.path.exists(core_path):
            file_to_send = core_path

        if file_to_send:
            await event.edit(f"📦 <i>Подготавливаю модуль <code>{safe_name}</code>...</i>", parse_mode="html")
            await app.send_file(
                event.chat_id,
                file_to_send,
                caption=(
                    f"✝ <b>𝕮𝖗𝖔𝖘𝖘 𝖀𝖘𝖊𝖗𝖇𝖔𝖙</b> · <b>𝕸𝖔𝖉𝖚𝖑𝖊</b> ✝\n\n"
                    f"📦 <b>𝕹𝖆𝖒𝖊:</b> <code>{safe_name}</code>\n"
                    f"† <b>𝖀𝖘𝖙𝖆𝖓𝖔𝖛𝖐𝖆:</b> ответь на этот файл <code>.lm</code> 🩸"
                ),
                parse_mode="html",
            )
            await event.delete()
        else:
            await event.edit(
                f"❌ <i>Модуль <code>{safe_name}</code> не найден. Проверь в <code>.help</code>.</i>",
                parse_mode="html",
            )
