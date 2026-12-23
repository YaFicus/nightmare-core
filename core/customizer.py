from telethon import events
import json


def load_config():
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    with open("config.json", "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=4)


def register(app):
    @app.on(events.NewMessage(pattern=r"^\.setpic(?: |$)(.*)", outgoing=True))
    async def cmd_setpic(event):
        url = event.pattern_match.group(1).strip()
        if not url:
            return await event.edit(
                "🩸 **Ошибка:** Укажи прямую ссылку на картинку или гифку.\n"
                "Пример: `.setpic https://files.catbox.moe/nafz69.png`"
            )

        cfg = load_config()
        cfg["banner_url"] = url
        save_config(cfg)
        await event.edit("🖼 **Картинка меню успешно изменена!**\nОткрой `.menu`, чтобы проверить.")

    @app.on(events.NewMessage(pattern=r"^\.settext(?: |$)(.*)", outgoing=True))
    async def cmd_settext(event):
        text = event.pattern_match.group(1).strip()
        cfg = load_config()

        if not text:
            if "custom_text" in cfg:
                del cfg["custom_text"]
                save_config(cfg)
            return await event.edit("🏷 **Кастомный статус удален.**")

        cfg["custom_text"] = text
        save_config(cfg)
        await event.edit(f"🏷 **Добавлен статус под заголовок:**\n`«{text}»`")

    @app.on(events.NewMessage(pattern=r"^\.setemo(?: |$)(.*)", outgoing=True))
    async def cmd_setemo(event):
        args = event.pattern_match.group(1).strip().split()
        if len(args) != 4:
            return await event.edit(
                "🩸 **Ошибка:** Укажи ровно 4 ID эмодзи через пробел.\n"
                "Порядок: `[Крест] [Капля_Крови] [Череп] [Сердце]`\n"
                "Пример: `.setemo 5442888 5445205 5442699 5442673`"
            )

        try:
            emo_cross = int(args[0])
            emo_blood = int(args[1])
            emo_skull = int(args[2])
            emo_heart = int(args[3])
        except ValueError:
            return await event.edit("☠️ **Ошибка:** ID должны быть числами!")

        cfg = load_config()
        cfg["emo_cross"] = emo_cross
        cfg["emo_blood"] = emo_blood
        cfg["emo_skull"] = emo_skull
        cfg["emo_heart"] = emo_heart
        save_config(cfg)

        await event.edit("🦇 **Кастомные эмодзи меню успешно обновлены!**")
