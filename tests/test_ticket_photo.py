"""CS-15 (#27): өтінімге бір фотосурет тіркеу.

JPEG/PNG, ≤ 5 MB; серверде нақты формат пен бүтіндік тексеріледі; фото тек өтінімді көре
алатындарға беріледі; қате кезінде өтінім мен бұрынғы фото өзгермейді.
"""
import io
import os
import shutil
import tempfile
from unittest import mock

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Role
from campus.models import IssueCategory, Room
from tickets import photos, services
from tickets.models import Status, Ticket, TicketPhoto

from .helpers import make_user

LIMIT = 5 * 1024 * 1024


def image_bytes(fmt="JPEG", size=(640, 480), color=(31, 79, 216), mode="RGB", **save):
    buffer = io.BytesIO()
    Image.new(mode, size, color).save(buffer, fmt, **save)
    return buffer.getvalue()


def upload(name, data, content_type="image/jpeg"):
    return SimpleUploadedFile(name, data, content_type=content_type)


class PhotoTestCase(TestCase):
    def setUp(self):
        # Әр тестке бөлек уақытша қойма: файлдар тесттер арасында араласпайды.
        self.media = tempfile.mkdtemp(prefix="campus-test-photos-")
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        storage = {"BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {"location": self.media}}
        overrides = override_settings(STORAGES={**settings.STORAGES, "ticket_photos": storage}, TICKET_PHOTOS_ENABLED=True)
        overrides.enable()
        self.addCleanup(overrides.disable)
        self.author = make_user(Role.STUDENT, email="author@nur.example")
        self.other = make_user(Role.STUDENT, email="other@nur.example")
        self.it = make_user(Role.IT_SPECIALIST, email="it@nur.example")
        self.admin = make_user(Role.ADMIN, email="admin@nur.example")
        room = Room.objects.get(building__code="C", number="101")
        category = IssueCategory.objects.get(code="computer")
        self.ticket = services.create_ticket(self.author, room, category, "PC-07 экраны жыпылықтайды")
        self.client.force_login(self.author)

    def post(self, file, user=None, lang=None):
        if user:
            self.client.force_login(user)
        if lang:
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("ticket_photo_upload", args=[self.ticket.pk]), {"photo": file})

    def photo_url(self):
        return reverse("ticket_photo", args=[self.ticket.pk])

    def stored_files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.media) for d, _, fs in os.walk(self.media) for f in fs)

    def snapshot(self):
        self.ticket.refresh_from_db()
        return (self.ticket.status, self.ticket.description, self.ticket.assignee_id, self.ticket.updated_at)


class AttachTests(PhotoTestCase):
    def test_jpeg_is_attached_and_shown_on_the_card(self):
        response = self.post(upload("defect.jpg", image_bytes("JPEG")))
        self.assertRedirects(response, reverse("ticket_detail", args=[self.ticket.pk]) + "#photo",
                             fetch_redirect_response=False)
        photo = TicketPhoto.objects.get(ticket=self.ticket)
        self.assertEqual((photo.content_type, photo.width, photo.height), ("image/jpeg", 640, 480))
        self.assertRegex(photo.image.name, rf"^{self.ticket.pk}/[0-9a-f]{{32}}\.jpg$")
        card = self.client.get(reverse("ticket_detail", args=[self.ticket.pk]))
        self.assertContains(card, self.photo_url())
        self.assertNotContains(card, photo.image.name)  # қоймадағы жолы бетке шықпайды
        served = self.client.get(self.photo_url())
        self.assertEqual((served.status_code, served["Content-Type"]), (200, "image/jpeg"))
        self.assertEqual(served["X-Content-Type-Options"], "nosniff")
        self.assertIn("private", served["Cache-Control"])
        with Image.open(io.BytesIO(b"".join(served.streaming_content))) as image:
            self.assertEqual(image.format, "JPEG")

    def test_png_is_attached(self):
        self.post(upload("defect.png", image_bytes("PNG", mode="RGBA", color=(10, 200, 90, 128)), "image/png"))
        photo = TicketPhoto.objects.get(ticket=self.ticket)
        self.assertEqual(photo.content_type, "image/png")
        self.assertTrue(photo.image.name.endswith(".png"))
        served = self.client.get(self.photo_url())
        self.assertEqual(served["Content-Type"], "image/png")
        with Image.open(io.BytesIO(b"".join(served.streaming_content))) as image:
            self.assertEqual((image.format, image.mode), ("PNG", "RGBA"))

    def test_exif_and_gps_are_removed(self):
        exif = Image.Exif()
        exif[0x010F] = "PhoneMaker"
        exif[0x8825] = {1: "N", 2: (43.0, 15.0, 0.0)}  # GPS
        data = image_bytes("JPEG", exif=exif.tobytes())
        with Image.open(io.BytesIO(data)) as source:
            self.assertTrue(source.getexif())
        self.post(upload("gps.jpg", data))
        served = b"".join(self.client.get(self.photo_url()).streaming_content)
        with Image.open(io.BytesIO(served)) as image:
            self.assertFalse(image.getexif())

    def test_big_photo_is_downscaled(self):
        self.post(upload("big.jpg", image_bytes("JPEG", size=(4000, 3000))))
        photo = TicketPhoto.objects.get(ticket=self.ticket)
        self.assertEqual((photo.width, photo.height), (2560, 1920))

    def test_new_photo_replaces_old_and_old_file_is_deleted(self):
        self.post(upload("one.jpg", image_bytes("JPEG")))
        first = TicketPhoto.objects.get(ticket=self.ticket).image.name
        self.post(upload("two.png", image_bytes("PNG"), "image/png"))
        second = TicketPhoto.objects.get(ticket=self.ticket).image.name
        self.assertNotEqual(first, second)
        self.assertEqual(TicketPhoto.objects.filter(ticket=self.ticket).count(), 1)
        self.assertEqual(self.stored_files(), [second])

    def test_staff_see_photo_but_cannot_attach(self):
        self.post(upload("defect.jpg", image_bytes("JPEG")))
        for user in (self.it, self.admin):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                card = self.client.get(reverse("ticket_detail", args=[self.ticket.pk]))
                self.assertContains(card, self.photo_url())
                self.assertNotContains(card, reverse("ticket_photo_upload", args=[self.ticket.pk]))
                self.assertEqual(self.client.get(self.photo_url()).status_code, 200)


class SizeAndFormatTests(PhotoTestCase):
    def assert_rejected(self, file, message):
        before = self.snapshot()
        response = self.post(file)
        self.assertEqual(response.status_code, 400)
        self.assertIn(str(message), response.context["photo_form"].errors["photo"])
        self.assertFalse(TicketPhoto.objects.filter(ticket=self.ticket).exists())
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.stored_files(), [])
        return response

    def test_limit_5_mb(self):
        # Нақты PNG (кездейсоқ пиксельдер), 5 MB-тан сәл кіші — қабылданады.
        side = 1290
        raw = Image.frombytes("RGB", (side, side), os.urandom(side * side * 3))
        buffer = io.BytesIO()
        raw.save(buffer, "PNG", compress_level=0)
        data = buffer.getvalue()
        self.assertLess(len(data), LIMIT)
        self.assertGreater(len(data), LIMIT - 300 * 1024)
        self.assertEqual(self.post(upload("almost5mb.png", data, "image/png")).status_code, 302)

    def test_over_5_mb_is_rejected(self):
        # Жарамды JPEG + соңына байттар: көлемі 5 MB + 1 байт.
        data = image_bytes("JPEG")
        data += b"\0" * (LIMIT + 1 - len(data))
        self.assert_rejected(upload("big.jpg", data), photos.TOO_LARGE)

    def test_fake_extension(self):
        cases = [
            (upload("defect.jpg", image_bytes("GIF"), "image/jpeg"), photos.WRONG_FORMAT),
            (upload("defect.png", image_bytes("WEBP"), "image/png"), photos.WRONG_FORMAT),
            (upload("defect.jpg", image_bytes("BMP"), "image/jpeg"), photos.WRONG_FORMAT),
            (upload("defect.png", b"<?php echo 'hi'; ?>" * 50, "image/png"), photos.NOT_IMAGE),
            (upload("defect.jpg", b"%PDF-1.4\n" + b"x" * 500, "image/jpeg"), photos.NOT_IMAGE),
        ]
        for file, message in cases:
            with self.subTest(name=file.name, head=file.read(8)):
                file.seek(0)
                self.assert_rejected(file, message)

    def test_damaged_photos(self):
        jpeg = image_bytes("JPEG", size=(800, 600))
        png = image_bytes("PNG", size=(300, 300))
        broken_png = bytearray(png)
        broken_png[60:120] = b"\xff" * 60  # IDAT ішіндегі деректер бүлінген
        cases = {
            "truncated.jpg": jpeg[: len(jpeg) // 2],
            "header-only.jpg": jpeg[:20],
            "truncated.png": png[: len(png) - 40],
            "broken.png": bytes(broken_png),
        }
        for name, data in cases.items():
            with self.subTest(name=name):
                self.assert_rejected(upload(name, data), photos.NOT_IMAGE)

    def test_too_many_pixels(self):
        data = image_bytes("PNG", size=(8000, 7000), mode="L", color=0)
        self.assert_rejected(upload("huge.png", data, "image/png"), photos.TOO_MANY_PIXELS)

    def test_empty_or_missing_file(self):
        response = self.post(upload("empty.jpg", b""))
        self.assertEqual(response.status_code, 400)
        response = self.client.post(reverse("ticket_photo_upload", args=[self.ticket.pk]), {})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(TicketPhoto.objects.exists())


class FailureKeepsDataTests(PhotoTestCase):
    def setUp(self):
        super().setUp()
        self.post(upload("good.jpg", image_bytes("JPEG")))
        self.saved = TicketPhoto.objects.get(ticket=self.ticket)
        self.saved_bytes = b"".join(self.client.get(self.photo_url()).streaming_content)

    def assert_unchanged(self, before):
        photo = TicketPhoto.objects.get(ticket=self.ticket)
        self.assertEqual((photo.pk, photo.image.name, photo.uploaded_at), (self.saved.pk, self.saved.image.name, self.saved.uploaded_at))
        self.assertEqual(b"".join(self.client.get(self.photo_url()).streaming_content), self.saved_bytes)
        self.assertEqual(self.stored_files(), [self.saved.image.name])
        self.assertEqual(self.snapshot(), before)

    def test_invalid_file_keeps_request_and_current_photo(self):
        before = self.snapshot()
        response = self.post(upload("bad.jpg", b"not an image"))
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, self.photo_url(), status_code=400)  # бұрынғы фото карточкада
        self.assert_unchanged(before)

    def test_storage_failure_keeps_request_and_current_photo(self):
        before = self.snapshot()
        with mock.patch.object(photos.TicketPhotoStorage, "_save", side_effect=OSError("R2 is down")):
            response = self.post(upload("good2.jpg", image_bytes("JPEG", color=(200, 10, 10))))
        self.assertEqual(response.status_code, 400)
        self.assertIn(str(photos.NOT_SAVED), response.context["photo_form"].errors["photo"])
        self.assert_unchanged(before)

    def test_database_failure_shows_error_on_card(self):
        before = self.snapshot()
        for lang, summary, error in (
            ("kk", "Фотосурет тіркелмеді. Өтінім мен бұрынғы фотосурет өзгерген жоқ.",
             "Фотосуретті сақтау мүмкін болмады. Кейінірек қайталап көріңіз."),
            ("ru", "Фото не прикреплено. Заявка и текущее фото не изменились.", "Не удалось сохранить фото. Попробуйте позже."),
            ("en", "The photo was not attached. The request and the current photo have not changed.",
             "The photo could not be saved. Try again later."),
        ):
            with self.subTest(lang=lang):
                with mock.patch.object(TicketPhoto.objects, "update_or_create", side_effect=DatabaseError("db")):
                    response = self.post(upload("new.jpg", image_bytes("JPEG", color=(200, 10, 10))), lang=lang)
                self.assertEqual(response.status_code, 400)
                self.assertTemplateUsed(response, "tickets/detail.html")
                self.assertContains(response, summary, status_code=400)
                self.assertContains(response, error, status_code=400)
                self.assertContains(response, self.photo_url(), status_code=400)  # бұрынғы фото карточкада
                self.assert_unchanged(before)  # жаңа файл қоймадан жойылды

    def test_request_closed_during_upload_is_rejected(self):
        """Мәртебе файлды өңдеу кезінде өзгерді: құлыптан кейінгі тексеру жүктеуді тоқтатады."""
        before = self.snapshot()
        process = photos.process_photo

        def close_meanwhile(file):
            result = process(file)
            Ticket.objects.filter(pk=self.ticket.pk).update(status=Status.CLOSED)
            return result

        with mock.patch.object(photos, "process_photo", side_effect=close_meanwhile):
            response = self.post(upload("late.jpg", image_bytes("JPEG", color=(200, 10, 10))))
        self.assertEqual(response.status_code, 400)
        self.assertIn(str(photos.CLOSED), response.context["photo_form"].errors["photo"])
        self.assertNotContains(response, f'action="{reverse("ticket_photo_upload", args=[self.ticket.pk])}"', status_code=400)
        self.assertEqual(self.snapshot(), (Status.CLOSED,) + before[1:])
        photo = TicketPhoto.objects.get(ticket=self.ticket)
        self.assertEqual((photo.pk, photo.image.name), (self.saved.pk, self.saved.image.name))
        self.assertEqual(self.stored_files(), [self.saved.image.name])  # жаңа файл жойылды

    def test_errors_in_three_languages(self):
        for lang, summary, error in (
            ("kk", "Фотосурет тіркелмеді. Өтінім мен бұрынғы фотосурет өзгерген жоқ.", "Тек JPEG және PNG фотосуреттері қабылданады."),
            ("ru", "Фото не прикреплено. Заявка и текущее фото не изменились.", "Принимаются только фото JPEG и PNG."),
            ("en", "The photo was not attached. The request and the current photo have not changed.", "Only JPEG and PNG photos are accepted."),
        ):
            with self.subTest(lang=lang):
                response = self.post(upload("fake.jpg", image_bytes("GIF")), lang=lang)
                self.assertContains(response, summary, status_code=400)
                self.assertContains(response, error, status_code=400)
        for lang, label in (("kk", "Фотосуретті ауыстыру"), ("ru", "Заменить фото"), ("en", "Replace the photo")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                self.assertContains(self.client.get(reverse("ticket_detail", args=[self.ticket.pk])), label)

    def test_closed_request_keeps_photo_and_rejects_new_one(self):
        Ticket.objects.filter(pk=self.ticket.pk).update(status=Status.CLOSED)
        before = self.snapshot()
        self.assertNotContains(self.client.get(reverse("ticket_detail", args=[self.ticket.pk])),
                               reverse("ticket_photo_upload", args=[self.ticket.pk]))
        response = self.post(upload("late.jpg", image_bytes("JPEG")))
        self.assertEqual(response.status_code, 400)
        self.assertIn(str(photos.CLOSED), response.context["photo_form"].errors["photo"])
        self.assert_unchanged(before)


class AccessTests(PhotoTestCase):
    def test_cannot_attach_to_someone_elses_request(self):
        before = self.snapshot()
        for user in (self.other, self.it, self.admin):
            with self.subTest(user=user.email):
                response = self.post(upload("x.jpg", image_bytes("JPEG")), user=user)
                self.assertEqual(response.status_code, 403)
        self.assertFalse(TicketPhoto.objects.exists())
        self.assertEqual(self.stored_files(), [])
        self.assertEqual(self.snapshot(), before)

    def test_guest_cannot_attach(self):
        self.client.logout()
        response = self.client.post(reverse("ticket_photo_upload", args=[self.ticket.pk]),
                                    {"photo": upload("x.jpg", image_bytes("JPEG"))})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])
        self.assertFalse(TicketPhoto.objects.exists())

    def test_someone_elses_photo_by_url(self):
        self.post(upload("defect.jpg", image_bytes("JPEG")))
        url = self.photo_url()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(url + "?v=1").status_code, 403)
        self.assertEqual(self.client.head(url).status_code, 403)
        self.assertEqual(self.client.get(reverse("ticket_detail", args=[self.ticket.pk])).status_code, 403)
        self.client.logout()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_no_public_media_url(self):
        self.post(upload("defect.jpg", image_bytes("JPEG")))
        name = TicketPhoto.objects.get(ticket=self.ticket).image.name
        self.client.logout()
        for path in (f"/media/ticket-photos/{name}", f"/media/{name}", f"/ticket-photos/{name}"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_missing_photo_is_404(self):
        self.assertEqual(self.client.get(self.photo_url()).status_code, 404)

    def test_upload_only_by_post(self):
        self.assertEqual(self.client.get(reverse("ticket_photo_upload", args=[self.ticket.pk])).status_code, 405)

    @override_settings(TICKET_PHOTOS_ENABLED=False)
    def test_disabled_without_storage(self):
        card = self.client.get(reverse("ticket_detail", args=[self.ticket.pk]))
        self.assertNotContains(card, reverse("ticket_photo_upload", args=[self.ticket.pk]))
        self.assertEqual(self.post(upload("x.jpg", image_bytes("JPEG"))).status_code, 403)


try:
    from moto.server import ThreadedMotoServer
except ImportError:  # production образында moto жоқ; CI «Django тесттері» қадамында орындалады
    ThreadedMotoServer = None


import unittest  # noqa: E402


@unittest.skipIf(ThreadedMotoServer is None, "moto орнатылмаған (production образы)")
class PhotoOnS3Tests(TestCase):
    """R2 сияқты S3-үйлесімді қойма: аватарлармен бір bucket, бөлек префикс; файл тек Django арқылы."""

    BUCKET = "campusservice-avatars"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import logging

        from .test_release_paths import free_port

        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        cls.port = free_port()
        cls.moto = ThreadedMotoServer(ip_address="127.0.0.1", port=cls.port, verbose=False)
        cls.moto.start()

    @classmethod
    def tearDownClass(cls):
        cls.moto.stop()
        super().tearDownClass()

    def setUp(self):
        import boto3

        endpoint = f"http://127.0.0.1:{self.port}"
        self.s3 = boto3.client("s3", endpoint_url=endpoint, aws_access_key_id="test",
                               aws_secret_access_key="test", region_name="us-east-1")
        self.s3.create_bucket(Bucket=self.BUCKET)
        self.addCleanup(self.empty_bucket)
        storage = {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": self.BUCKET, "endpoint_url": endpoint, "access_key": "test", "secret_key": "test",
                "region_name": "auto", "signature_version": "s3v4", "default_acl": None, "querystring_auth": True,
                "file_overwrite": False, "location": "ticket-photos",
                "object_parameters": {"CacheControl": "private, max-age=0"},
            },
        }
        overrides = override_settings(STORAGES={**settings.STORAGES, "ticket_photos": storage}, TICKET_PHOTOS_ENABLED=True)
        overrides.enable()
        self.addCleanup(overrides.disable)
        self.author = make_user(Role.STUDENT, email="s3-author@nur.example")
        self.other = make_user(Role.STUDENT, email="s3-other@nur.example")
        room = Room.objects.get(building__code="C", number="101")
        self.ticket = services.create_ticket(self.author, room, IssueCategory.objects.get(code="computer"), "Проектор")
        self.client.force_login(self.author)

    def empty_bucket(self):
        for item in self.s3.list_objects_v2(Bucket=self.BUCKET).get("Contents", []):
            self.s3.delete_object(Bucket=self.BUCKET, Key=item["Key"])
        self.s3.delete_bucket(Bucket=self.BUCKET)

    def keys(self):
        return sorted(item["Key"] for item in self.s3.list_objects_v2(Bucket=self.BUCKET).get("Contents", []))

    def send(self, data, name):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("ticket_photo_upload", args=[self.ticket.pk]), {"photo": upload(name, data)})

    def test_upload_serve_replace_on_s3(self):
        self.assertEqual(self.send(image_bytes("JPEG"), "a.jpg").status_code, 302)
        first = self.keys()
        self.assertEqual(len(first), 1)
        self.assertRegex(first[0], rf"^ticket-photos/{self.ticket.pk}/[0-9a-f]{{32}}\.jpg$")
        self.assertEqual(self.s3.head_object(Bucket=self.BUCKET, Key=first[0])["ContentType"], "image/jpeg")

        card = self.client.get(reverse("ticket_detail", args=[self.ticket.pk])).content.decode()
        self.assertNotIn(f"127.0.0.1:{self.port}", card)  # қойма URL-і (presigned) бетке шықпайды
        self.assertNotIn(first[0], card)
        served = self.client.get(reverse("ticket_photo", args=[self.ticket.pk]))
        self.assertEqual(b"".join(served.streaming_content),
                         self.s3.get_object(Bucket=self.BUCKET, Key=first[0])["Body"].read())
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("ticket_photo", args=[self.ticket.pk])).status_code, 403)

        self.client.force_login(self.author)
        self.assertEqual(self.send(image_bytes("PNG"), "b.png").status_code, 302)
        second = self.keys()
        self.assertEqual(len(second), 1)
        self.assertTrue(second[0].endswith(".png"))
        self.assertEqual(self.s3.head_object(Bucket=self.BUCKET, Key=second[0])["ContentType"], "image/png")
