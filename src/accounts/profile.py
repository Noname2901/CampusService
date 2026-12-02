"""Профиль: никнейм (NFKC + casefold бірегейлігі) және аватар (тексеру, қайта кодтау, сақтау).

Аватар файлы сенімсіз дерек: Pillow арқылы ашылып, форматы мен өлшемі тексеріледі,
содан кейін 512 px WebP болып қайта салынады — EXIF/GPS және файл ішіндегі басқа деректер жойылады.
"""
import io
import re
import unicodedata
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage, storages
from django.utils.translation import gettext_lazy as _

NICKNAME_MIN = 3
NICKNAME_MAX = 32
# Қазақ және орыс әріптері, латын әріптері, 0–9 және «_».
KAZAKH = "ӘәҒғҚқҢңӨөҰұҮүҺһІі"
CYRILLIC = "А-Яа-яЁё" + KAZAKH
NICKNAME_RE = re.compile(rf"^[A-Za-z{CYRILLIC}0-9_]+$")
LATIN_RE = re.compile(r"[A-Za-z]")
CYRILLIC_RE = re.compile(rf"[{CYRILLIC}]")

AVATAR_MAX_BYTES = 5 * 1024 * 1024
AVATAR_MAX_SIDE = 4096  # бастапқы суреттің ең үлкен жағы, px
AVATAR_MIN_SIDE = 64
AVATAR_OUTPUT_SIDE = 512
AVATAR_FORMATS = {"JPEG", "PNG", "WEBP"}


def normalize_nickname(value):
    """Көрсетілетін никнейм: NFKC (мысалы, толық енді әріптер кәдімгіге айналады), шет бос орындарсыз."""
    return unicodedata.normalize("NFKC", value or "").strip()


def nickname_key(value):
    """Бірегейлік кілті: NFKC + casefold (+ қайта NFKC). Бос никнейм → None."""
    value = normalize_nickname(value)
    if not value:
        return None
    return unicodedata.normalize("NFKC", value.casefold())


def nickname_error(value):
    """Ереже бұзылса — қате мәтіні, әйтпесе None."""
    if not NICKNAME_MIN <= len(value) <= NICKNAME_MAX:
        return _("The nickname must be 3 to 32 characters long.")
    if not NICKNAME_RE.match(value):
        return _("Use only Kazakh, Russian or Latin letters, digits and the underscore.")
    if LATIN_RE.search(value) and CYRILLIC_RE.search(value):
        # Ұқсас әріптермен басқа біреудің атын жасыруға болмайды (мысалы, латын «a» және кирилл «а»).
        return _("Use either Latin or Cyrillic letters in one nickname, not both.")
    return None


# ---------- Аватар ----------


class AvatarStorage(Storage):
    """settings.STORAGES["avatars"]-ке әр шақыруда жүгінетін прокси.

    FileField storage-ты модель жүктелгенде бір рет есептейді; прокси баптау өзгерсе
    (тесттер, R2 қосылғанда) дұрыс сақтау орнын қолданады.
    """

    @property
    def target(self):
        return storages["avatars"]

    def _open(self, name, mode="rb"):
        return self.target.open(name, mode)

    def _save(self, name, content):
        return self.target.save(name, content)


for _method in (
    "delete", "exists", "url", "size", "path", "listdir", "generate_filename", "get_available_name",
    "get_alternative_name", "get_valid_name", "get_modified_time", "get_created_time", "get_accessed_time",
):
    setattr(AvatarStorage, _method, (lambda name: lambda self, *a, **kw: getattr(self.target, name)(*a, **kw))(_method))


_AVATAR_STORAGE = AvatarStorage()


def avatar_storage():
    """Жергілікті әзірлеу — файл жүйесі; Render — бөлек R2 bucket (settings.STORAGES["avatars"])."""
    return _AVATAR_STORAGE


def avatar_upload_to(instance, filename):
    return f"{instance.user_id}/{uuid.uuid4().hex}.webp"


def avatars_enabled():
    return settings.AVATARS_ENABLED


class AvatarError(ValueError):
    pass


def process_avatar(upload):
    """Жүктелген файлды тексеріп, 512 px WebP ContentFile қайтарады. Қате болса — AvatarError."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    # Декомпрессия бомбасынан қорғаныс: шектен үлкен суретті Pillow ашпайды.
    Image.MAX_IMAGE_PIXELS = AVATAR_MAX_SIDE * AVATAR_MAX_SIDE
    if upload.size > AVATAR_MAX_BYTES:
        raise AvatarError(_("The file is larger than 5 MB."))
    data = upload.read()
    if len(data) > AVATAR_MAX_BYTES:
        raise AvatarError(_("The file is larger than 5 MB."))
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format
            width, height = probe.size
            probe.verify()  # файл құрылымы бүтін бе
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise AvatarError(_("The file is not a JPEG, PNG or WebP image.")) from None
    if fmt not in AVATAR_FORMATS:
        raise AvatarError(_("The file is not a JPEG, PNG or WebP image."))
    if max(width, height) > AVATAR_MAX_SIDE:
        raise AvatarError(_("The image is too large: the longest side must be at most 4096 px."))
    if min(width, height) < AVATAR_MIN_SIDE:
        raise AvatarError(_("The image is too small: the shortest side must be at least 64 px."))
    try:
        with Image.open(io.BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image)
            image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB")
            image = ImageOps.fit(image, (AVATAR_OUTPUT_SIDE, AVATAR_OUTPUT_SIDE), Image.LANCZOS)
            out = io.BytesIO()
            image.save(out, "WEBP", quality=85, method=4)
    except (OSError, ValueError, Image.DecompressionBombError):
        raise AvatarError(_("The file is not a JPEG, PNG or WebP image.")) from None
    return ContentFile(out.getvalue())
