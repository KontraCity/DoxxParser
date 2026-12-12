import asyncio
import logging
import sys

import yt_dlp

from config import Config
from cache import InstagramCache
from bot import TelegramBot


log = logging.getLogger("main")


async def main() -> None:
    log.info("Starting, yt-dlp %s", yt_dlp.version.__version__)
    try:
        config = Config("config.json")
    except Exception as error:
        log.error("Couldn't read config file: %s", error)
        sys.exit(1)

    try:
        cache = InstagramCache("cache/", "cookies.txt", config)
    except Exception as error:
        log.error("Couldn't init cache: %s", error)
        sys.exit(1)

    bot = TelegramBot(config=config, cache=cache)
    try:
        await bot.start()
    except Exception as error:
        log.exception("Bot crashed: %s", error)
        raise  # non-zero exit so systemd restarts us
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
