#!/usr/bin/env python3
"""
Telegram bot webhook server — minimal Flask-based template.

Receives Telegram updates via webhook, dispatches commands,
replies through Telegram Bot API.

Single-user mode by default (whitelist via TG_AUTHORIZED_CHAT_ID).
Set TG_AUTHORIZED_CHAT_ID=0 to allow any user (multi-user mode).

Env vars:
    TG_BOT_TOKEN            — bot token from @BotFather (required)
    TG_AUTHORIZED_CHAT_ID   — chat_id to authorize, or 0 for multi-user (default 0)
    PORT                    — server port (default 5000)
    HOST                    — server host (default 0.0.0.0)
"""
import logging
import os
import socket
import sys
from typing import Any

import requests
import urllib3.util.connection as urllib3_cn
from flask import Flask, request

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("telegram-bot")

TG_BOT_TOKEN = os.environ.get("TG_BOT_TOKEN", "")
AUTHORIZED_CHAT_ID = int(os.environ.get("TG_AUTHORIZED_CHAT_ID", "0"))
PORT = int(os.environ.get("PORT", "5000"))
HOST = os.environ.get("HOST", "0.0.0.0")

if not TG_BOT_TOKEN:
    log.error("TG_BOT_TOKEN not set. Get one from @BotFather and set it in .env")
    sys.exit(1)


# ---------------------------------------------------------------------------
# Network workaround for IPv6-only DNS responses
# ---------------------------------------------------------------------------
# Some hosting environments resolve api.telegram.org to IPv6, but
# only have IPv4 outbound. Force IPv4 to avoid "Network is unreachable".
def _force_ipv4() -> int:
    return socket.AF_INET


urllib3_cn.allowed_gai_family = _force_ipv4

TG_API = f"https://api.telegram.org/bot{TG_BOT_TOKEN}"
TG_MAX_MSG_LEN = 4000  # Telegram limit is 4096; keep margin


# ---------------------------------------------------------------------------
# Telegram API helpers
# ---------------------------------------------------------------------------
def send_message(chat_id: int, text: str, parse_mode: str = "Markdown") -> None:
    """Send a message. Falls back to plain text if Markdown parsing fails."""
    if len(text) > TG_MAX_MSG_LEN:
        text = text[: TG_MAX_MSG_LEN - 30] + "\n\n…[truncated]"
    try:
        r = requests.post(
            f"{TG_API}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": parse_mode},
            timeout=10,
        )
        if r.status_code != 200:
            log.warning("sendMessage returned %s: %s", r.status_code, r.text[:200])
            # Retry without parse_mode in case of Markdown error
            requests.post(
                f"{TG_API}/sendMessage",
                json={"chat_id": chat_id, "text": text},
                timeout=10,
            )
    except Exception as e:
        log.exception("sendMessage failed: %s", e)


# ---------------------------------------------------------------------------
# Command handlers — add your own here
# ---------------------------------------------------------------------------
HELP_TEXT = """🤖 *Bot commands*

`/start` — say hi
`/help` — this message
`/echo <text>` — echo text back
`/info` — chat info

Add custom handlers in `bot.py`."""


def handle_start(chat_id: int, args: str) -> str:
    return "Hi! I'm a Telegram bot built from the python-telegram-webhook-template. Type `/help` to see what I can do."


def handle_help(chat_id: int, args: str) -> str:
    return HELP_TEXT


def handle_echo(chat_id: int, args: str) -> str:
    if not args:
        return "Type something after `/echo` and I'll repeat it."
    return f"You said: {args}"


def handle_info(chat_id: int, args: str) -> str:
    return f"Your chat_id is `{chat_id}`. Bot mode: {'single-user' if AUTHORIZED_CHAT_ID else 'multi-user'}."


# Register handlers — command name → function
COMMANDS = {
    "/start": handle_start,
    "/help": handle_help,
    "/echo": handle_echo,
    "/info": handle_info,
}


def dispatch(chat_id: int, text: str) -> str:
    """Parse text into command + args, dispatch to handler."""
    parts = text.split(maxsplit=1)
    cmd = parts[0] if parts else ""
    args = parts[1] if len(parts) > 1 else ""

    handler = COMMANDS.get(cmd)
    if handler:
        return handler(chat_id, args)

    if cmd.startswith("/"):
        return f"Unknown command: `{cmd}`. Type `/help` for the list."

    # Free text — fall back to echo
    return handle_echo(chat_id, text)


# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
app = Flask(__name__)


@app.post("/webhook")
def webhook():
    update = request.get_json(silent=True) or {}
    msg = update.get("message")
    if not msg or "text" not in msg:
        return "", 200

    sender_id = msg.get("from", {}).get("id")
    if AUTHORIZED_CHAT_ID and sender_id != AUTHORIZED_CHAT_ID:
        log.warning("Drop message from unauthorized chat_id=%s", sender_id)
        return "", 200

    chat_id = msg["chat"]["id"]
    text = msg["text"].strip()
    log.info("Received from %s: %s", chat_id, text[:80])

    try:
        reply = dispatch(chat_id, text)
    except Exception as e:
        log.exception("Handler error")
        reply = f"❌ Internal error: {type(e).__name__}: {str(e)[:200]}"

    send_message(chat_id, reply)
    return "", 200


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "telegram-bot",
        "mode": "single-user" if AUTHORIZED_CHAT_ID else "multi-user",
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    log.info("Starting on %s:%d", HOST, PORT)
    log.info(
        "Auth mode: %s",
        f"single-user (chat_id={AUTHORIZED_CHAT_ID})"
        if AUTHORIZED_CHAT_ID
        else "multi-user (accepting all)",
    )
    app.run(host=HOST, port=PORT, debug=False)
