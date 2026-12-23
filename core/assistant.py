import time
import glob
import os
import sys
import html
import asyncio
import json
from telethon import events, Button


def load_config():
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    with open("config.json", "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=4)


SPY_CONFIG_FILE = "spy_config.json"
SPY_DEFAULT_CONFIG = {
    "chat_id": "me",
    "spy_groups": False,
    "spy_pms": True,
}


def load_spy_config():
    if os.path.exists(SPY_CONFIG_FILE):
        try:
            with open(SPY_CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                return {**SPY_DEFAULT_CONFIG, **cfg}
        except Exception:
            pass
    return SPY_DEFAULT_CONFIG.copy()


def save_spy_config(cfg):
    with open(SPY_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def get_visuals():
    cfg = load_config()
    return {
        "custom_text": cfg.get("custom_text", ""),
        "author": "@yaficus",
        "banner_url": cfg.get("banner_url", "https://files.catbox.moe/nafz69.png"),
        "emo_heart": cfg.get("emo_heart", 5442673881380840836),
        "emo_blood": cfg.get("emo_blood", 5445205163306410132),
        "emo_cross": cfg.get("emo_cross", 5442888273263354681),
        "emo_skull": cfg.get("emo_skull", 5442699732788996245),
    }


def pe(doc_id: int, fallback: str) -> str:
    return f'<tg-emoji emoji-id="{doc_id}">{fallback}</tg-emoji>'


def register(app):
    if not hasattr(app, "bot") or app.bot is None:
        return

    if not hasattr(app, "start_time"):
        app.start_time = time.time()

    def get_home_text(premium=True):
        core_files = [os.path.basename(f) for f in glob.glob("core/*.py") if not f.endswith("__init__.py")]
        user_files = [
            os.path.basename(f)
            for f in glob.glob("modules/*.py")
            if not f.endswith("__init__.py") and not f.endswith("assistant.py")
        ]
        total_modules = len(core_files) + len(user_files)

        uptime_sec = int(time.time() - app.start_time)
        hours, remainder = divmod(uptime_sec, 3600)
        minutes, seconds = divmod(remainder, 60)
        uptime = f"{hours}ч {minutes}м {seconds}с" if hours > 0 else f"{minutes}м {seconds}с"

        owner_name = html.escape(str(getattr(app, "owner_name", "Неизвестно")))
        vis = get_visuals()

        cross = pe(vis["emo_cross"], "✝") if premium else "✝"
        blood = pe(vis["emo_blood"], "🩸") if premium else "🩸"
        skull = pe(vis["emo_skull"], "☠️") if premium else "☠️"
        heart = pe(vis["emo_heart"], "🖤") if premium else "🖤"

        custom_text_escaped = html.escape(str(vis["custom_text"])) if vis.get("custom_text") else ""
        banner_url_escaped = html.escape(str(vis.get("banner_url") or ""), quote=True)
        custom_block = f"<i>«{custom_text_escaped}»</i>\n\n" if custom_text_escaped else ""

        return (
            f"<a href='{banner_url_escaped}'>&#8203;</a>"
            f"{cross} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕮𝖔𝖗𝖊</b> · <code>2.0.0 🦇</code> {cross}\n\n"
            f"{custom_block}"
            f"† <b>𝖀𝖘𝖊𝖗:</b> <code>{owner_name}</code> {skull}\n"
            f"† <b>𝖀𝖕𝖙𝖎𝖒𝖊:</b> <code>{uptime}</code> {heart}\n"
            f"† <b>𝕸𝖔𝖉𝖚𝖑𝖊𝖘:</b> <code>{total_modules}</code> {blood}\n"
            f"† <b>𝕾𝖞𝖘𝖙𝖊𝖒:</b> <code>𝕬𝖈𝖙𝖎𝖛𝖊</code> {cross}"
        )

    def get_home_buttons():
        return [
            [Button.inline("† 𝕸𝖔𝖉𝖚𝖑𝖊𝖘 †", data="menu_modules"), Button.inline("† 𝕾𝖊𝖙𝖙𝖎𝖓𝖌𝖘 †", data="menu_settings")],
            [Button.inline("🎨 𝕮𝖚𝖘𝖙𝖔𝖒𝖎𝖟𝖆𝖙𝖎𝖔𝖓", data="menu_custom"), Button.inline("📜 𝕮𝖔𝖒𝖒𝖆𝖓𝖉𝖘", data="menu_commands")],
            [Button.inline("🩸 𝕴𝖓𝖋𝖔", data="menu_about"), Button.inline("✕ 𝕮𝖑𝖔𝖘𝖊", data="menu_close")],
        ]

    def get_settings_list_buttons():
        buttons = []
        if os.path.exists("modules/spy.py"):
            buttons.append([Button.inline("👁🗨 Настройки Spy", data="settings_mod_spy")])
        buttons.append([Button.inline("↜ 𝕭𝖆𝖈𝖐", data="menu_home")])
        return buttons

    def get_spy_settings_buttons():
        cfg = load_spy_config()
        p_state = "𝕺𝕹" if cfg.get("spy_pms", True) else "𝕺𝕱𝕱"
        return [
            [Button.inline(f"👁🗨 𝕾𝖕𝖞 (𝕻𝕸): {p_state}", data="toggle_pms")],
            [Button.inline("↜ 𝕭𝖆𝖈𝖐", data="menu_settings")],
        ]

    def get_modules_buttons():
        buttons = []
        user_files = [os.path.basename(f) for f in glob.glob("modules/*.py") if not f.endswith("__init__.py")]

        row = []
        for f in user_files:
            row.append(Button.inline(f"🗑 {f}", data=f"delmod_{f}"))
            if len(row) == 2:
                buttons.append(row)
                row = []
        if row:
            buttons.append(row)

        buttons.append([Button.inline("↜ 𝕭𝖆𝖈𝖐", data="menu_home")])
        return buttons

    @app.bot.on(events.NewMessage(pattern=r"^/(start|menu)$", incoming=True))
    async def bot_start(event):
        if not hasattr(app, "owner_name"):
            me = await app.get_me()
            app.owner_id = me.id
            app.owner_name = f"@{me.username}" if me.username else me.first_name

        if event.sender_id != app.owner_id:
            return await event.reply(
                "⛔️ <b>Отказано в доступе.</b>\nЯ приватный ассистент ядра 𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕮𝖔𝖗𝖊 и подчиняюсь только своему Создателю.",
                parse_mode="html",
            )

        await event.reply(get_home_text(), buttons=get_home_buttons(), parse_mode="html", link_preview=True)

    @app.on(events.NewMessage(pattern=r"^\.menu$", outgoing=True))
    async def menu_cmd(event):
        try:
            bot_me = await app.bot.get_me()
            results = await app.inline_query(bot_me.username, f"menu_{int(time.time())}")
            sent_msg = await results[0].click(await event.get_input_chat(), reply_to=event.reply_to_msg_id)
            app._pending_menu_msg = (sent_msg.chat_id, sent_msg.id)
            for _ in range(5):
                await asyncio.sleep(0.15)
                try:
                    await sent_msg.click(0, 0)
                    break
                except Exception:
                    pass
            await event.delete()
        except Exception as e:
            await event.edit(f"❌ <b>Ошибка вызова меню:</b>\n<code>{e}</code>", parse_mode="html")

    @app.bot.on(events.CallbackQuery())
    async def inline_handler(event):
        try:
            if not hasattr(app, "owner_name"):
                me = await app.get_me()
                app.owner_id = me.id
                app.owner_name = f"@{me.username}" if me.username else me.first_name

            if event.sender_id != app.owner_id:
                return await event.answer("❌ Куда лезешь? Это панель управления 𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕮𝖔𝖗𝖊!", alert=True)

            data = event.data.decode("utf-8")

            if data in ("menu_home", "menu_init"):
                if data == "menu_init":
                    pending = getattr(app, "_pending_menu_msg", None)
                    q_msg_id = getattr(event.query, "msg_id", None)
                    if pending and q_msg_id is not None:
                        inline_map = getattr(app, "_inline_msg_map", {})
                        inline_map[repr(q_msg_id)] = pending
                        while len(inline_map) > 20:
                            inline_map.pop(next(iter(inline_map)))
                        app._inline_msg_map = inline_map
                        app._pending_menu_msg = None
                await event.edit(get_home_text(premium=True), buttons=get_home_buttons(), parse_mode="html", link_preview=True)

            elif data == "menu_settings":
                if os.path.exists("modules/spy.py"):
                    text = "⚙️ <b>Выберите модуль для настройки:</b>"
                else:
                    text = "⚙️ <b>Настройки модулей</b>\n\n<i>Установленных модулей с доп. настройками пока нет.</i>"
                await event.edit(text, buttons=get_settings_list_buttons(), parse_mode="html")

            elif data == "settings_mod_spy":
                await event.edit(
                    "👁🗨 <b>Настройки модуля Spy:</b>\nВыберите, где перехватывать удаленные сообщения.",
                    buttons=get_spy_settings_buttons(),
                    parse_mode="html",
                )

            elif data == "menu_custom":
                text = (
                    "🎨 <b>Панель Кастомизации Ядра</b>\n"
                    "──────────────────\n"
                    "Здесь ты можешь адаптировать внешний вид юзербота под себя (заголовок Nightmare Core останется неизменным).\n\n"
                    "🖼 <code>.setpic [ссылка]</code> — Изменить картинку меню\n"
                    "🏷 <code>.settext [статус]</code> — Написать свой статус под заголовком\n"
                    "🦇 <code>.setemo [ID]</code> — Настроить эмодзи (через пробел 4 шт)\n"
                    "──────────────────\n"
                    "💡 <i>Изменения вступают в силу мгновенно.</i>"
                )
                buttons = [
                    [Button.inline("🔄 Сбросить к заводским", data="reset_custom")],
                    [Button.inline("↜ 𝕭𝖆𝖈𝖐", data="menu_home")],
                ]
                await event.edit(text, buttons=buttons, parse_mode="html")

            elif data == "reset_custom":
                cfg = load_config()
                keys_to_remove = ["custom_text", "banner_url", "emo_heart", "emo_blood", "emo_cross", "emo_skull"]
                for key in keys_to_remove:
                    if key in cfg:
                        del cfg[key]
                save_config(cfg)
                await event.answer("✅ Визуал сброшен к заводским готическим настройкам!", alert=True)
                await event.edit(get_home_text(premium=True), buttons=get_home_buttons(), parse_mode="html", link_preview=True)

            elif data == "menu_modules":
                core_files = [os.path.basename(f) for f in glob.glob("core/*.py") if not f.endswith("__init__.py")]
                user_files = [os.path.basename(f) for f in glob.glob("modules/*.py") if not f.endswith("__init__.py")]

                core_list = "\n".join([f"⚙️ <code>{f}</code>" for f in core_files])
                user_list = "\n".join([f"📂 <code>{f}</code>" for f in user_files]) if user_files else "<i>Пусто</i>"

                text = (
                    "📦 <b>Управление модулями</b>\n"
                    "──────────────────\n"
                    f"<b>Системные модули:</b>\n{core_list}\n\n"
                    f"<b>Пользовательские модули:</b>\n{user_list}\n"
                    "──────────────────\n"
                    "💡 <i>Нажми на кнопку ниже, чтобы удалить пользовательский модуль.</i>"
                )
                await event.edit(text, buttons=get_modules_buttons(), parse_mode="html")

            elif data == "menu_commands":
                text = (
                    "📜 <b>Гримуар Команд (Nightmare Core):</b>\n"
                    "──────────────────\n"
                    "<b>⚙️ СИСТЕМА И ЯДРО</b>\n"
                    "<code>.menu</code> — Инлайн-панель управления\n"
                    "<code>.help</code> — Список команд и модулей\n"
                    "<code>.ping</code> / <code>.serverinfo</code> — Статус Ядра\n"
                    "<code>.restart</code> — Перезагрузка Ядра\n"
                    "<code>.e [код]</code> — Живой запуск Python\n"
                    "<code>.sh [команда]</code> — Терминал Shell\n\n"
                    "<b>📦 МОДУЛИ</b>\n"
                    "<code>.install</code> — Установить модуль (поддержка Hikka/FTG)\n"
                    "<code>.lm</code> — Горячая установка модуля (ответ на .py)\n"
                    "<code>.dlm [url]</code> — Скачать и загрузить модуль по ссылке\n"
                    "<code>.ulm [имя]</code> — Выгрузить и удалить модуль\n"
                    "<code>.sm [имя]</code> — Отправить файл модуля в чат\n\n"
                    "<b>🦇 КАСТОМИЗАЦИЯ</b>\n"
                    "<code>.setpic [url]</code> — Картинка меню\n"
                    "<code>.settext [текст]</code> — Статус под заголовком\n"
                    "<code>.setemo [4 ID]</code> — Премиум-эмодзи\n"
                    "──────────────────\n"
                    "💡 <i>Введи команду в чате, чтобы применить магию.</i>"
                )
                await event.edit(text, buttons=[[Button.inline("↜ 𝕭𝖆𝖈𝖐", data="menu_home")]], parse_mode="html")

            elif data.startswith("delmod_"):
                mod_name = data.replace("delmod_", "")
                text = (
                    f"⚠️ <b>Подтверждение удаления</b>\n\n"
                    f"Вы действительно хотите навсегда удалить пользовательский модуль <code>{html.escape(mod_name)}</code>?"
                )
                buttons = [
                    [Button.inline("🗑 Да, удалить", data=f"confirmdel_{mod_name}")],
                    [Button.inline("❌ Отмена", data="menu_modules")],
                ]
                await event.edit(text, buttons=buttons, parse_mode="html")

            elif data.startswith("confirmdel_"):
                mod_name = os.path.basename(data.replace("confirmdel_", ""))
                path = os.path.join("modules", mod_name)
                if os.path.exists(path):
                    removed = 0
                    pure_name = mod_name[:-3]
                    for callback, ev in app.list_event_handlers():
                        cb_mod = getattr(callback, "__module__", "")
                        if cb_mod == f"modules.{pure_name}" or cb_mod == pure_name:
                            app.remove_event_handler(callback, ev)
                            removed += 1

                    if f"modules.{pure_name}" in sys.modules:
                        del sys.modules[f"modules.{pure_name}"]
                    if pure_name in sys.modules:
                        del sys.modules[pure_name]

                    os.remove(path)
                    await event.edit(
                        f"🗑 <b>Модуль удален!</b>\n\nМодуль <code>{html.escape(mod_name)}</code> стерт и выгружен из памяти.\n"
                        f"Снято хуков: {removed}\n⚡ Перезагрузка НЕ требуется.",
                        buttons=[[Button.inline("↜ 𝕭𝖆𝖈𝖐", data="menu_modules")]],
                        parse_mode="html",
                    )
                else:
                    await event.answer("Файл не найден!", alert=True)

            elif data == "menu_about":
                vis = get_visuals()
                text = (
                    "⸸ <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕮𝖔𝖗𝖊 𝖛2.0.0 🦇</b> ⸸\n\n"
                    "<b>𝖀𝖘𝖊𝖗𝖇𝖔𝖙</b> — это твой личный теневой ассистент, который работает прямо с твоего аккаунта. "
                    "Он автоматизирует рутину, поддерживает горячую загрузку модулей и Hikka-адаптер, "
                    "а также управляется через интерактивную инлайн-панель.\n\n"
                    f"🩸 <i>Разработано: {vis['author']}</i> 🌑"
                )
                await event.edit(text, buttons=[[Button.inline("↜ 𝕭𝖆𝖈𝖐", data="menu_home")]], parse_mode="html")

            elif data == "menu_close":
                is_inline = bool(
                    getattr(event, "via_inline", False)
                    or getattr(event, "inline_message_id", None)
                    or event.chat_id is None
                )
                if is_inline:
                    inline_key = repr(getattr(event.query, "msg_id", None))
                    inline_map = getattr(app, "_inline_msg_map", {})
                    target = inline_map.pop(inline_key, None)
                    deleted = False
                    if target:
                        try:
                            await app.delete_messages(target[0], [target[1]])
                            await event.answer()
                            deleted = True
                        except Exception:
                            pass
                    if not deleted:
                        await event.edit("✕ <i>Удаление...</i>", buttons=None, parse_mode="html")
                        try:
                            bot_me = await app.bot.get_me()
                            async for dialog in app.iter_dialogs(limit=12):
                                found = False
                                async for m in app.iter_messages(dialog.id, limit=5):
                                    if getattr(m, "via_bot_id", None) == bot_me.id and m.raw_text and "Удаление..." in m.raw_text:
                                        await app.delete_messages(dialog.id, [m.id])
                                        found = True
                                        break
                                if found:
                                    break
                        except Exception:
                            pass
                else:
                    try:
                        await event.delete()
                    except Exception:
                        await event.edit("✕ <i>Панель закрыта.</i>", buttons=None, parse_mode="html")

            elif data == "toggle_pms":
                cfg = load_spy_config()
                cfg["spy_pms"] = not cfg.get("spy_pms", True)
                save_spy_config(cfg)
                await event.edit(
                    "👁🗨 <b>Настройки модуля Spy:</b>\nВыберите, где перехватывать удаленные сообщения.",
                    buttons=get_spy_settings_buttons(),
                    parse_mode="html",
                )

        except Exception as e:
            await event.answer(f"⚠️ Ошибка: {str(e)}", alert=True)

    @app.bot.on(events.InlineQuery)
    async def inline_query_handler(event):
        if not hasattr(app, "owner_name"):
            me = await app.get_me()
            app.owner_id = me.id
            app.owner_name = f"@{me.username}" if me.username else me.first_name

        if event.sender_id != app.owner_id:
            return

        builder = event.builder
        query = event.text.strip().lower()

        if not query or query.startswith("menu"):
            result = builder.article(
                title="⚙️ Панель управления 𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕮𝖔𝖗𝖊",
                description="Нажми, чтобы развернуть пульт",
                text=get_home_text(premium=False),
                buttons=[[Button.inline("⚡ 𝕬𝖈𝖙𝖎𝖛𝖆𝖙𝖊 𝕻𝖗𝖊𝖒𝖎𝖚𝖒 ⚡", data="menu_init")]],
                parse_mode="html",
                link_preview=True,
            )
            await event.answer([result], cache_time=0, private=True)
