# Nightmare Core (Cross Userbot) — Stock Distribution

Чистая production-сборка модульного Telegram-юзербота **Nightmare Core (Cross Userbot)** на базе `Telethon`, подготовленная для headless-развертывания в Docker и бесшовной интеграции с **LumiHost** в формате запуска `Hikka` (`python3 -m nightmare`).

Автор ядра: `@yaficus`

---

## Возможности ядра

- `[OK]` **Hikka-совместимый запуск** — поддерживает `python3 -m nightmare ...`, `python3 main.py ...` и bash-установщик `install.sh` со стандартными флагами хостинга (`--port`, `--no-web`, `--root`, `--data-root` и др.). Неизвестные флаги хостинга безопасно игнорируются.
- `[OK]` **Встроенная статус-панель (`/`, `/panel`) и `/health`** — при передаче `--port <N>` (или `PORT` / `SERVER_PORT`) поднимает темную monospace статус-панель (`NIGHTMARE CORE // STATUS PANEL`) и JSON healthcheck-эндпоинт.
- `[OK]` **Headless-запуск без `input()`** — поддержка как `Telethon StringSession`, так и готовых `.session`-файлов. При невалидной сессии завершается с кодом `1` и понятным `[CRITICAL]`-логом.
- `[OK]` **Авто-создание инлайн-ассистента** — если `BOT_TOKEN` не задан, при первом запуске ядро автоматически создает бота через `@BotFather`, включает `/setinline` и сохраняет токен в `.env` (или `bot_token.txt`), чтобы процедура выполнялась ровно один раз.
- `[OK]` **Устойчивость к сбоям** — встроенный `SQLite`-hardening против кратковременных блокировок диска и `Connection Watchdog` (выход с кодом `1` при обрыве связи > 30 сек для автоматического рестарта супервизором).
- `[OK]` **Горячая модульная система** — установка, загрузка и выгрузка модулей без перезапуска ядра, плюс встроенный адаптер совместимости с модулями `Hikka / FTG`.

---

## Быстрый старт (LumiHost / Linux / Docker)

### 1. Через установщик `install.sh` (как в Hikka)

```bash
chmod +x install.sh

# Установка зависимостей в .venv и запуск со статус-панелью на порту 8080
./install.sh --port 8080

# Только установить зависимости (для сборщиков образов / хостингов)
./install.sh --no-run

# Установка в системный Python без .venv (Docker / контейнеры)
./install.sh --system --no-run
```

### 2. Прямой запуск пакета `python3 -m nightmare`

```bash
# С веб-панелью на порту 8080 (http://0.0.0.0:8080/panel и /health)
python3 -m nightmare --port 8080

# Headless-режим без веб-сервера
python3 -m nightmare --no-web

# Запуск с вынесенной папкой данных и флагом --root
python3 -m nightmare --root --port 8080 --data-root /data/nightmare

# Эквивалентный запуск через main.py
python3 main.py --port 8080
```

### 3. Запуск в Docker

```bash
docker build -t nightmare-core .

docker run -d \
  --name nightmare-core \
  --restart unless-stopped \
  -p 8080:8080 \
  -e API_ID="12345678" \
  -e API_HASH="your_api_hash" \
  -e SESSION="1BVtsOH..." \
  -e PORT="8080" \
  -v $(pwd)/modules:/app/modules \
  nightmare-core
```

---

## CLI-флаги запуска

Все флаги работают одинаково для `python3 -m nightmare`, `python3 main.py` и `./install.sh`:

| Флаг | Описание |
| :--- | :--- |
| `--port <int>` | Порт веб-панели (`/`, `/panel`) и `/health` на `0.0.0.0:<port>` (переопределяет `SERVER_PORT` / `PORT`) |
| `--no-web` | Полностью отключает встроенный HTTP-сервер |
| `--root` | Разрешить запуск от `root` (флаг совместимости с Hikka) |
| `--no-root` | Флаг совместимости (no-op) |
| `--proxy-pass` | Флаг совместимости для reverse-proxy (no-op) |
| `--data-root <path>` | Каталог для `.env`, файлов сессий (`*.session`), `bot_token.txt` и JSON-конфигов |
| `--api-id <int>` | Переопределить `API_ID` из CLI |
| `--api-hash <str>` | Переопределить `API_HASH` из CLI |
| `--session <str>` | Переопределить `SESSION` (StringSession или путь к `.session`) из CLI |
| `--bot-token <str>` | Переопределить `BOT_TOKEN` из CLI |

---

## Веб-панель и мониторинг (`/panel`, `/health`)

Когда задан `--port <N>` (или `PORT` / `SERVER_PORT` > 0) и не передан `--no-web`:

- **`GET /` и `GET /panel`** — темная статус-панель (`NIGHTMARE CORE // STATUS PANEL`): статус подключения к Telegram (`[ONLINE]` / `[OFFLINE]`), статус ассистента, аптайм, количество загруженных модулей, потребление RAM и автообновление каждые 15 секунд.
- **`GET /health`** — JSON-ответ для healthcheck-проб:
  ```json
  {
    "status": "ok",
    "bot": "nightmare-core",
    "connected": true,
    "modules": 6,
    "uptime_sec": 42
  }
  ```

---

## Переменные окружения (LumiHost / Docker)

Скопируйте `.env.example` в `.env` или передайте переменные напрямую в контейнер:

| Переменная | Обязательна | По умолчанию | Описание |
| :--- | :---: | :--- | :--- |
| `API_ID` | Да | — | Числовой API ID с `my.telegram.org` |
| `API_HASH` | Да | — | API Hash с `my.telegram.org` |
| `SESSION` | Да | `nightmare_session` | Строка `Telethon StringSession` **или** путь к `.session`-файлу |
| `BOT_TOKEN` | Нет | *(пусто)* | Токен бота-ассистента. Если пусто — создается автоматически через `@BotFather` |
| `USE_PROXY` | Нет | `False` | Использовать прокси (`False` для серверов и Docker) |
| `PROXY_TYPE` | Нет | `mtproto` | Тип прокси (`mtproto`, `socks5`, `socks4`, `http`) |
| `PROXY_HOST` | Нет | `127.0.0.1` | Хост прокси |
| `PROXY_PORT` | Нет | `1443` | Порт прокси |
| `PROXY_SECRET` | Нет | *(пусто)* | Секрет для MTProto-прокси |
| `SERVER_PORT` / `PORT` | Нет | `0` | Порт HTTP-панели (`/`, `/panel`, `/health`). `0` — отключено |

---

## Базовые команды

- `.menu` — открыть инлайн-панель управления (модули, кастомизация, справка).
- `.help` — список встроенных команд и установленных пользовательских модулей.
- `.ping` / `.serverinfo` — проверка отклика, аптайма и ресурсов контейнера (CPU / RAM / Disk).
- `.restart` — перезапуск ядра с уведомлением после старта.
- `.install` *(ответ на `.py`)* — установить модуль с авто-установкой pip-зависимостей (`# requires:`) и Hikka/FTG-адаптером.
- `.lm` *(ответ на `.py`)* — горячая установка и активация модуля без перезапуска.
- `.dlm <url>` — скачать и активировать модуль по прямой ссылке.
- `.ulm <имя>` — выгрузить хуки и удалить пользовательский модуль.
- `.sm <имя>` — отправить файл модуля в текущий чат.
- `.e <код>` / `.sh <команда>` — выполнение Python-кода и shell-команд.
- `.setpic <url>` / `.settext <текст>` / `.setemo <4 ID>` — кастомизация панели `.menu`.

---

## Структура проекта

```text
nightmare_core_stock/
├── nightmare/
│   ├── __init__.py      # Метаданные пакета
│   └── __main__.py      # Точка входа python3 -m nightmare
├── main.py              # CLI-парсер, StringSession, BotFather bootstrap, web-панель, watchdog
├── install.sh           # Hikka-совместимый bash-установщик (Unix LF)
├── requirements.txt     # Зависимости Python
├── Dockerfile           # Slim-образ python:3.12-slim (CMD python -u -m nightmare)
├── .env.example         # Шаблон переменных окружения
├── .gitignore           # Исключения для Git
├── LICENSE.md           # Информация о правах
├── core/
│   ├── __init__.py
│   ├── assistant.py     # Инлайн-панель .menu
│   ├── customizer.py    # Кастомизация визуала (.setpic, .settext, .setemo)
│   ├── eval.py          # Python eval (.e) и shell (.sh)
│   ├── installer.py     # Установщик модулей + Hikka/FTG-адаптер (.install)
│   ├── share.py         # Отправка модулей (.sm)
│   └── system.py        # Системные команды (.help, .ping, .serverinfo, .lm, .dlm, .ulm, .restart)
└── modules/
    └── .gitkeep         # Папка для пользовательских модулей
```
