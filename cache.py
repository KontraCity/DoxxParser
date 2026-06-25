import os
import sys
import re
import time

import yt_dlp

from config import Config


def extract_media_id(url: str):
    matches = re.search(r"instagram\.com/reels?/([A-Za-z0-9_\-]+)", url)
    return str(matches[1]) if matches else None


def get_file_creation_time(file_path: str):
    if not os.path.isfile(file_path):
        return None
    try:
        return os.stat(file_path).st_birthtime
    except AttributeError:
        return os.path.getctime(file_path)


class InstagramCache:
    def __init__(self, cache_path: str, cookies_path: str, config: Config):
        self.cache_path = cache_path
        self.cookies_path = cookies_path
        self.cache_limit = int(config.get_cache_limit_gb() * (1024 ** 3))
        self._init_filesystem()

    def _init_filesystem(self):
        os.makedirs(self.cache_path, exist_ok=True)
        if not os.path.isfile(self.cookies_path):
            self.cookies_path = None

    def _check_and_clear_cache(self):
        files = []
        for file in os.listdir(self.cache_path):
            file_path = os.path.join(self.cache_path, file)
            if os.path.isfile(file_path):
                files.append({
                    "file_path": file_path,
                    "file_size": os.path.getsize(file_path),
                    "creation_time": get_file_creation_time(file_path)
                })

        total_size = sum([file["file_size"] for file in files])
        if total_size < self.cache_limit:
            return

        # Delete the oldest files until total size is less than max size
        files.sort(key=lambda x: x["creation_time"])
        files_deleted = 0
        size_freed = 0
        for file in files:
            os.remove(file["file_path"])
            files_deleted += 1
            size_freed += file["file_size"]

            total_size -= file["file_size"]
            if total_size < self.cache_limit:
                break

        size_freed_kb = size_freed / 1024
        print(f"Freed {size_freed_kb:.1f} KB by deleting {files_deleted} file(s)")

    def get_media_path(self, url: str):
        media_id = extract_media_id(url)
        if media_id is None:
            return None

        media_path = f"{self.cache_path}/{media_id}.mp4"
        if os.path.isfile(media_path):
            return media_path
        media_filename = os.path.basename(media_path)
        self._check_and_clear_cache()

        ydl_opts = {
            "quiet": False,
            "outtmpl": media_path,
            "format": (
                "bv[vcodec^=avc][height<=480]+ba[ext=m4a]"  # Priority 1: H.264 video under 480p (Best for speed/compatibility)
                " / bv[vcodec^=avc]+ba[ext=m4a]"            # Priority 2: Any H.264 video (If low res isn't available)
                " / b[ext=mp4]"                             # Priority 3: Fallback to best MP4 container (Might be H.264, might be others)
                " / best"                                   # Last Resort: Download whatever is best
            ),
            "merge_output_format": "mp4",                   # Mandate standard container wrapping
            "recode_video": "mp4",                          # Strict safety-net conversion for VP9 streams
            "postprocessor_args": {
                "VideoConvertor": [
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "26",
                    "-c:a", "copy"
                ]
            }
        }
        if self.cookies_path is not None:
            ydl_opts["cookiefile"] = self.cookies_path

        try:
            start = time.time()
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            elapsed = time.time() - start

            print(f"Media \"{media_filename}\" downloaded to cache in {elapsed:.1f}s")
            return media_path
        except Exception as error:
            print(f"An error occurred while trying to download media: {error}", sys.stderr)
            return None
