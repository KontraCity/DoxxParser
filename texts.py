"""User-facing texts.

Messages are defined in English below. To add a language, add a _lang(...) block to
TRANSLATIONS with the 10 translations in the same order as ALL_TEXTS, keyed by the
language code Telegram reports (see language_stats.json). Unknown languages get English.
"""
import hashlib
import json
import logging
import os

log = logging.getLogger("texts")

# English texts (used as-is, and as the fallback for every language)
RESTRICTED = "Instagram only shows this reel to logged-in users (age or audience restriction), so I can't get it."
PRIVATE = "That account is private, so I can't get the video."
RATE_LIMITED = "Instagram is limiting me right now. Try again in a few minutes."
UNAVAILABLE = "That post isn't available (deleted, private or region-locked)."
NO_VIDEO = "There's no video in that post."
TOO_BIG_50MB = "That video is too big for Telegram (over 50 MB)."
TOO_BIG = "That video is too big for Telegram."
DOWNLOAD_FAILED = "Couldn't download that video. Try again in a minute."
UPLOAD_FAILED = "Telegram didn't accept the upload. Try again in a minute."
UNEXPECTED = "Something went wrong. Try again in a minute."

ALL_TEXTS = (RESTRICTED, PRIVATE, RATE_LIMITED, UNAVAILABLE, NO_VIDEO,
             TOO_BIG_50MB, TOO_BIG, DOWNLOAD_FAILED, UPLOAD_FAILED, UNEXPECTED)


def _lang(*translated):
    return dict(zip(ALL_TEXTS, translated, strict=True))


# Keyed by Telegram language_code (main part only: "pt-br" -> "pt").
TRANSLATIONS: dict[str, dict[str, str]] = {
    "ru": _lang(
        "Instagram показывает этот рилс только авторизованным пользователям (ограничение по возрасту или аудитории), поэтому я не могу его скачать.",
        "Это закрытый аккаунт, поэтому я не могу скачать видео.",
        "Instagram сейчас меня ограничивает. Попробуйте через несколько минут.",
        "Этот пост недоступен (удалён, скрыт или заблокирован в регионе).",
        "В этом посте нет видео.",
        "Это видео слишком большое для Telegram (больше 50 МБ).",
        "Это видео слишком большое для Telegram.",
        "Не удалось скачать видео. Попробуйте через минуту.",
        "Telegram не принял загрузку. Попробуйте через минуту.",
        "Что-то пошло не так. Попробуйте через минуту.",
    ),
    "uk": _lang(
        "Instagram показує цей рілс лише авторизованим користувачам (обмеження за віком або аудиторією), тому я не можу його завантажити.",
        "Це закритий акаунт, тому я не можу завантажити відео.",
        "Instagram зараз мене обмежує. Спробуйте за кілька хвилин.",
        "Цей допис недоступний (видалений, прихований або заблокований у регіоні).",
        "У цьому дописі немає відео.",
        "Це відео завелике для Telegram (понад 50 МБ).",
        "Це відео завелике для Telegram.",
        "Не вдалося завантажити відео. Спробуйте за хвилину.",
        "Telegram не прийняв завантаження. Спробуйте за хвилину.",
        "Щось пішло не так. Спробуйте за хвилину.",
    ),
    "es": _lang(
        "Instagram solo muestra este reel a usuarios con sesión iniciada (restricción de edad o de audiencia), así que no puedo descargarlo.",
        "Esa cuenta es privada, así que no puedo descargar el vídeo.",
        "Instagram me está limitando ahora mismo. Inténtalo de nuevo en unos minutos.",
        "Esa publicación no está disponible (eliminada, privada o bloqueada en tu región).",
        "No hay ningún vídeo en esa publicación.",
        "Ese vídeo es demasiado grande para Telegram (más de 50 MB).",
        "Ese vídeo es demasiado grande para Telegram.",
        "No pude descargar ese vídeo. Inténtalo de nuevo en un minuto.",
        "Telegram no aceptó la subida. Inténtalo de nuevo en un minuto.",
        "Algo salió mal. Inténtalo de nuevo en un minuto.",
    ),
    "pt": _lang(
        "O Instagram só mostra este reel para usuários conectados (restrição de idade ou de público), então não consigo baixá-lo.",
        "Essa conta é privada, então não consigo baixar o vídeo.",
        "O Instagram está me limitando agora. Tente novamente em alguns minutos.",
        "Essa publicação não está disponível (excluída, privada ou bloqueada na região).",
        "Não há vídeo nessa publicação.",
        "Esse vídeo é grande demais para o Telegram (mais de 50 MB).",
        "Esse vídeo é grande demais para o Telegram.",
        "Não consegui baixar esse vídeo. Tente novamente em um minuto.",
        "O Telegram não aceitou o envio. Tente novamente em um minuto.",
        "Algo deu errado. Tente novamente em um minuto.",
    ),
    "de": _lang(
        "Instagram zeigt dieses Reel nur angemeldeten Nutzern (Alters- oder Zielgruppenbeschränkung), daher kann ich es nicht laden.",
        "Dieses Konto ist privat, daher kann ich das Video nicht laden.",
        "Instagram bremst mich gerade aus. Versuch es in ein paar Minuten noch einmal.",
        "Dieser Beitrag ist nicht verfügbar (gelöscht, privat oder in der Region gesperrt).",
        "In diesem Beitrag gibt es kein Video.",
        "Dieses Video ist zu groß für Telegram (über 50 MB).",
        "Dieses Video ist zu groß für Telegram.",
        "Das Video konnte nicht geladen werden. Versuch es in einer Minute noch einmal.",
        "Telegram hat den Upload nicht angenommen. Versuch es in einer Minute noch einmal.",
        "Etwas ist schiefgelaufen. Versuch es in einer Minute noch einmal.",
    ),
    "fr": _lang(
        "Instagram ne montre ce reel qu'aux utilisateurs connectés (restriction d'âge ou d'audience), je ne peux donc pas le récupérer.",
        "Ce compte est privé, je ne peux donc pas récupérer la vidéo.",
        "Instagram me limite en ce moment. Réessaie dans quelques minutes.",
        "Cette publication n'est pas disponible (supprimée, privée ou bloquée dans la région).",
        "Il n'y a pas de vidéo dans cette publication.",
        "Cette vidéo est trop lourde pour Telegram (plus de 50 Mo).",
        "Cette vidéo est trop lourde pour Telegram.",
        "Impossible de télécharger cette vidéo. Réessaie dans une minute.",
        "Telegram n'a pas accepté l'envoi. Réessaie dans une minute.",
        "Une erreur s'est produite. Réessaie dans une minute.",
    ),
    "it": _lang(
        "Instagram mostra questo reel solo agli utenti che hanno effettuato l'accesso (limite di età o di pubblico), quindi non posso scaricarlo.",
        "Questo account è privato, quindi non posso scaricare il video.",
        "Instagram mi sta limitando in questo momento. Riprova tra qualche minuto.",
        "Questo post non è disponibile (eliminato, privato o bloccato nella regione).",
        "In questo post non c'è nessun video.",
        "Questo video è troppo grande per Telegram (oltre 50 MB).",
        "Questo video è troppo grande per Telegram.",
        "Non sono riuscito a scaricare questo video. Riprova tra un minuto.",
        "Telegram non ha accettato il caricamento. Riprova tra un minuto.",
        "Qualcosa è andato storto. Riprova tra un minuto.",
    ),
    "tr": _lang(
        "Instagram bu reels videosunu yalnızca giriş yapmış kullanıcılara gösteriyor (yaş veya kitle kısıtlaması), bu yüzden indiremiyorum.",
        "Bu hesap gizli, bu yüzden videoyu indiremiyorum.",
        "Instagram şu anda beni sınırlıyor. Birkaç dakika sonra tekrar dene.",
        "Bu gönderi kullanılamıyor (silinmiş, gizli veya bölgede engellenmiş).",
        "Bu gönderide video yok.",
        "Bu video Telegram için çok büyük (50 MB'tan fazla).",
        "Bu video Telegram için çok büyük.",
        "Bu video indirilemedi. Bir dakika sonra tekrar dene.",
        "Telegram yüklemeyi kabul etmedi. Bir dakika sonra tekrar dene.",
        "Bir şeyler ters gitti. Bir dakika sonra tekrar dene.",
    ),
    "pl": _lang(
        "Instagram pokazuje tę rolkę tylko zalogowanym użytkownikom (ograniczenie wiekowe lub odbiorców), więc nie mogę jej pobrać.",
        "To konto jest prywatne, więc nie mogę pobrać filmu.",
        "Instagram mnie teraz ogranicza. Spróbuj ponownie za kilka minut.",
        "Ten post jest niedostępny (usunięty, prywatny lub zablokowany w regionie).",
        "W tym poście nie ma filmu.",
        "Ten film jest za duży dla Telegrama (ponad 50 MB).",
        "Ten film jest za duży dla Telegrama.",
        "Nie udało się pobrać tego filmu. Spróbuj ponownie za minutę.",
        "Telegram nie przyjął przesyłanego pliku. Spróbuj ponownie za minutę.",
        "Coś poszło nie tak. Spróbuj ponownie za minutę.",
    ),
    "id": _lang(
        "Instagram hanya menampilkan reel ini untuk pengguna yang sudah login (pembatasan usia atau audiens), jadi saya tidak bisa mengambilnya.",
        "Akun itu privat, jadi saya tidak bisa mengambil videonya.",
        "Instagram sedang membatasi saya. Coba lagi dalam beberapa menit.",
        "Postingan itu tidak tersedia (dihapus, privat, atau diblokir di wilayah ini).",
        "Tidak ada video di postingan itu.",
        "Video itu terlalu besar untuk Telegram (lebih dari 50 MB).",
        "Video itu terlalu besar untuk Telegram.",
        "Gagal mengunduh video itu. Coba lagi dalam satu menit.",
        "Telegram tidak menerima unggahan. Coba lagi dalam satu menit.",
        "Terjadi kesalahan. Coba lagi dalam satu menit.",
    ),
    "ar": _lang(
        "يعرض إنستغرام هذا الريل للمستخدمين المسجّلين فقط (تقييد حسب العمر أو الجمهور)، لذا لا يمكنني تنزيله.",
        "هذا الحساب خاص، لذا لا يمكنني تنزيل الفيديو.",
        "إنستغرام يقيّدني حاليًا. حاول مرة أخرى بعد بضع دقائق.",
        "هذا المنشور غير متاح (محذوف أو خاص أو محجوب في المنطقة).",
        "لا يوجد فيديو في هذا المنشور.",
        "هذا الفيديو كبير جدًا بالنسبة لتيليغرام (أكثر من 50 ميغابايت).",
        "هذا الفيديو كبير جدًا بالنسبة لتيليغرام.",
        "تعذّر تنزيل هذا الفيديو. حاول مرة أخرى بعد دقيقة.",
        "لم يقبل تيليغرام الرفع. حاول مرة أخرى بعد دقيقة.",
        "حدث خطأ ما. حاول مرة أخرى بعد دقيقة.",
    ),
    "fa": _lang(
        "اینستاگرام این ریلز را فقط به کاربرانی که وارد حساب شده‌اند نشان می‌دهد (محدودیت سنی یا مخاطب)، برای همین نمی‌توانم آن را دانلود کنم.",
        "این حساب خصوصی است، برای همین نمی‌توانم ویدیو را دانلود کنم.",
        "اینستاگرام فعلاً من را محدود کرده است. چند دقیقه دیگر دوباره امتحان کنید.",
        "این پست در دسترس نیست (حذف شده، خصوصی یا در این منطقه مسدود است).",
        "این پست ویدیویی ندارد.",
        "این ویدیو برای تلگرام خیلی بزرگ است (بیش از ۵۰ مگابایت).",
        "این ویدیو برای تلگرام خیلی بزرگ است.",
        "دانلود این ویدیو انجام نشد. یک دقیقه دیگر دوباره امتحان کنید.",
        "تلگرام آپلود را نپذیرفت. یک دقیقه دیگر دوباره امتحان کنید.",
        "مشکلی پیش آمد. یک دقیقه دیگر دوباره امتحان کنید.",
    ),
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
