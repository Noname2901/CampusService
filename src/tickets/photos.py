"""CS-15: өтінімге бір фотосурет тіркеу.

Файл сенімсіз дерек: көлемі (≤ 5 MB) мен нақты форматы (JPEG/PNG) Pillow арқылы тексеріледі,
файл толық декодталады (бүлінген файл қабылданбайды), содан кейін қайта салынады:
EXIF/GPS және файл ішіндегі басқа деректер жойылады, ең үлкен жағы 2560 px-ке дейін кішірейтіледі.
Сақтау — жабық қойма (settings.STORAGES["ticket_photos"]); беру — тек tickets.views.photo арқылы.
"""
import io
import logging
import uuid

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.db import DatabaseError, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.profile import AvatarStorage

from .models import Status, Ticket

logger = logging.getLogger(__name__)

PHOTO_MAX_BYTES = 5 * 1024 * 1024
PHOTO_MAX_PIXELS = 50_000_000  # декомпрессия бомбасынан қорғаныс (~50 MP)
PHOTO_OUTPUT_SIDE = 2560
FORMATS = {"JPEG": ("image/jpeg", ".jpg"), "PNG": ("image/png", ".png")}
FORMATS_BY_TYPE = {content_type: extension for content_type, extension in FORMATS.values()}

TOO_LARGE = _("The photo is larger than 5 MB.")
NOT_IMAGE = _("The file is not a JPEG or PNG photo, or it is damaged.")
WRONG_FORMAT = _("Only JPEG and PNG photos are accepted.")
TOO_MANY_PIXELS = _("The photo resolution is too high (more than 50 megapixels).")
NOT_SAVED = _("The photo could not be saved. Try again later.")
CLOSED = _("A photo cannot be added to a closed request.")


class PhotoError(ValueError):
    pass


class TicketPhotoStorage(AvatarStorage):
    """settings.STORAGES["ticket_photos"]-ке әр шақыруда жүгінетін прокси (тесттер, R2)."""

    @property
    def target(self):
        return storages["ticket_photos"]


_STORAGE = TicketPhotoStorage()


def photo_storage():
    return _STORAGE


def photo_upload_to(instance, filename):
    extension = ".png" if filename.lower().endswith(".png") else ".jpg"
    return f"{instance.ticket_id}/{uuid.uuid4().hex}{extension}"


def photos_enabled():
    return settings.TICKET_PHOTOS_ENABLED


def can_attach(user, ticket):
    return photos_enabled() and user.is_authenticated and ticket.author_id == user.pk and ticket.status != Status.CLOSED


def get_photo(ticket):
    from .models import TicketPhoto

    return TicketPhoto.objects.filter(ticket=ticket).first()


def process_photo(upload):
    """(ContentFile, формат, ені, биіктігі) қайтарады. Қате болса — PhotoError."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    Image.MAX_IMAGE_PIXELS = PHOTO_MAX_PIXELS
    if upload.size > PHOTO_MAX_BYTES:
        raise PhotoError(TOO_LARGE)
    data = upload.read(PHOTO_MAX_BYTES + 1)
    if len(data) > PHOTO_MAX_BYTES:
        raise PhotoError(TOO_LARGE)
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format
            width, height = probe.size
            probe.verify()
    except Image.DecompressionBombError:
        raise PhotoError(TOO_MANY_PIXELS) from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise PhotoError(NOT_IMAGE) from None
    if fmt not in FORMATS:
        raise PhotoError(WRONG_FORMAT)
    if width * height > PHOTO_MAX_PIXELS:
        raise PhotoError(TOO_MANY_PIXELS)
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()  # үзілген (truncated) файлды толық оқу кезінде анықтайды
            image = ImageOps.exif_transpose(image)
            image.thumbnail((PHOTO_OUTPUT_SIDE, PHOTO_OUTPUT_SIDE), Image.LANCZOS)
            out = io.BytesIO()
            if fmt == "JPEG":
                image.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
            else:
                if image.mode not in ("RGB", "RGBA", "L", "LA"):
                    image = image.convert("RGBA")
                image.save(out, "PNG", optimize=True)
            width, height = image.size
    except Image.DecompressionBombError:
        raise PhotoError(TOO_MANY_PIXELS) from None
    except (OSError, SyntaxError, ValueError):
        raise PhotoError(NOT_IMAGE) from None
    return ContentFile(out.getvalue()), fmt, width, height


def _delete_quietly(name):
    try:
        photo_storage().delete(name)
    except Exception:  # noqa: BLE001 — ескі файлды жою сәтсіз болса, өтінім мен жаңа фото сақталады
        logger.warning("Ticket photo cleanup failed: %s", name)


def attach_photo(ticket, user, upload):
    """Автор өз өтініміне бір фото тіркейді (бар болса — ауыстырады).

    Қате болса, өтінім де, бұрын сақталған фото да өзгермейді.
    """
    from .models import TicketPhoto

    if ticket.author_id != user.pk:
        raise PermissionDenied
    if not photos_enabled():
        raise PermissionDenied
    if ticket.status == Status.CLOSED:
        raise PhotoError(CLOSED)
    content, fmt, width, height = process_photo(upload)
    content_type, extension = FORMATS[fmt]
    draft = TicketPhoto(ticket=ticket)
    try:
        name = photo_storage().save(photo_upload_to(draft, "photo" + extension), content)
    except Exception:  # noqa: BLE001 — R2/диск қатесі: пайдаланушыға түсінікті хабар
        logger.exception("Ticket photo upload failed for ticket %s", ticket.pk)
        raise PhotoError(NOT_SAVED) from None
    try:
        with transaction.atomic():
            # Файл жүктелген кезде өтінімді жауып үлгеруі мүмкін: мәртебені құлыпталған жаңа жазбадан қайта тексереміз.
            locked = Ticket.objects.select_for_update().only("status").get(pk=ticket.pk)
            if locked.status == Status.CLOSED:
                raise PhotoError(CLOSED)
            old = TicketPhoto.objects.filter(ticket=ticket).first()
            old_name = old.image.name if old else None
            TicketPhoto.objects.update_or_create(ticket=ticket, defaults={
                "image": name, "content_type": content_type, "width": width, "height": height,
                "size": content.size, "uploaded_by": user, "uploaded_at": timezone.now(),
            })
            if old_name:
                transaction.on_commit(lambda: _delete_quietly(old_name))
    except PhotoError:
        _delete_quietly(name)
        raise
    except DatabaseError:
        # Транзакция кері қайтарылды: бұрынғы фото жазбасы мен файлы орнында, жаңа файл жойылады.
        logger.exception("Ticket photo record failed for ticket %s", ticket.pk)
        _delete_quietly(name)
        raise PhotoError(NOT_SAVED) from None
    except BaseException:
        _delete_quietly(name)
        raise
    return get_photo(ticket)
