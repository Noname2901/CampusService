"""Құпиясөзді қалпына келтіру: бір реттік сілтеме расталған email-ге (outbox), бірдей жауап, жиілік шегі,
әкімші жіберуі (аудит) және ескі сессиялардың аяқталуы."""
import re
from datetime import datetime, timedelta
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import lifecycle, verification
from accounts.models import AccountAction, AccountActionKind, Role
from mailer import outbox
from mailer.models import MessageKind, MessageStatus, OutboxMessage

from .helpers import PASSWORD, latest_code, make_user

PUBLIC = "https://campusservice.onrender.com"
NEW_PASSWORD = "Jana-Qupiya-2026!"


def confirm_email(user):
    verification.send_code(user, "kk")
    assert verification.verify_code(user, latest_code(user.email)) == verification.VerifyResult.OK
    OutboxMessage.objects.filter(kind=MessageKind.EMAIL_CODE).delete()
    user.refresh_from_db()


def reset_messages():
    return OutboxMessage.objects.filter(kind=MessageKind.PASSWORD_RESET)


def link_path(message):
    return message.payload["url"].removeprefix(PUBLIC)


@override_settings(PUBLIC_BASE_URL=PUBLIC)
class RequestTests(TestCase):
    def setUp(self):
        # Бұрынғы аккаунт: тіркелуде растау талап етілмеген, email профильден өз еркімен расталған.
        self.old = make_user(Role.TEACHER, email="teacher.old@nur.example", first_name="Айгүл", last_name="Сапарова")
        self.assertFalse(self.old.profile.email_verification_required)
        confirm_email(self.old)

    def ask(self, email, client=None, ip="10.0.0.1"):
        return (client or self.client).post(reverse("password_reset"), {"email": email}, REMOTE_ADDR=ip)

    def test_login_page_has_the_link_in_three_languages(self):
        for lang, text in (("kk", "Құпиясөзді ұмыттыңыз ба?"), ("ru", "Забыли пароль?"), ("en", "Forgot your password?")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                page = self.client.get(reverse("login"))
                self.assertContains(page, text)
                self.assertContains(page, f'href="{reverse("password_reset")}"')

    def test_confirmed_email_gets_a_link_through_outbox(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"
        response = self.ask("Teacher.Old@nur.example ")
        self.assertRedirects(response, reverse("password_reset_sent"))
        message = reset_messages().get()
        self.assertEqual((message.to_email, message.language, message.status), ("teacher.old@nur.example", "ru", MessageStatus.PENDING))
        self.assertTrue(message.payload["url"].startswith(f"{PUBLIC}/accounts/password-reset/"))
        self.assertEqual(message.payload["minutes"], 60)

        outbox.process_outbox()
        [email] = mail.outbox
        self.assertEqual(email.to, ["teacher.old@nur.example"])
        self.assertIn("Сброс пароля", email.subject)
        self.assertIn(message.payload["url"], email.body)
        self.assertIn("60 минут", email.body)
        message.refresh_from_db()
        self.assertEqual((message.status, message.payload), (MessageStatus.SENT, {}))  # сілтеме дерекқордан өшірілді

    def test_same_answer_for_any_email(self):
        make_user(Role.STUDENT, email="unconfirmed@nur.example")  # email расталмаған
        blocked = make_user(Role.STUDENT, email="blocked@nur.example")
        confirm_email(blocked)
        lifecycle.block_account(blocked, make_user(Role.ADMIN))
        pages = []
        for email in ("teacher.old@nur.example", "nobody@nur.example", "unconfirmed@nur.example", "blocked@nur.example"):
            response = self.ask(email, client=Client(), ip=f"10.0.1.{len(pages)}")
            self.assertRedirects(response, reverse("password_reset_sent"))
            page = Client().get(response["Location"]).content.decode()
            pages.append(re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', "", page))
        # Жауап бірдей (тіл ауыстыру формасының CSRF токенінен басқа).
        self.assertEqual(len(set(pages)), 1)
        self.assertEqual(list(reset_messages().values_list("to_email", flat=True)), ["teacher.old@nur.example"])

    def test_invalid_email_format_shows_a_field_error(self):
        response = self.ask("not-an-email")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(reset_messages().exists())

    def test_requests_per_email_are_limited(self):
        for i in range(5):
            self.assertRedirects(self.ask("teacher.old@nur.example", ip=f"10.0.2.{i}"), reverse("password_reset_sent"))
        self.assertEqual(reset_messages().count(), 3)  # сағатына 3

        later = timezone.now() + timedelta(hours=1, minutes=1)
        with mock.patch("accounts.password_reset.timezone.now", return_value=later):
            self.ask("teacher.old@nur.example", ip="10.0.2.9")
        self.assertEqual(reset_messages().count(), 4)

    def test_requests_per_ip_are_limited(self):
        for i in range(12):
            self.ask(f"user{i}@nur.example", ip="10.0.3.3")
        self.ask("teacher.old@nur.example", ip="10.0.3.3")
        self.assertFalse(reset_messages().exists())  # IP шегі (10) толған
        self.ask("teacher.old@nur.example", ip="10.0.3.4")
        self.assertEqual(reset_messages().count(), 1)


@override_settings(PUBLIC_BASE_URL=PUBLIC)
class ResetLinkTests(TestCase):
    def setUp(self):
        self.old = make_user(Role.TEACHER, email="teacher.old@nur.example")
        confirm_email(self.old)
        self.client.post(reverse("password_reset"), {"email": "teacher.old@nur.example"})
        self.path = link_path(reset_messages().get())

    def set_password(self, client=None, password=NEW_PASSWORD):
        client = client or self.client
        response = client.get(self.path)
        if response.status_code != 302:
            return response
        # Токен URL-ден сессияға ауысады: .../set-password/
        self.assertTrue(response["Location"].endswith("/set-password/"))
        return client.post(response["Location"], {"new_password1": password, "new_password2": password})

    def test_old_account_sets_a_new_password_and_old_sessions_end(self):
        laptop, phone = Client(), Client()
        self.assertTrue(laptop.login(username="teacher.old@nur.example", password=PASSWORD))
        self.assertTrue(phone.login(username="teacher.old@nur.example", password=PASSWORD))
        self.assertEqual(laptop.get(reverse("dashboard")).status_code, 200)
        # Сілтеме құрылғылардағы кіруден кейін сұралады (кейінгі кіру ескі сілтемені жарамсыз етеді).
        reset_messages().delete()
        self.client.post(reverse("password_reset"), {"email": "teacher.old@nur.example"})
        self.path = link_path(reset_messages().get())

        response = self.set_password()
        self.assertRedirects(response, reverse("password_reset_complete"))
        # Ескі сессиялар аяқталды: дерекқорда жоқ, ескі cookie-мен кабинет ашылмайды.
        for client in (laptop, phone):
            self.assertIn(reverse("login"), client.get(reverse("dashboard"))["Location"])
        sessions = [s.get_decoded().get("_auth_user_id") for s in Session.objects.all()]
        self.assertNotIn(str(self.old.pk), sessions)

        self.assertFalse(Client().login(username="teacher.old@nur.example", password=PASSWORD))
        fresh = Client()
        login = fresh.post(reverse("login"), {"username": "teacher.old@nur.example", "password": NEW_PASSWORD})
        self.assertEqual(login.status_code, 302)
        self.assertEqual(fresh.get(reverse("dashboard")).status_code, 200)

    def test_login_after_the_request_invalidates_the_link(self):
        self.assertTrue(Client().login(username="teacher.old@nur.example", password=PASSWORD))
        self.assertFalse(self.client.get(self.path).context["validlink"])

    def test_link_works_only_once(self):
        self.set_password()
        response = Client().get(self.path)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["validlink"])
        self.assertContains(response, reverse("password_reset"))

    def test_link_expires(self):
        # Токен жергілікті уақытпен (naive datetime.now) есептеледі.
        later = datetime.now() + timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT + 60)
        with mock.patch("django.contrib.auth.tokens.PasswordResetTokenGenerator._now", return_value=later):
            response = self.client.get(self.path)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["validlink"])

    def test_link_of_a_blocked_account_is_invalid(self):
        lifecycle.block_account(self.old, make_user(Role.ADMIN))
        response = self.client.get(self.path)
        self.assertFalse(response.context["validlink"])

    def test_weak_or_mismatched_password_is_rejected(self):
        redirect_to = self.client.get(self.path)["Location"]
        response = self.client.post(redirect_to, {"new_password1": "12345678", "new_password2": "12345678"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        response = self.client.post(redirect_to, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD + "x"})
        self.assertTrue(response.context["form"].errors)
        self.assertTrue(get_user_model().objects.get(pk=self.old.pk).check_password(PASSWORD))

    def test_token_is_not_kept_in_the_page_url(self):
        response = self.client.get(self.path, follow=True)
        self.assertNotIn(self.path.rstrip("/").rsplit("/", 1)[-1], response.redirect_chain[-1][0])
        self.assertContains(response, "new_password1")


@override_settings(PUBLIC_BASE_URL=PUBLIC)
class AdminSendsLinkTests(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, email="admin@nur.example")
        self.owner = make_user(Role.STUDENT, email="owner@nur.example", first_name="Дана", last_name="Омар")
        confirm_email(self.owner)
        self.url = reverse("account_password_reset", args=[self.owner.pk])
        self.client.force_login(self.admin)

    def test_admin_sends_link_and_it_is_audited(self):
        page = self.client.get(reverse("user_detail", args=[self.owner.pk]))
        self.assertContains(page, self.url)
        response = self.client.post(self.url)
        self.assertRedirects(response, reverse("user_detail", args=[self.owner.pk]))
        message = reset_messages().get()
        self.assertEqual((message.to_email, message.language, message.payload["by_admin"]), ("owner@nur.example", "", True))
        action = AccountAction.objects.get(user=self.owner)
        self.assertEqual((action.actor, action.action), (self.admin, AccountActionKind.PASSWORD_RESET))
        page = self.client.get(reverse("user_detail", args=[self.owner.pk]))
        self.assertContains(page, action.get_action_display())
        # Сілтеме әкімшінің бетінде көрсетілмейді.
        self.assertNotContains(page, message.payload["url"])

        outbox.process_outbox()
        [email] = mail.outbox
        self.assertEqual(email.to, ["owner@nur.example"])
        for text in ("әкімшісі", "Администратор", "administrator"):  # иесінің тілі белгісіз — үш тілде
            self.assertIn(text, email.body)

    def test_unconfirmed_email_cannot_get_a_link(self):
        other = make_user(Role.STUDENT, email="unconfirmed@nur.example")
        response = self.client.post(reverse("account_password_reset", args=[other.pk]))
        self.assertEqual(response.status_code, 422)
        self.assertFalse(reset_messages().exists())
        self.assertFalse(AccountAction.objects.filter(user=other).exists())

    def test_only_admin_and_not_for_other_admins(self):
        self.client.force_login(make_user(Role.IT_SPECIALIST))
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.client.force_login(self.admin)
        other_admin = make_user(Role.ADMIN, email="admin2@nur.example")
        confirm_email(other_admin)
        self.assertEqual(self.client.post(reverse("account_password_reset", args=[other_admin.pk])).status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertFalse(reset_messages().exists())
        self.assertFalse(AccountAction.objects.exists())

    def test_admin_link_sets_password_and_ends_owner_sessions(self):
        owner_client = Client()
        owner_client.force_login(self.owner)
        self.client.post(self.url)
        path = link_path(reset_messages().get())
        guest = Client()
        step = guest.get(path)["Location"]
        guest.post(step, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})
        self.assertIn(reverse("login"), owner_client.get(reverse("dashboard"))["Location"])
        self.assertTrue(get_user_model().objects.get(pk=self.owner.pk).check_password(NEW_PASSWORD))
        # Әкімші сессиясы әсер етпейді.
        self.assertEqual(self.client.get(reverse("user_list")).status_code, 200)


@override_settings(PUBLIC_BASE_URL=PUBLIC)
class AdminSecrecyAndLimitTests(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, email="admin@nur.example")
        self.owner = make_user(Role.STUDENT, email="owner@nur.example")
        confirm_email(self.owner)
        self.url = reverse("account_password_reset", args=[self.owner.pk])

    def test_pending_reset_link_is_hidden_in_django_admin(self):
        self.client.post(reverse("password_reset"), {"email": "owner@nur.example"})
        message = reset_messages().get()
        self.assertEqual(message.status, MessageStatus.PENDING)  # әлі кезекте
        token = message.payload["url"].rstrip("/").rsplit("/", 1)[-1]
        uid = message.payload["url"].rstrip("/").rsplit("/", 2)[-2]
        root = get_user_model().objects.create_superuser("root@nur.example", "root@nur.example", PASSWORD)
        self.client.force_login(root)
        pages = {
            "list": self.client.get(reverse("admin:mailer_outboxmessage_changelist")),
            "change": self.client.get(reverse("admin:mailer_outboxmessage_change", args=[message.pk])),
            "kind filter": self.client.get(reverse("admin:mailer_outboxmessage_changelist") + "?kind=password_reset"),
        }
        for name, page in pages.items():
            with self.subTest(page=name):
                self.assertEqual(page.status_code, 200)
                html = page.content.decode()
                self.assertNotIn(token, html)
                self.assertNotIn(f"password-reset/{uid}/", html)
        self.assertContains(pages["change"], "payload_display")
        self.assertNotContains(pages["change"], '"url"')

    def test_email_code_is_hidden_in_django_admin_too(self):
        verification.send_code(self.admin, "kk")
        code = latest_code(self.admin.email)
        message = OutboxMessage.objects.get(kind=MessageKind.EMAIL_CODE)
        root = get_user_model().objects.create_superuser("root@nur.example", "root@nur.example", PASSWORD)
        self.client.force_login(root)
        page = self.client.get(reverse("admin:mailer_outboxmessage_change", args=[message.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, code)

    def test_other_payloads_stay_visible(self):
        from mailer.outbox import enqueue

        message = enqueue(MessageKind.TICKET_CREATED, "duty@nur.example", "k1", payload={"number": "NUR-2026-00042"})
        root = get_user_model().objects.create_superuser("root@nur.example", "root@nur.example", PASSWORD)
        self.client.force_login(root)
        self.assertContains(self.client.get(reverse("admin:mailer_outboxmessage_change", args=[message.pk])), "NUR-2026-00042")

    def test_admin_sends_are_limited_per_recipient(self):
        second_admin = make_user(Role.ADMIN, email="admin2@nur.example")
        for admin in (self.admin, second_admin, self.admin):
            self.client.force_login(admin)
            self.assertRedirects(self.client.post(self.url), reverse("user_detail", args=[self.owner.pk]))
        self.assertEqual(reset_messages().count(), lifecycle.ADMIN_RESET_LIMIT)

        # Шекке жетті: жаңа хат кезекке қойылмайды, аудит жазылмайды (басқа әкімші үшін де).
        for admin in (second_admin, self.admin):
            self.client.force_login(admin)
            response = self.client.post(self.url)
            self.assertEqual(response.status_code, 422)
        self.assertEqual(reset_messages().count(), lifecycle.ADMIN_RESET_LIMIT)
        self.assertEqual(
            AccountAction.objects.filter(user=self.owner, action=AccountActionKind.PASSWORD_RESET).count(),
            lifecycle.ADMIN_RESET_LIMIT,
        )

        # Басқа аккаунтқа шек бөлек.
        other = make_user(Role.STUDENT, email="other@nur.example")
        confirm_email(other)
        self.client.post(reverse("account_password_reset", args=[other.pk]))
        self.assertEqual(reset_messages().filter(to_email="other@nur.example").count(), 1)

        # 24 сағаттан кейін қайта рұқсат.
        later = timezone.now() + lifecycle.ADMIN_RESET_WINDOW + timedelta(minutes=1)
        with mock.patch("accounts.lifecycle.timezone.now", return_value=later):
            self.assertEqual(self.client.post(self.url).status_code, 302)
        self.assertEqual(reset_messages().filter(to_email="owner@nur.example").count(), lifecycle.ADMIN_RESET_LIMIT + 1)


class ScreensTests(TestCase):
    def test_reset_screens_in_three_languages(self):
        for lang, title in (("kk", "Құпиясөзді қалпына келтіру"), ("ru", "Восстановление пароля"), ("en", "Password recovery")):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                self.assertContains(self.client.get(reverse("password_reset")), title)

    def test_sent_page_has_no_email_or_link(self):
        page = self.client.get(reverse("password_reset_sent")).content.decode()
        self.assertFalse(re.search(r"password-reset/[^\"/]+/[^\"/]+/", page))
