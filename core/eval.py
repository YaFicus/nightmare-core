import sys
import io
import time
import html
import traceback
import asyncio
import os
import re
import json
import math
from telethon import events

_EVAL_IO_LOCK = asyncio.Lock()


def pe(doc_id: int, fallback: str) -> str:
    return f'<tg-emoji emoji-id="{doc_id}">{fallback}</tg-emoji>'


EMO_CROSS = 5442888273263354681
EMO_BLOOD = 5445205163306410132
EMO_SKULL = 5442699732788996245


def format_time(ms: float) -> str:
    if ms < 1.0:
        return f"{ms * 1000:.0f} µs"
    elif ms < 1000.0:
        return f"{ms:.2f} ms"
    else:
        return f"{ms / 1000.0:.2f} s"


def clean_code(code: str) -> str:
    code = code.strip()
    if code.startswith("```") and code.endswith("```"):
        lines = code.splitlines()
        if len(lines) > 2:
            return "\n".join(lines[1:-1]).strip()
        return code.strip("`").strip()
    if code.startswith("`") and code.endswith("`"):
        return code.strip("`").strip()
    return code


async def aexec(code: str, env: dict):
    code = clean_code(code)
    lines = [line for line in code.splitlines() if line.strip()]
    if not lines:
        return None, "", "", None, 0.0

    if (
        len(lines) == 1
        and not any(kw in lines[0] for kw in ("import ", "def ", "return ", "for ", "while ", "if ", "class "))
        and not re.search(r"(?<![=!<>])=(?!=)", lines[0])
    ):
        expr = lines[0]
        if expr.startswith("await "):
            func_code = f"async def __ex():\n    return await {expr[6:]}"
        else:
            func_code = f"async def __ex():\n    return ({expr})"
    else:
        indented = "\n".join("    " + line for line in code.splitlines())
        func_code = f"async def __ex():\n{indented}"

    ret, exc = None, None
    t0 = time.perf_counter()
    async with _EVAL_IO_LOCK:
        old_stdout, old_stderr = sys.stdout, sys.stderr
        out_buf, err_buf = io.StringIO(), io.StringIO()
        sys.stdout, sys.stderr = out_buf, err_buf
        try:
            exec(func_code, env)
            ret = await env["__ex"]()
        except Exception:
            exc = traceback.format_exc()
        finally:
            sys.stdout, sys.stderr = old_stdout, old_stderr

    duration_ms = (time.perf_counter() - t0) * 1000
    stdout = out_buf.getvalue()
    stderr = err_buf.getvalue()
    return ret, stdout, stderr, exc, duration_ms


def register(app):
    @app.on(events.NewMessage(pattern=r"^\.(e|eval)(?:\s+([\s\S]+))?$", outgoing=True))
    async def eval_cmd(event):
        raw_input = event.pattern_match.group(2)
        reply = await event.get_reply_message()

        if raw_input:
            code = raw_input
        elif reply and reply.raw_text:
            if not reply.out:
                return await event.edit(
                    f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕰𝖝𝖊𝖈:</b> [ERR] Выполнение кода из чужого сообщения заблокировано в целях безопасности.",
                    parse_mode="html",
                )
            code = reply.raw_text
        else:
            return await event.edit(
                f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕰𝖝𝖊𝖈:</b> Укажи код для выполнения!\n"
                f"<i>Пример:</i> <code>.e 2 + 2</code> или <code>.e await client.get_me()</code>",
                parse_mode="html",
            )

        await event.edit("⚡ <i>Выполняю...</i>", parse_mode="html")

        chat = await event.get_chat()
        env = {
            "app": app,
            "client": app,
            "c": app,
            "event": event,
            "msg": event,
            "m": event,
            "reply": reply,
            "r": reply,
            "chat": chat,
            "asyncio": asyncio,
            "os": os,
            "sys": sys,
            "time": time,
            "re": re,
            "json": json,
            "math": math,
        }

        ret, stdout, stderr, exc, dt = await aexec(code, env)
        time_str = format_time(dt)

        if exc:
            error_text = (
                f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕰𝖗𝖗𝖔𝖗</b> · <code>{time_str}</code> ⚠️\n\n"
                f"<b>📥 𝕮𝖔𝖉𝖊:</b>\n<pre><code class=\"language-python\">{html.escape(code[:300])}</code></pre>\n\n"
                f"<b>❌ 𝕿𝖗𝖆𝖈𝖊𝖇𝖆𝖈𝖐:</b>\n<pre><code class=\"language-python\">{html.escape(exc.strip())}</code></pre>"
            )
            if len(error_text) > 4000:
                buf = io.BytesIO(exc.encode("utf-8"))
                buf.name = "eval_error.txt"
                await event.delete()
                return await app.send_file(
                    event.chat_id,
                    buf,
                    caption=f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕰𝖗𝖗𝖔𝖗</b> · <code>{time_str}</code> (в файле)",
                    parse_mode="html",
                    reply_to=event.reply_to_msg_id,
                )
            return await event.edit(error_text, parse_mode="html")

        out_parts = []
        if stdout.strip():
            out_parts.append(stdout.strip())
        if stderr.strip():
            out_parts.append(f"[STDERR]\n{stderr.strip()}")
        if ret is not None:
            out_parts.append(repr(ret))

        final_output = "\n".join(out_parts) if out_parts else "None (0 stdout)"

        result_text = (
            f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕰𝖝𝖊𝖈</b> · <code>{time_str}</code> {pe(EMO_BLOOD, '🩸')}\n\n"
            f"<b>📥 𝕮𝖔𝖉𝖊:</b>\n<pre><code class=\"language-python\">{html.escape(code[:300])}</code></pre>\n\n"
            f"<b>📤 𝕺𝖚𝖙𝖕𝖚𝖙:</b>\n<pre><code class=\"language-python\">{html.escape(final_output)}</code></pre>"
        )

        if len(result_text) > 4000:
            content = f"=== INPUT CODE ===\n{code}\n\n=== OUTPUT ===\n{final_output}"
            buf = io.BytesIO(content.encode("utf-8"))
            buf.name = "eval_output.txt"
            await event.delete()
            return await app.send_file(
                event.chat_id,
                buf,
                caption=f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕰𝖝𝖊𝖈</b> · <code>{time_str}</code> {pe(EMO_BLOOD, '🩸')} (вывод в файле)",
                parse_mode="html",
                reply_to=event.reply_to_msg_id,
            )

        await event.edit(result_text, parse_mode="html")

    @app.on(events.NewMessage(pattern=r"^\.sh(?:\s+([\s\S]+))?$", outgoing=True))
    async def sh_cmd(event):
        cmd = event.pattern_match.group(1)
        if not cmd:
            return await event.edit(
                f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕾𝖍𝖊𝖑𝖑:</b> Укажи bash команду!\n"
                f"<i>Пример:</i> <code>.sh uptime</code> или <code>.sh df -h</code>",
                parse_mode="html",
            )

        await event.edit("⚡ <i>Выполняю команду в shell...</i>", parse_mode="html")

        t0 = time.perf_counter()
        proc = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30.0)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return await event.edit(
                f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕾𝖍𝖊𝖑𝖑:</b> [ERR] Превышен таймаут выполнения (30.0 сек), процесс завершен.",
                parse_mode="html",
            )
        dt = (time.perf_counter() - t0) * 1000
        time_str = format_time(dt)

        out = stdout.decode("utf-8", errors="replace").strip()
        err = stderr.decode("utf-8", errors="replace").strip()

        res_output = out if out else (err if err else "[No Output / Code 0]")

        sh_text = (
            f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕾𝖍𝖊𝖑𝖑</b> · <code>{time_str}</code> {pe(EMO_SKULL, '☠️')}\n\n"
            f"<b>💻 𝕮𝖔𝖒𝖒𝖆𝖓𝖉:</b>\n<pre><code class=\"language-bash\">{html.escape(cmd)}</code></pre>\n\n"
            f"<b>📤 𝕺𝖚𝖙𝖕𝖚𝖙:</b>\n<pre><code class=\"language-bash\">{html.escape(res_output)}</code></pre>"
        )

        if len(sh_text) > 4000:
            content = f"COMMAND: {cmd}\n\n{res_output}"
            buf = io.BytesIO(content.encode("utf-8"))
            buf.name = "sh_output.txt"
            await event.delete()
            return await app.send_file(
                event.chat_id,
                buf,
                caption=f"{pe(EMO_CROSS, '✝')} <b>𝕹𝖎𝖌𝖍𝖙𝖒𝖆𝖗𝖊 𝕾𝖍𝖊𝖑𝖑</b> · <code>{time_str}</code> (вывод в файле)",
                parse_mode="html",
                reply_to=event.reply_to_msg_id,
            )

        await event.edit(sh_text, parse_mode="html")
