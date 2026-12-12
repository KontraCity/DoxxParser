import asyncio
import logging
import os
import time

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode, ChatAction
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
    TelegramForbiddenError,
)
from aiogram.types import Message, FSInputFile

from config import Config
from cache import InstagramCache, MediaError, MediaInfo
from texts import LanguageStats, translate

log = logging.getLogger("bot")

UPLOAD_ATTEMPTS = 3


class TelegramBot:
    def __init__(self, config: Config, cache: InstagramCache):
        # Default timeout is 60 s, which isn't enough to upload a 30-50 MB video on a slow uplink
        session = AiohttpSession(timeout=config.get_upload_timeout(), proxy=config.get_telegram_proxy())
        self.bot = Bot(
            token=config.get_bot_token(),
            session=session,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        self.dp = Dispatcher()
        self.cache = cache
        self.reply_on_errors = config.get_reply_on_errors()
        self.language_stats = LanguageStats()
        self._register_handlers()

    def _register_handlers(self):
        # Links can also arrive as captions (e.g. forwarded posts with a preview)
        self.dp.message(F.text & ~F.text.startswith("/"))(self.handle_normal_message)
        self.dp.message(F.caption)(self.handle_normal_message)

    async def handle_normal_message(self, message: Message):
        text = message.text or message.caption or ""
        if "instagram.com" not in text:
            return

        user = message.from_user
        username = (user.username or user.first_name) if user else "unknown"
        language = user.language_code if user else None
        log.info("Request from @%s (language: %s): %r", username, language or "unknown", text[:200])
        if user and not user.is_bot:
            self.language_stats.record(user.id, language)

        # Keep "sending video..." visible while we download and upload
        action = asyncio.create_task(self._keep_chat_action(message))
        try:
            try:
                media = await self.cache.get_media(text)
            except MediaError as error:
                log.warning("Download failed for %r: %s", text[:200], error)
                await self._reply_error(message, error.user_message)
                return
            if media is None:
                return

            await self._send(message, text, media)
        except Exception:
            log.exception("Unexpected error while handling %r", text[:200])
            await self._reply_error(message, "Something went wrong. Try again in a minute.")
        finally:
            action.cancel()

    async def _send(self, message: Message, text: str, media: MediaInfo):
        for attempt in range(1, UPLOAD_ATTEMPTS + 1):
            # 1) Fast path: Telegram already has this video, resend by file_id (no upload)
            if media.telegram_file_id:
                try:
                    await message.reply_video(
                        video=media.telegram_file_id,
                        supports_streaming=True,
                        disable_notification=True,
                    )
                    log.info("Media %s resent by file_id", media.media_id)
                    return
                except TelegramBadRequest as error:
                    log.warning("Stored file_id for %s rejected (%s), uploading again", media.media_id, error)
                    self.cache.forget_file_id(media.media_id)
                    media.telegram_file_id = None
                    if not (media.path and os.path.isfile(media.path)):
                        try:
                            media = await self.cache.redownload(text)
                        except MediaError as download_error:
                            await self._reply_error(message, download_error.user_message)
                            return

            # 2) Upload the file
            if not (media.path and os.path.isfile(media.path)):
                try:
                    media = await self.cache.redownload(text)
                except MediaError as download_error:
                    await self._reply_error(message, download_error.user_message)
                    return

            self.cache.acquire(media.path)
            try:
                start = time.time()
                sent = await message.reply_video(
                    video=FSInputFile(path=media.path, filename=os.path.basename(media.path)),
                    width=media.width,
                    height=media.height,
                    duration=media.duration,
                    supports_streaming=True,
                    disable_notification=True,
                )
                log.info("Media %s uploaded in %.1fs", media.media_id, time.time() - start)
                if sent.video:
                    self.cache.remember_file_id(media.media_id, sent.video.file_id)
                return
            except TelegramRetryAfter as error:
                log.warning("Flood control, sleeping %ss", error.retry_after)
                await asyncio.sleep(error.retry_after + 1)
            except (TelegramNetworkError, TelegramServerError, asyncio.TimeoutError) as error:
                log.warning("Upload of %s failed (attempt %d/%d): %s",
                            media.media_id, attempt, UPLOAD_ATTEMPTS, error)
                await asyncio.sleep(3 * attempt)
            except TelegramForbiddenError:
                return  # bot was kicked or blocked; nothing to do
            except TelegramBadRequest as error:
                # e.g. "message to reply not found" if the user deleted their message
                if "reply" in str(error).lower():
                    await self.bot.send_video(
                        chat_id=message.chat.id,
                        video=FSInputFile(path=media.path, filename=os.path.basename(media.path)),
                        supports_streaming=True,
                        disable_notification=True,
                    )
                    return
                raise
            finally:
                self.cache.release(media.path)

        await self._reply_error(message, "Telegram didn't accept the upload. Try again in a minute.")

    async def _keep_chat_action(self, message: Message):
        try:
            while True:
                await self.bot.send_chat_action(message.chat.id, ChatAction.UPLOAD_VIDEO)
                await asyncio.sleep(4.5)
        except asyncio.CancelledError:
            pass
        except Exception:
            pass  # cosmetic only

    async def _reply_error(self, message: Message, text: str):
        if not self.reply_on_errors:
            return
        language = message.from_user.language_code if message.from_user else None
        try:
            await message.reply(translate(text, language), disable_notification=True)
        except Exception:
            pass

    async def start(self):
        # Drop any pending updates that arrived while bot was offline
        await self.bot.delete_webhook(drop_pending_updates=True)
        # handle_as_tasks (default) lets several requests run at once now that downloads don't block the loop
        await self.dp.start_polling(self.bot)

    async def close(self):
        await self.bot.session.close()
