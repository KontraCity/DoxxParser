import json


class Config:
    def __init__(self, config_path):
        with open(config_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        self.bot_token = data["bot_token"]
        if not isinstance(self.bot_token, str):
            raise Exception("Expecting a string as bot token in config file")

        self.allowed_chats = data["allowed_chats"]
        if not isinstance(self.allowed_chats, list) or not all(isinstance(chat_id, int) for chat_id in self.allowed_chats):
            raise Exception("Expecting a list of integers as allowed chats in config file")

        self.cache_limit_gb = data["cache_limit_gb"]
        if not isinstance(self.cache_limit_gb, int):
            raise Exception("Expecting an integer as cache limit in config file")

    def get_bot_token(self):
        return self.bot_token

    def get_allowed_chats(self):
        return self.allowed_chats

    def get_cache_limit_gb(self):
        return self.cache_limit_gb
