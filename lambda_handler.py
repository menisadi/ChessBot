"""AWS Lambda entry point: receives Telegram webhook updates via a Function URL."""

from __future__ import annotations

import base64
import hmac
import os
import traceback
from typing import Any

import telebot

from bot import bot

SECRET_HEADER = "x-telegram-bot-api-secret-token"


def handler(event: dict[str, Any], context: object) -> dict[str, Any]:
    expected = os.environ["WEBHOOK_SECRET"]
    received = (event.get("headers") or {}).get(SECRET_HEADER, "")
    if not hmac.compare_digest(received, expected):
        return {"statusCode": 403, "body": "forbidden"}

    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()

    try:
        update = telebot.types.Update.de_json(body)
        if update is not None:
            bot.process_new_updates([update])
    except Exception:  # noqa: BLE001
        # Answer 200 anyway: an error status makes Telegram resend the same
        # update again and again.
        traceback.print_exc()
    return {"statusCode": 200, "body": "ok"}
