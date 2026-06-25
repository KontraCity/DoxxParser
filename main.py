import asyncio
import logging
import sys

from config import Config
from cache import InstagramCache
from bot import TelegramBot


async def main() -> None:
    try:
        config = Config("config.json")
    except Exception as error:
        print(f"An error occurred while trying to read config file: {error}", file=sys.stderr)
        return

    try:
        cache = InstagramCache("cache/", "cookies.txt", config)
    except Exception as error:
        print(f"An error occurred while trying to init cache: {error}", file=sys.stderr)
        return

    bot = TelegramBot(config=config, cache=cache)
    try:
        await bot.start()
    except Exception as error:
        print(f"An error occurred while the bot was running: {error}", file=sys.stderr)
    finally:
        await bot.close()


class SuppressUpdateLogs(logging.Filter):
    def filter(self, record):
        message = record.getMessage()
        return "is handled" not in message and "is not handled" not in message


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(name)s %(levelname)s: %(message)s", stream=sys.stdout)
    logging.getLogger("aiogram.event").addFilter(SuppressUpdateLogs())
    asyncio.run(main())
