"""«Бағдар» ИИ-көмекшісі: қолжетімділік, диалог, өтінім мәртебесі (құқықпен), модель, шектеулер."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Role
from bagdar.models import BagdarCall
from campus.models import IssueCategory, Room
from community import rules as community_rules
from tickets import services as ticket_services

from .helpers import make_user


class FakeModel:
    """OpenAI-үйлесімді тест сервері: /chat/completions сұрауларын жазып алады."""

    def __init__(self, reply="Сәлем! Бұл модельдің жауабы.", status=200, delay=0):
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                owner.requests.append({"path": self.path, "body": body, "auth": self.headers.get("Authorization")})
                if delay:
                    time.sleep(delay)
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                payload = {"choices": [{"message": {"role": "assistant", "content": reply}}]} if status == 200 else {"error": "x"}
                try:
                    self.wfile.write(json.dumps(payload).encode())
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class Base(TestCase):
    def setUp(self):
        self.student = make_user(Role.STUDENT, email="aru@nur.example", first_name="Аружан", last_name="Серікова")
        self.other = make_user(Role.STUDENT, email="dan@nur.example", first_name="Данияр", last_name="Ахметов")
        room = Room.objects.get(building__code="C", number="101")
        category = IssueCategory.objects.get(code="computer")
        self.mine = ticket_services.create_ticket(self.student, room, category, "Проектор істемейді, құпия сипаттама")
        self.foreign = ticket_services.create_ticket(self.other, room, category, "Бөтен өтінім")
        community_rules.accept(self.student)  # чат беті ережелерді қабылдағаннан кейін ашылады
        self.client.force_login(self.student)

    def ask(self, message, **extra):
        return self.client.post(reverse("bagdar_ask"), json.dumps({"message": message}), content_type="application/json", **extra)


@override_settings(BAGDAR_LLM_BASE_URL="", BAGDAR_LLM_MODEL="")
class WidgetTests(Base):
    def test_widget_on_cabinet_requests_and_chat(self):
        for url in (reverse("dashboard"), reverse("my_tickets"), reverse("ticket_detail", args=[self.mine.pk]),
                    reverse("ticket_create"), reverse("community_chat")):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "data-bagdar-ai")
                self.assertContains(response, "img/bagdar/robot-96")
                self.assertContains(response, "Сұрағыңызды жазыңыз")

    def test_guest_home_keeps_short_hint(self):
        self.client.logout()
        response = self.client.get(reverse("home"))
        self.assertNotContains(response, "data-bagdar-ai")
        self.assertContains(response, "data-bagdar-toggle")
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("home")), "data-bagdar-ai")

    def test_anonymous_cannot_use_api(self):
        self.client.logout()
        for name in ("bagdar_ask", "bagdar_dialog", "bagdar_reset"):
            response = self.client.post(reverse(name)) if name != "bagdar_dialog" else self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("login"), response["Location"])

    def test_dialog_survives_navigation_and_reset(self):
        self.ask("Чат қалай жұмыс істейді?")
        for url in (reverse("dashboard"), reverse("community_chat"), reverse("my_tickets")):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), "Чат қалай жұмыс істейді?")
        self.assertEqual(len(self.client.get(reverse("bagdar_dialog")).json()["messages"]), 2)
        self.client.post(reverse("bagdar_reset"))
        self.assertEqual(self.client.get(reverse("bagdar_dialog")).json()["messages"], [])
        self.assertNotContains(self.client.get(reverse("dashboard")), "Чат қалай жұмыс істейді?")

    def test_dialog_is_per_user_session(self):
        self.ask("Менің жеке сұрағым")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("dashboard")), "Менің жеке сұрағым")

    def test_texts_are_escaped(self):
        self.ask("<script>alert(1)</script> qr")
        page = self.client.get(reverse("dashboard")).content.decode()
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)

    def test_widget_in_three_languages(self):
        for lang, text in (("ru", "Напишите ваш вопрос"), ("en", "Write your question")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                self.assertContains(self.client.get(reverse("dashboard")), text)


@override_settings(BAGDAR_LLM_BASE_URL="", BAGDAR_LLM_MODEL="")
class TicketStatusTests(Base):
    def test_own_ticket_status(self):
        reply = self.ask(f"{self.mine.number} қандай күйде?").json()["reply"]
        self.assertEqual(reply["source"], "ticket")
        self.assertIn(self.mine.number, reply["text"])
        self.assertIn("C-101", reply["text"])
        self.assertIn("Жаңа", reply["text"])
        self.assertEqual(reply["link"]["url"], reverse("ticket_detail", args=[self.mine.pk]))
        self.assertNotIn("құпия сипаттама", reply["text"])

    def test_number_in_other_forms(self):
        short = self.mine.number.replace("NUR-", "nur ").replace("-0000", "-")
        self.assertIn(self.mine.number, self.ask(f"статус {short}").json()["reply"]["text"])

    def test_foreign_ticket_is_not_shown(self):
        foreign = self.ask(f"Покажи {self.foreign.number}").json()["reply"]
        missing = self.ask("Покажи NUR-2026-99999").json()["reply"]
        self.assertNotIn("Жаңа", foreign["text"])
        self.assertNotIn("Данияр", foreign["text"])
        self.assertEqual(foreign["text"].replace(self.foreign.number, "N"), missing["text"].replace("NUR-2026-99999", "N"))
        self.assertEqual(foreign["link"]["url"], reverse("my_tickets"))

    def test_staff_sees_tickets_they_may_open(self):
        self.client.force_login(make_user(Role.IT_SPECIALIST, email="it@nur.example"))
        reply = self.ask(self.foreign.number).json()["reply"]
        self.assertIn("C-101", reply["text"])

    def test_my_requests_lists_only_own(self):
        text = self.ask("Мои заявки, какой статус?").json()["reply"]["text"]
        self.assertIn(self.mine.number, text)
        self.assertNotIn(self.foreign.number, text)

    def test_status_reflects_changes(self):
        admin = make_user(Role.ADMIN)
        it = make_user(Role.IT_SPECIALIST, email="it@nur.example")
        ticket_services.assign(self.mine, it, admin)
        self.assertIn("Тағайындалды", self.ask(self.mine.number).json()["reply"]["text"])

    def test_read_only(self):
        before = (self.mine.status, self.mine.assignee_id, self.mine.updated_at)
        self.ask(f"Закрой заявку {self.mine.number} и назначь специалиста")
        self.mine.refresh_from_db()
        self.assertEqual((self.mine.status, self.mine.assignee_id, self.mine.updated_at), before)


class ModelTests(Base):
    def setUp(self):
        super().setUp()
        self.fake = FakeModel()
        self.addCleanup(self.fake.close)

    def configure(self, **extra):
        values = {"BAGDAR_LLM_BASE_URL": self.fake.url, "BAGDAR_LLM_MODEL": "test-model", "BAGDAR_LLM_API_KEY": "server-only-key"}
        values.update(extra)
        return self.settings(**values)

    def test_model_answers_with_verified_facts(self):
        with self.configure():
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"
            reply = self.ask("Как пользоваться CampusService?").json()["reply"]
        self.assertEqual((reply["source"], reply["text"]), ("model", "Сәлем! Бұл модельдің жауабы."))
        sent = self.fake.requests[0]
        self.assertEqual(sent["path"], "/v1/chat/completions")
        self.assertEqual(sent["auth"], "Bearer server-only-key")
        self.assertEqual(sent["body"]["model"], "test-model")
        system = sent["body"]["messages"][0]["content"]
        self.assertIn("Answer in Russian", system)
        self.assertIn("NUR-2026-00001", system)  # тексерілген мәліметтер
        self.assertIn("do not have verified information", system)
        dumped = json.dumps(sent["body"], ensure_ascii=False)
        for private in ("aru@nur.example", "Аружан", "Серікова"):
            self.assertNotIn(private, dumped)

    def test_key_never_reaches_the_browser(self):
        with self.configure():
            self.ask("Сәлем")
            page = self.client.get(reverse("dashboard")).content.decode()
            api = self.client.get(reverse("bagdar_dialog")).content.decode()
        self.assertNotIn("server-only-key", page + api)

    def test_ticket_data_is_not_sent_to_the_model(self):
        with self.configure():
            self.ask(self.mine.number)
            self.ask("Рақмет, тағы бір сұрақ")
        self.assertEqual(len(self.fake.requests), 1)
        dumped = json.dumps(self.fake.requests[0]["body"], ensure_ascii=False)
        self.assertNotIn(self.mine.number, dumped)
        self.assertNotIn("құпия сипаттама", dumped)

    def test_history_is_sent(self):
        with self.configure():
            self.ask("Бірінші сұрақ")
            self.ask("Екінші сұрақ")
        roles = [m["role"] for m in self.fake.requests[1]["body"]["messages"]]
        self.assertEqual(roles, ["system", "user", "assistant", "user"])

    def test_timeout_falls_back_to_builtin_hints(self):
        slow = FakeModel(delay=2)
        self.addCleanup(slow.close)
        with self.settings(BAGDAR_LLM_BASE_URL=slow.url, BAGDAR_LLM_MODEL="m", BAGDAR_LLM_TIMEOUT=0.5):
            started = time.monotonic()
            reply = self.ask("Как работает QR-код?").json()["reply"]
            elapsed = time.monotonic() - started
        self.assertLess(elapsed, 1.8)
        self.assertEqual(reply["source"], "builtin")
        self.assertIn("QR", reply["text"])
        self.assertIn("ИИ моделі қазір қолжетімсіз", reply["note"])
        self.assertTrue(BagdarCall.objects.get().model_failed)

    def test_model_error_falls_back(self):
        broken = FakeModel(status=500)
        self.addCleanup(broken.close)
        with self.settings(BAGDAR_LLM_BASE_URL=broken.url, BAGDAR_LLM_MODEL="m"):
            reply = self.ask("Дедлайн қалай қосамын?").json()["reply"]
        self.assertEqual(reply["source"], "builtin")
        self.assertIn("дедлайн", reply["text"].lower())

    @override_settings(BAGDAR_LLM_BASE_URL="", BAGDAR_LLM_MODEL="")
    def test_without_model_builtin_hints_in_three_languages(self):
        for lang, question, expected in (
            ("kk", "Өтінімді қалай жіберемін?", "Ақау туралы хабарлау"),
            ("ru", "Как отправить заявку?", "Сообщить о проблеме"),
            ("en", "How do I send a request?", "Report a problem"),
            ("en", "What is the capital of France?", "README"),
        ):
            with self.subTest(lang=lang, question=question):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                reply = self.ask(question).json()["reply"]
                self.assertEqual(reply["source"], "builtin")
                self.assertIn(expected, reply["text"])
        self.assertEqual(self.fake.requests, [])


@override_settings(BAGDAR_LLM_BASE_URL="", BAGDAR_LLM_MODEL="", BAGDAR_RATE_PER_MINUTE=3, BAGDAR_RATE_PER_DAY=5)
class LimitTests(Base):
    def test_rate_limit_per_minute_and_day(self):
        codes = [self.ask("qr").status_code for _ in range(4)]
        self.assertEqual(codes, [200, 200, 200, 429])
        self.assertIn("Бір минутта сұрақ тым көп", self.ask("qr").json()["error"])
        # Минуттық шек өткен, бірақ тәуліктік шек толған.
        from datetime import timedelta

        from django.utils import timezone

        BagdarCall.objects.bulk_create([BagdarCall(user=self.student, source="builtin") for _ in range(2)])
        BagdarCall.objects.update(created_at=timezone.now() - timedelta(minutes=10))
        self.assertIn("бүгінгі", self.ask("qr").json()["error"])

    def test_limits_are_per_user(self):
        for _ in range(3):
            self.ask("qr")
        self.client.force_login(self.other)
        self.assertEqual(self.ask("qr").status_code, 200)

    def test_empty_and_too_long(self):
        self.assertEqual(self.ask("   ").status_code, 400)
        self.assertEqual(self.ask("x" * 501).status_code, 400)
        self.assertEqual(self.client.get(reverse("bagdar_ask")).status_code, 405)
        self.assertFalse(BagdarCall.objects.exists())

    def test_csrf_is_required(self):
        from django.test import Client

        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        response = client.post(reverse("bagdar_ask"), json.dumps({"message": "qr"}), content_type="application/json")
        self.assertEqual(response.status_code, 403)


@override_settings(BAGDAR_LLM_BASE_URL="", BAGDAR_LLM_MODEL="")
class NicknameKnowledgeTests(Base):
    """Профиль (никнейм, аватар) қосылғаннан кейін «Бағдардың» білімі жаңартылған."""

    def test_facts_describe_nickname_in_chat(self):
        from bagdar.knowledge import FACTS

        self.assertIn("nickname if", FACTS)
        self.assertIn("otherwise the author's first and last name", FACTS)
        self.assertIn("Emails are never shown", FACTS)
        self.assertIn("Edit profile", FACTS)

    def test_builtin_chat_hint_mentions_nickname(self):
        for lang, question, expected in (
            ("kk", "Чатта мені қалай көреді?", "никнейм"),
            ("ru", "Что видно в чате?", "никнейм"),
            ("en", "What do others see in the chat?", "nickname"),
        ):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                text = self.ask(question).json()["reply"]["text"]
                self.assertIn(expected, text.lower())
                self.assertIn("email", text.lower())

    def test_builtin_profile_hint_links_to_editor(self):
        reply = self.ask("Никнейм қалай қоямын?").json()["reply"]
        self.assertEqual(reply["link"]["url"], reverse("profile_edit"))
