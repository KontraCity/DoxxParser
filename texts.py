"""User-facing texts.

Every message is written in English in the code. To add a language, add a block to
TRANSLATIONS keyed by the language code Telegram reports (see language_stats.json),
mapping each English text to its translation. Anything missing falls back to English.
"""
import hashlib
import json
import logging
import os

log = logging.getLogger("texts")

TRANSLATIONS: dict[str, dict[str, str]] = {
    # "xx": {
    #     "Couldn't download that video. Try again in a minute.": "...",
    # },
}


def normalize_language(language_code: str | None) -> str:
    """'pt-br' -> 'pt', None/'' -> 'unknown'."""
    if not language_code:
        return "unknown"
    return language_code.split("-")[0].lower()


def translate(text: str, language_code: str | None) -> str:
    return TRANSLATIONS.get(normalize_language(language_code), {}).get(text, text)


class LanguageStats:
    """Counts unique users per Telegram language code, persisted across restarts.
    User ids are stored only as short hashes."""

    def __init__(self, path: str = "language_stats.json"):
        self.path = path
        self._users: dict[str, set[str]] = {}
        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)
            self._users = {lang: set(entry.get("users", [])) for lang, entry in data.items()}
        except FileNotFoundError:
            pass
        except Exception as error:
            log.warning("language_stats.json unreadable (%s), starting fresh", error)

    def record(self, user_id: int, language_code: str | None):
        lang = normalize_language(language_code)
        user_hash = hashlib.sha256(str(user_id).encode()).hexdigest()[:12]
        users = self._users.setdefault(lang, set())
        if user_hash in users:
            return
        users.add(user_hash)
        log.info("New user with language %r (%s now has %d user(s))", lang, lang, len(users))
        self._save()

    def _save(self):
        data = {
            lang: {"user_count": len(users), "users": sorted(users)}
            for lang, users in sorted(self._users.items(), key=lambda item: -len(item[1]))
        }
        tmp = self.path + ".new"
        try:
            with open(tmp, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
            os.replace(tmp, self.path)
        except OSError as error:
            log.warning("Couldn't save language stats: %s", error)
