from __future__ import annotations

import argparse
import threading

from .bot import BotRunner, ReminderWorker
from .config import load_config
from .storage import Storage
from .telegram_api import TelegramAPI
from .web import AdminWebApp


def run_site() -> None:
    config = load_config()
    storage = Storage(config.database.path)
    web = AdminWebApp(config, storage)
    web.serve(config.web.host, config.web.port)


def run_bot() -> None:
    config = load_config()
    storage = Storage(config.database.path)
    api = TelegramAPI(config.telegram.token)
    bot = BotRunner(config, storage, api)
    reminders = ReminderWorker(config, storage, api)

    bot_thread = threading.Thread(target=bot.run, daemon=True)
    reminder_thread = threading.Thread(target=reminders.run, daemon=True)

    bot_thread.start()
    reminder_thread.start()

    print("[main] bot + reminders started")
    bot_thread.join()


def run_all() -> None:
    config = load_config()
    storage = Storage(config.database.path)
    api = TelegramAPI(config.telegram.token)

    web = AdminWebApp(config, storage)
    bot = BotRunner(config, storage, api)
    reminders = ReminderWorker(config, storage, api)

    web_thread = threading.Thread(
        target=web.serve,
        args=(config.web.host, config.web.port),
        daemon=True,
    )
    bot_thread = threading.Thread(target=bot.run, daemon=True)
    reminder_thread = threading.Thread(target=reminders.run, daemon=True)

    web_thread.start()
    bot_thread.start()
    reminder_thread.start()

    print("[main] full service started")
    web_thread.join()


def main() -> None:
    parser = argparse.ArgumentParser(description="Manicure booking bot and admin panel")
    parser.add_argument(
        "--mode",
        choices=("all", "bot", "site"),
        default="all",
        help="What to start",
    )
    args = parser.parse_args()

    if args.mode == "bot":
        run_bot()
    elif args.mode == "site":
        run_site()
    else:
        run_all()
