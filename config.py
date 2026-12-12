import json


class Config:
    def __init__(self, config_path):
        with open(config_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        self.bot_token = data["bot_token"]
        if not isinstance(self.bot_token, str) or not self.bot_token:
            raise Exception("Expecting a non-empty string as bot token in config file")

        # Accept 1 as well as 1.0 (json.load turns "1" into an int)
        self.cache_limit_gb = _number(data, "cache_limit_gb", required=True)

        # Optional settings, with defaults
        self.max_parallel_downloads = int(_number(data, "max_parallel_downloads", default=2))
        self.download_attempts = int(_number(data, "download_attempts", default=3))
        self.upload_timeout = float(_number(data, "upload_timeout_s", default=300))
        self.reply_on_errors = bool(data.get("reply_on_errors", True))
        # e.g. "socks5://127.0.0.1:1080" or "http://user:pass@host:port"
        self.telegram_proxy = data.get("telegram_proxy") or None
        self.instagram_proxy = data.get("instagram_proxy") or None

    def get_bot_token(self):
        return self.bot_token

    def get_cache_limit_gb(self):
        return self.cache_limit_gb

    def get_max_parallel_downloads(self):
        return max(1, self.max_parallel_downloads)

    def get_download_attempts(self):
        return max(1, self.download_attempts)

    def get_upload_timeout(self):
        return self.upload_timeout

    def get_reply_on_errors(self):
        return self.reply_on_errors

    def get_telegram_proxy(self):
        return self.telegram_proxy

    def get_instagram_proxy(self):
        return self.instagram_proxy


def _number(data, key, default=None, required=False):
    if key not in data:
        if required:
            raise Exception(f"Missing \"{key}\" in config file")
        return default
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise Exception(f"Expecting a positive number as \"{key}\" in config file")
    return float(value)
