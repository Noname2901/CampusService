"""Шығарылымға дейінгі нақты жолдар (CI): SMTP арқылы еске салғыш және S3 (R2) арқылы аватар.

Басқа тесттер Django-ның locmem почтасын және файл жүйесін қолданады. Мұнда:
- еске салғыш нақты django.core.mail SMTP бэкенді арқылы TCP-дағы тест SMTP серверіне жіберіледі;
- аватар django-storages S3Storage + boto3 арқылы S3-үйлесімді эмуляторға (moto) жүктеледі.
Нақты R2 мен нақты SMTP провайдерін тексеру — жоба иесінің қолмен тексеруі (README, «7.1 хаттамасы»).
"""
import email
import email.policy
import io
import socket
import socketserver
import threading
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.files.storage import storages
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Profile, Role
from deadlines.models import Deadline
from mailer.models import DeliveryAttempt, MessageStatus, OutboxMessage
from mailer.outbox import process_outbox

from .helpers import make_user

ALMATY = ZoneInfo("Asia/Almaty")

try:
    from moto.server import ThreadedMotoServer
except ImportError:  # production образында moto жоқ; CI «Django тесттері» қадамы requirements-dev.txt орнатады
    ThreadedMotoServer = None


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class MiniSMTP:
    """Ең қарапайым SMTP сервері: EHLO, MAIL, RCPT, DATA, QUIT. Алынған хаттарды сақтайды."""

    def __init__(self):
        self.messages = []
        owner = self

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                def reply(text):
                    self.wfile.write((text + "\r\n").encode())

                reply("220 mini-smtp")
                recipients = []
                while True:
                    line = self.rfile.readline().decode(errors="replace").strip()
                    if not line:
                        return
                    command = line.split(" ")[0].upper()
                    if command in ("EHLO", "HELO"):
                        reply("250-mini-smtp")
                        reply("250 8BITMIME")
                    elif command == "RCPT":
                        recipients.append(line[line.index("<") + 1:line.index(">")])
                        reply("250 OK")
                    elif command == "DATA":
                        reply("354 end with .")
                        data = b""
                        while True:
                            chunk = self.rfile.readline()
                            if chunk in (b".\r\n", b".\n", b""):
                                break
                            data += chunk
                        owner.messages.append((recipients, email.message_from_bytes(data, policy=email.policy.default)))
                        recipients = []
                        reply("250 queued")
                    elif command == "QUIT":
                        reply("221 bye")
                        return
                    else:
                        reply("250 OK")

        self.port = free_port()
        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", self.port), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class DeadlineReminderOverSMTPTests(TestCase):
    """Бір дедлайн → бір еске салғыш нақты SMTP арқылы, белгіленген уақытта, бір рет."""

    def setUp(self):
        self.smtp = MiniSMTP()
        self.addCleanup(self.smtp.close)
        overrides = override_settings(
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_HOST="127.0.0.1",
            EMAIL_PORT=self.smtp.port,
            EMAIL_USE_TLS=False,
            EMAIL_USE_SSL=False,
            EMAIL_HOST_USER="",
            EMAIL_HOST_PASSWORD="",
            DEFAULT_FROM_EMAIL="CampusService <noreply@nur.example>",
            PUBLIC_BASE_URL="https://campusservice.onrender.com",
        )
        overrides.enable()
        self.addCleanup(overrides.disable)
        self.user = make_user(Role.STUDENT, email="owner@nur.example")
        self.client.force_login(self.user)

    def test_one_reminder_is_delivered_over_smtp_once(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"
        due = (datetime.now(ALMATY) + timedelta(minutes=40)).replace(second=0, microsecond=0)
        response = self.client.post(
            reverse("deadline_create"),
            {"title": "Сдать курсовую", "due_at": due.strftime("%Y-%m-%dT%H:%M"), "remind_before": "15"},
        )
        self.assertRedirects(response, reverse("deadline_list"))
        message = OutboxMessage.objects.get(deadline=Deadline.objects.get(owner=self.user))
        self.assertEqual(message.send_after, due - timedelta(minutes=15))

        self.assertEqual(process_outbox(now=message.send_after - timedelta(minutes=1))["sent"], 0)
        self.assertEqual(self.smtp.messages, [])
        self.assertEqual(process_outbox(now=message.send_after)["sent"], 1)
        self.assertEqual(process_outbox(now=message.send_after + timedelta(minutes=10))["sent"], 0)

        self.assertEqual(len(self.smtp.messages), 1)
        recipients, mail = self.smtp.messages[0]
        self.assertEqual(recipients, ["owner@nur.example"])
        self.assertIn("Сдать курсовую", mail["subject"])
        self.assertIn("noreply@nur.example", mail["from"])
        body = mail.get_body().get_content()
        self.assertIn(due.strftime("%d.%m.%Y %H:%M") + " (Asia/Almaty)", body)
        self.assertIn("https://campusservice.onrender.com/deadlines/", body)
        message.refresh_from_db()
        self.assertEqual((message.status, message.attempts), (MessageStatus.SENT, 1))
        self.assertEqual(list(DeliveryAttempt.objects.filter(message=message).values_list("success", flat=True)), [True])

    def test_unreachable_smtp_is_retried_not_lost(self):
        self.smtp.close()
        with self.settings(EMAIL_TIMEOUT=2):
            due = (datetime.now(ALMATY) + timedelta(minutes=40)).replace(second=0, microsecond=0)
            self.client.post(
                reverse("deadline_create"),
                {"title": "Курстық жұмыс", "due_at": due.strftime("%Y-%m-%dT%H:%M"), "remind_before": "15"},
            )
            message = OutboxMessage.objects.get()
            self.assertEqual(process_outbox(now=message.send_after)["retry"], 1)
        message.refresh_from_db()
        self.assertEqual((message.status, message.attempts), (MessageStatus.PENDING, 1))
        self.assertTrue(message.last_error)


@unittest.skipIf(ThreadedMotoServer is None, "moto орнатылмаған (production образы); CI «Django тесттері» қадамында орындалады")
class AvatarOnS3Tests(TestCase):
    """Аватар S3-үйлесімді қоймада (R2 сияқты): жүктеу, беру, ауыстыру, жою, қайта іске қосудан кейін сақталу."""

    BUCKET = "campusservice-avatars"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import logging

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

        self.endpoint = f"http://127.0.0.1:{self.port}"
        self.s3 = boto3.client("s3", endpoint_url=self.endpoint, aws_access_key_id="test",
                               aws_secret_access_key="test", region_name="us-east-1")
        self.s3.create_bucket(Bucket=self.BUCKET)
        self.addCleanup(self.empty_bucket)
        avatars = {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                **settings.STORAGES.get("avatars", {}).get("OPTIONS", {}),
                "bucket_name": self.BUCKET,
                "endpoint_url": self.endpoint,
                "access_key": "test",
                "secret_key": "test",
                "region_name": "auto",
                "signature_version": "s3v4",
                "default_acl": None,
                "querystring_auth": True,
                "file_overwrite": False,
                "location": "avatars",
                "object_parameters": {"ContentType": "image/webp", "CacheControl": "private, max-age=604800"},
            },
        }
        overrides = override_settings(STORAGES={**settings.STORAGES, "avatars": avatars}, AVATARS_ENABLED=True)
        overrides.enable()
        self.addCleanup(overrides.disable)
        self.user = make_user(Role.STUDENT, email="aru@nur.example", first_name="Аружан", last_name="Серікова")
        self.viewer = make_user(Role.STUDENT, email="dan@nur.example")
        self.client.force_login(self.user)

    def empty_bucket(self):
        for item in self.s3.list_objects_v2(Bucket=self.BUCKET).get("Contents", []):
            self.s3.delete_object(Bucket=self.BUCKET, Key=item["Key"])
        self.s3.delete_bucket(Bucket=self.BUCKET)

    def keys(self):
        return sorted(item["Key"] for item in self.s3.list_objects_v2(Bucket=self.BUCKET).get("Contents", []))

    def upload(self, color, fmt="PNG"):
        buffer = io.BytesIO()
        Image.new("RGB", (300, 200), color).save(buffer, fmt)
        buffer.seek(0)
        buffer.name = "photo." + fmt.lower()
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("avatar_upload"), {"avatar": buffer})

    def test_upload_serve_replace_delete(self):
        self.assertRedirects(self.upload((31, 79, 216)), reverse("profile_edit"))
        first = self.keys()
        self.assertEqual(len(first), 1)
        self.assertRegex(first[0], rf"^avatars/{self.user.pk}/[0-9a-f]{{32}}\.webp$")
        head = self.s3.head_object(Bucket=self.BUCKET, Key=first[0])
        self.assertEqual(head["ContentType"], "image/webp")

        self.client.force_login(self.viewer)
        response = self.client.get(reverse("avatar", args=[self.user.pk]))
        body = b"".join(response.streaming_content)
        self.assertEqual((response.status_code, response["Content-Type"]), (200, "image/webp"))
        self.assertEqual(body, self.s3.get_object(Bucket=self.BUCKET, Key=first[0])["Body"].read())
        self.client.logout()
        self.assertEqual(self.client.get(reverse("avatar", args=[self.user.pk])).status_code, 302)

        self.client.force_login(self.user)
        self.upload((200, 30, 30), fmt="JPEG")
        second = self.keys()
        self.assertEqual(len(second), 1)
        self.assertNotEqual(first, second)  # ескі объект жойылды

        # «Қайта іске қосу»: жаңа қойма данасы дерекқордағы атау бойынша объектіні табады.
        name = Profile.objects.get(user=self.user).avatar.name
        fresh = storages.create_storage(settings.STORAGES["avatars"])
        self.assertTrue(fresh.exists(name))

        with self.captureOnCommitCallbacks(execute=True):
            self.assertRedirects(self.client.post(reverse("avatar_delete")), reverse("profile_edit"))
        self.assertEqual(self.keys(), [])

    def test_closing_the_account_removes_the_avatar_object(self):
        self.upload((10, 200, 10))
        self.assertEqual(len(self.keys()), 1)
        admin = make_user(Role.ADMIN, email="admin@nur.example")
        self.client.force_login(admin)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("account_close", args=[self.user.pk]), {"reason": "R2 тексеру", "confirm": "on"})
        self.assertEqual(self.keys(), [])
