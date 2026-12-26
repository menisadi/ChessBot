"""Point the Telegram bot at the deployed Lambda Function URL.

Usage: uv run set_webhook.py <function-url>

Reads BOT_TOKEN and WEBHOOK_SECRET from the environment or from .env.
"""

import os
import sys

import telebot
from dotenv import load_dotenv


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage: uv run set_webhook.py <function-url>")
    load_dotenv()
    bot = telebot.TeleBot(os.environ["BOT_TOKEN"])
    bot.set_webhook(url=sys.argv[1], secret_token=os.environ["WEBHOOK_SECRET"])
    print(bot.get_webhook_info())


if __name__ == "__main__":
    main()
