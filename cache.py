import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, asdict

import yt_dlp

from config import Config

log = logging.getLogger("cache")

# Telegram Bot API refuses uploads above 50 MB (unless a local Bot API server is used)
TELEGRAM_UPLOAD_LIMIT = 50 * 1024 * 1024

# Matches:
#   instagram.com/reel/ID, /reels/ID, /tv/ID, /p/ID
#   instagram.com/<username>/reel/ID  (links copied from a profile page)
#   with or without www./m., query strings, trailing slashes, surrounding text
URL_RE = re.compile(
    r"(?:https?://)?(?:www\.|m\.)?instagram\.com/(?:[A-Za-z0-9_.]+/)?(reels?|tv|p)/([A-Za-z0-9_\-]+)"
)

# Errors that will not go away by retrying.
# Note: 401, "empty media response" and "Failed to parse JSON" are NOT here on purpose:
# they are Instagram throttling anonymous requests and often succeed on a later attempt.
PERMANENT_ERROR_MARKERS = (
    "private",
    "available to everyone",          # age/audience-restricted, needs logged-in cookies
    "certain audiences",
    "unsupported url",
    "no video formats found",
    "there is no video in this post",
    "this content isn't available",
    "page not found",
    "http error 404",
)


class MediaError(Exception):
    """Download failed. `user_message` is safe to show in Telegram."""

    def __init__(self, user_message: str, detail: str = ""):
        super().__init__(detail or user_message)
        self.user_message = user_message


@dataclass
class MediaInfo:
    media_id: str
    path: str
    width: int | None = None
    height: int | None = None
    duration: int | None = None
    telegram_file_id: str | None = None


def extract_media_id(text: str):
    """Return (kind, media_id) of the first Instagram link in the text, or None."""
    match = URL_RE.search(text or "")
    if not match:
        return None
    kind = "reel" if match[1].startswith("reel") else match[1]
    return kind, match[2]


def _find_ffmpeg():
    """Prefer an ffmpeg binary shipped next to the bot, then PATH."""
    here = os.path.dirname(os.path.abspath(__file__))
    for name in ("ffmpeg", "ffmpeg.exe"):
        for base in (os.getcwd(), here):
            candidate = os.path.join(base, name)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    return shutil.which("ffmpeg")


class InstagramCache:
    def __init__(self, cache_path: str, cookies_path: str, config: Config):
        self.cache_path = os.path.abspath(cache_path)
        self.tmp_path = os.path.join(self.cache_path, ".tmp")
        self.index_path = os.path.join(self.cache_path, "index.json")
        self.cookies_path = cookies_path
        self.cache_limit = int(config.get_cache_limit_gb() * (1024 ** 3))
        self.max_attempts = config.get_download_attempts()
        self.proxy = config.get_instagram_proxy()

        self.ffmpeg = _find_ffmpeg()
        if self.ffmpeg is None:
            log.warning("ffmpeg not found: separate video+audio streams can't be merged, downloads will be worse")
        else:
            log.info("Using ffmpeg at %s", self.ffmpeg)

        # One lock per media id so two users sending the same reel don't download it twice,
        # and a global semaphore so a burst of links doesn't get the server IP rate-limited.
        self._locks: dict[str, tuple[asyncio.Lock, int]] = {}
        self._download_slots = asyncio.Semaphore(config.get_max_parallel_downloads())
        # Files currently being uploaded must not be evicted from the cache
        self._in_use: dict[str, int] = {}

        self._init_filesystem()
        self._index = self._load_index()

    # ---------- filesystem / index ----------

    def _init_filesystem(self):
        os.makedirs(self.cache_path, exist_ok=True)
        # Leftovers from a crash mid-download
        shutil.rmtree(self.tmp_path, ignore_errors=True)
        os.makedirs(self.tmp_path, exist_ok=True)
        if not os.path.isfile(self.cookies_path):
            log.warning("No %s found: Instagram will rate-limit/require login far more often", self.cookies_path)
            self.cookies_path = None

    def _load_index(self) -> dict:
        try:
            with open(self.index_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            return {k: MediaInfo(**v) for k, v in data.items()}
        except FileNotFoundError:
            return {}
        except Exception as error:
            log.warning("Cache index is unreadable (%s), starting with an empty one", error)
            return {}

    def _save_index(self):
        tmp = self.index_path + ".new"
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump({k: asdict(v) for k, v in self._index.items()}, file)
        os.replace(tmp, self.index_path)

    def _final_path(self, media_id: str):
        return os.path.join(self.cache_path, f"{media_id}.mp4")

    def acquire(self, path: str):
        self._in_use[path] = self._in_use.get(path, 0) + 1

    def release(self, path: str):
        count = self._in_use.get(path, 0) - 1
        if count <= 0:
            self._in_use.pop(path, None)
        else:
            self._in_use[path] = count

    def remember_file_id(self, media_id: str, file_id: str):
        info = self._index.get(media_id)
        if info is not None and info.telegram_file_id != file_id:
            info.telegram_file_id = file_id
            self._save_index()

    def forget_file_id(self, media_id: str):
        info = self._index.get(media_id)
        if info is not None and info.telegram_file_id:
            info.telegram_file_id = None
            self._save_index()

    def _check_and_clear_cache(self, incoming_size: int = 0):
        files = []
        for name in os.listdir(self.cache_path):
            path = os.path.join(self.cache_path, name)
            if not name.endswith(".mp4") or not os.path.isfile(path):
                continue
            stat = os.stat(path)
            files.append((stat.st_mtime, stat.st_size, path))

        total_size = sum(size for _, size, _ in files) + incoming_size
        if total_size < self.cache_limit:
            return

        files.sort()  # oldest first
        deleted, freed = 0, 0
        for _, size, path in files:
            if total_size < self.cache_limit:
                break
            if path in self._in_use:
                continue
            try:
                os.remove(path)
            except OSError as error:
                log.warning("Couldn't evict %s: %s", path, error)
                continue
            # Keep the Telegram file_id: the video can still be resent without the local file
            media_id = os.path.basename(path)[:-4]
            if media_id in self._index:
                self._index[media_id].path = ""
            deleted += 1
            freed += size
            total_size -= size

        if deleted:
            self._save_index()
            log.info("Freed %.1f MB by deleting %d file(s)", freed / 1024 ** 2, deleted)

    # ---------- public API ----------

    async def get_media(self, text: str) -> MediaInfo | None:
        """Return cached/downloaded media for the first Instagram link in `text`.
        None = no Instagram link. Raises MediaError on failure."""
        parsed = extract_media_id(text)
        if parsed is None:
            return None
        kind, media_id = parsed

        lock, users = self._locks.get(media_id, (asyncio.Lock(), 0))
        self._locks[media_id] = (lock, users + 1)
        try:
            async with lock:
                info = self._index.get(media_id)
                if info is not None and (info.telegram_file_id or (info.path and os.path.isfile(info.path))):
                    if info.path and os.path.isfile(info.path):
                        os.utime(info.path)  # mark as recently used, so LRU eviction keeps popular reels
                    return info

                async with self._download_slots:
                    info = await asyncio.to_thread(self._download, kind, media_id)
                self._index[media_id] = info
                self._save_index()
                return info
        finally:
            # drop the lock once nobody is using it, so the dict doesn't grow forever
            lock, users = self._locks[media_id]
            if users <= 1:
                del self._locks[media_id]
            else:
                self._locks[media_id] = (lock, users - 1)

    async def redownload(self, text: str) -> MediaInfo | None:
        """Used when Telegram rejects a stale file_id and the local file is gone."""
        parsed = extract_media_id(text)
        if parsed is None:
            return None
        self._index.pop(parsed[1], None)
        return await self.get_media(text)

    # ---------- download (runs in a worker thread) ----------

    def _ydl_opts(self, out_template: str):
        opts = {
            "quiet": True,
            "no_warnings": False,
            "noprogress": True,
            "noplaylist": True,          # carousel posts: take the first video only
            "playlist_items": "1",
            "outtmpl": out_template,
            "format": (
                "bv*[vcodec^=avc][height<=720]+ba"     # H.264 video ≤720p + best audio
                "/b[vcodec^=avc][height<=720]"         # single-file H.264 ≤720p
                "/bv*[height<=720]+ba"                 # any codec ≤720p (transcoded below if needed)
                "/b[height<=720]"
                "/bv*+ba/b"                            # anything at all
            ),
            "merge_output_format": "mp4",
            "socket_timeout": 30,
            "retries": 5,
            "fragment_retries": 5,
            "extractor_retries": 3,
            "file_access_retries": 3,
            "max_filesize": 300 * 1024 * 1024,         # don't let a giant IGTV fill the disk
        }
        if self.ffmpeg:
            opts["ffmpeg_location"] = self.ffmpeg
        if self.cookies_path:
            opts["cookiefile"] = self.cookies_path
        if self.proxy:
            opts["proxy"] = self.proxy
        return opts

    def _download(self, kind: str, media_id: str) -> MediaInfo:
        url = f"https://www.instagram.com/{kind}/{media_id}/"
        last_error = None

        for attempt in range(1, self.max_attempts + 1):
            work_dir = tempfile.mkdtemp(prefix=f"{media_id}-", dir=self.tmp_path)
            try:
                start = time.time()
                with yt_dlp.YoutubeDL(self._ydl_opts(os.path.join(work_dir, "video.%(ext)s"))) as ydl:
                    info = ydl.extract_info(url, download=True)
                if info and info.get("_type") == "playlist":
                    entries = [e for e in (info.get("entries") or []) if e]
                    if not entries:
                        raise MediaError("There's no video in that post.")
                    info = entries[0]

                downloaded = self._pick_video_file(work_dir)
                if downloaded is None:
                    raise MediaError("There's no video in that post.")

                downloaded = self._ensure_telegram_friendly(downloaded, info, work_dir)

                size = os.path.getsize(downloaded)
                if size > TELEGRAM_UPLOAD_LIMIT:
                    downloaded = self._shrink(downloaded, info, work_dir)
                    size = os.path.getsize(downloaded)
                    if size > TELEGRAM_UPLOAD_LIMIT:
                        raise MediaError("That video is too big for Telegram (over 50 MB).")

                self._check_and_clear_cache(incoming_size=size)
                final_path = self._final_path(media_id)
                os.replace(downloaded, final_path)  # atomic: the cache never contains half-written files

                log.info("Media %s downloaded in %.1fs (%.1f MB, attempt %d)",
                         media_id, time.time() - start, size / 1024 ** 2, attempt)
                return MediaInfo(
                    media_id=media_id,
                    path=final_path,
                    width=_int(info.get("width")),
                    height=_int(info.get("height")),
                    duration=_int(info.get("duration")),
                )
            except MediaError:
                raise
            except Exception as error:
                last_error = error
                message = str(error).lower()
                log.warning("Download of %s failed (attempt %d/%d): %s", media_id, attempt, self.max_attempts, error)
                if any(marker in message for marker in PERMANENT_ERROR_MARKERS):
                    break
                if attempt < self.max_attempts:
                    # Rate limits from Instagram clear up after a short pause; back off harder each time
                    time.sleep(min(5 * 2 ** (attempt - 1), 40))
            finally:
                shutil.rmtree(work_dir, ignore_errors=True)

        raise MediaError(_user_message_for(last_error), str(last_error))

    @staticmethod
    def _pick_video_file(work_dir: str):
        candidates = [
            os.path.join(work_dir, name) for name in os.listdir(work_dir)
            if name.startswith("video.") and not name.endswith((".part", ".ytdl", ".temp"))
            and os.path.splitext(name)[1].lower() in (".mp4", ".mkv", ".webm", ".mov")
        ]
        return max(candidates, key=os.path.getsize) if candidates else None

    def _ensure_telegram_friendly(self, path: str, info: dict, work_dir: str):
        """Telegram only plays H.264/AAC in MP4 inline. Transcode anything else."""
        vcodec = (info.get("vcodec") or "").lower()
        acodec = (info.get("acodec") or "").lower()
        is_mp4 = path.lower().endswith(".mp4")
        video_ok = vcodec.startswith(("avc", "h264"))
        audio_ok = acodec in ("", "none") or acodec.startswith(("mp4a", "aac"))
        if is_mp4 and video_ok and audio_ok:
            return path
        if not self.ffmpeg:
            return path  # best effort; Telegram may show it as a file instead of a playable video
        out = os.path.join(work_dir, "converted.mp4")
        self._ffmpeg([
            "-i", path,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            out,
        ])
        return out

    def _shrink(self, path: str, info: dict, work_dir: str):
        """Re-encode to fit under Telegram's 50 MB limit using a target bitrate."""
        duration = _int(info.get("duration"))
        if not self.ffmpeg or not duration:
            return path
        target_bits = 45 * 1024 * 1024 * 8  # leave headroom
        video_kbps = max(int(target_bits / duration / 1000) - 128, 150)
        out = os.path.join(work_dir, "small.mp4")
        log.info("Shrinking %s to ~%d kbps to fit Telegram's limit", path, video_kbps)
        self._ffmpeg([
            "-i", path,
            "-vf", "scale=-2:'min(720,ih)'",
            "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{video_kbps}k",
            "-maxrate", f"{video_kbps}k", "-bufsize", f"{video_kbps * 2}k", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            out,
        ])
        return out

    def _ffmpeg(self, args: list[str]):
        result = subprocess.run(
            [self.ffmpeg, "-y", "-hide_banner", "-loglevel", "error", *args],
            capture_output=True, text=True, timeout=600,
        )
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg failed: {result.stderr.strip()[-500:]}")


def _int(value):
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return None


def _user_message_for(error: Exception | None) -> str:
    message = str(error or "").lower()
    if "available to everyone" in message or "certain audiences" in message:
        return "Instagram only shows this reel to logged-in users (age or audience restriction), so I can't get it."
    if "private" in message:
        return "That account is private, so I can't get the video."
    if any(m in message for m in ("rate", "login", "429", "401", "empty media response", "parse json")):
        return "Instagram is limiting me right now. Try again in a few minutes."
    if "not available" in message or "404" in message or "page not found" in message:
        return "That post isn't available (deleted, private or region-locked)."
    if "file is larger than max-filesize" in message:
        return "That video is too big for Telegram."
    return "Couldn't download that video. Try again in a minute."
