import os
import sys
import time

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import Message, FSInputFile

from config import Config
from cache import InstagramCache


class TelegramBot:
    def __init__(self, config: Config, cache: InstagramCache):
        self.bot = Bot(token=config.get_bot_token(), default=DefaultBotProperties(parse_mode=ParseMode.HTML))
        self.dp = Dispatcher()
        self.cache = cache
        self._register_handlers()

    def _register_handlers(self):
        self.dp.message(F.text, ~F.text.startswith("/"))(self.handle_normal_message)

    async def handle_normal_message(self, message: Message):
        media_path = self.cache.get_media_path(message.text)
        if media_path is None:
            return
        media_filename = os.path.basename(media_path)

        try:
            username = message.from_user.username or message.from_user.first_name
            print(f"Processing request from user: @{username} (\"{message.text}\")")

            start = time.time()
            video = FSInputFile(path=media_path, filename=media_filename)
            await message.reply_video(video=video, supports_streaming=True, disable_notification=True)
            elapsed = time.time() - start
            print(f"Media \"{media_filename}\" uploaded to Telegram in {elapsed:.1f}s")
        except Exception as error:
            print(f"An error occurred while trying to send video: {error}", sys.stderr)

    async def start(self):
        # Drop any pending updates that arrived while bot was offline
        await self.bot.delete_webhook(drop_pending_updates=True)
        await self.dp.start_polling(self.bot)

    async def close(self):
        await self.bot.session.close()
