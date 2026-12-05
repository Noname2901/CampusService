"""3-кезең: жаңа тіркелуде email-ді бір реттік кодпен растау; бұрынғы аккаунттарға — өз еркімен."""
from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import verification
from accounts.models import EmailCode, Role
from mailer.models import MessageKind, MessageStatus, OutboxMessage
from mailer.outbox import process_outbox

from .helpers import PASSWORD, latest_code, make_user

User = get_user_model()

NEW = {
    "first_name": "Аружан",
    "last_name": "Серікова",
    "email": "aruzhan@nur.example",
    "password1": "Kok-tobe-2026",
    "password2": "Kok-tobe-2026",
}


class RegistrationVerificationTests(TestCase):
    def register(self, **extra):
        return self.client.post(reverse("register"), dict(NEW, **extra))

    def login(self, email=NEW["email"], password=NEW["password1"]):
        return self.client.post(reverse("login"), {"username": email, "password": password})

    def test_code_email_is_queued_through_outbox_in_user_language(self):
        self.register()
        message = OutboxMessage.objects.get(kind=MessageKind.EMAIL_CODE)
        self.assertEqual((message.to_email, message.language, message.status), (NEW["email"], "kk", MessageStatus.PENDING))
        code = message.payload["code"]
        self.assertRegex(code, r"^\d{6}$")
        # Дерекқорда кодтың өзі емес, тек хэші.
        stored = EmailCode.objects.get()
        self.assertNotIn(code, stored.code_hash)
        self.assertEqual(len(stored.code_hash), 64)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_email_is_sent_by_existing_mailer_and_code_is_scrubbed(self):
        self.register()
        code = latest_code(NEW["email"])
        self.assertEqual(process_outbox()["sent"], 1)
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertEqual(sent.to, [NEW["email"]])
        self.assertIn(code, sent.subject)
        self.assertIn(code, sent.body)
        self.assertIn("15 минут", sent.body)  # тек алушының тілінде (kk)
        self.assertNotIn("— — —", sent.body)
        self.assertEqual(OutboxMessage.objects.get(kind=MessageKind.EMAIL_CODE).payload, {})

    def test_successful_confirmation_logs_in_and_opens_account(self):
        self.register()
        page = self.client.get(reverse("verify_email"))
        self.assertContains(page, "a*****@nur.example")
        self.assertContains(page, 'autocomplete="one-time-code"')
        response = self.client.post(reverse("verify_email"), {"code": latest_code(NEW["email"])})
        self.assertRedirects(response, reverse("dashboard"))
        user = User.objects.get(email=NEW["email"])
        self.assertTrue(user.profile.email_verified)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        # Келесі кірулер — әдеттегідей, кодсыз.
        self.client.logout()
        self.assertRedirects(self.login(), reverse("dashboard"))

    def test_confirmation_keeps_next_from_qr_flow(self):
        self.client.post(reverse("register") + "?next=/requests/new/%3Froom%3D1", dict(NEW, next="/requests/new/?room=1"))
        response = self.client.post(reverse("verify_email"), {"code": latest_code(NEW["email"])})
        self.assertRedirects(response, "/requests/new/?room=1", fetch_redirect_response=False)

    def test_unconfirmed_account_cannot_log_in_or_open_pages(self):
        self.register()
        self.client.get(reverse("logout"))  # сессиясыз жаңа клиент сияқты
        self.client.cookies.clear()
        response = self.login()
        self.assertRedirects(response, reverse("verify_email"))
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("login") + "?next=" + reverse("dashboard"))
        # Сессия бар болса да (мысалы, ескі), растау болмаса — шығарылады.
        user = User.objects.get(email=NEW["email"])
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_wrong_password_does_not_reveal_unconfirmed_account(self):
        self.register()
        self.client.cookies.clear()
        response = self.login(password="wrong-password-1")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Email немесе құпиясөз қате.")
        self.assertNotIn(verification_key(), self.client.session)

    def test_wrong_code_is_rejected_and_attempts_are_limited(self):
        self.register()
        good = latest_code(NEW["email"])
        bad = "000000" if good != "000000" else "111111"
        for _ in range(verification.MAX_ATTEMPTS - 1):
            response = self.client.post(reverse("verify_email"), {"code": bad})
            self.assertContains(response, "Код қате. Хатты тексеріп, қайталап көріңіз.", status_code=400)
            self.assertContains(response, 'aria-invalid="true"', status_code=400)
        # Соңғы қате әрекеттен кейін код жарамсыз — дұрыс код та өтпейді.
        self.client.post(reverse("verify_email"), {"code": bad})
        response = self.client.post(reverse("verify_email"), {"code": good})
        self.assertContains(response, "Бұл кодты енді қолдануға болмайды. Жаңа код сұраңыз.", status_code=400)
        self.assertFalse(User.objects.get(email=NEW["email"]).profile.email_verified)

    def test_malformed_code(self):
        self.register()
        for value in ("", "12345", "12a456"):
            with self.subTest(value=value):
                response = self.client.post(reverse("verify_email"), {"code": value})
                self.assertEqual(response.status_code, 400)
        self.assertEqual(EmailCode.objects.get().attempts, 0)  # пішімі қате — әрекет саналмайды
        # Бос орын елеусіз: «123 456».
        code = latest_code(NEW["email"])
        response = self.client.post(reverse("verify_email"), {"code": f"{code[:3]} {code[3:]}"})
        self.assertRedirects(response, reverse("dashboard"))

    def test_expired_code(self):
        self.register()
        code = latest_code(NEW["email"])
        later = timezone.now() + verification.CODE_TTL + timedelta(seconds=1)
        with mock.patch("django.utils.timezone.now", return_value=later):
            response = self.client.post(reverse("verify_email"), {"code": code})
        self.assertContains(response, "Кодтың мерзімі өтті. Жаңа код сұраңыз.", status_code=400)
        self.assertFalse(User.objects.get(email=NEW["email"]).profile.email_verified)

    def test_resend_replaces_old_code_with_cooldown(self):
        self.register()
        first = latest_code(NEW["email"])
        # Бірден қайта сұрау — күту уақыты.
        response = self.client.post(reverse("email_code_send"), follow=True)
        self.assertContains(response, "секундтан кейін сұрауға болады")
        self.assertEqual(OutboxMessage.objects.filter(kind=MessageKind.EMAIL_CODE).count(), 1)
        later = timezone.now() + verification.RESEND_COOLDOWN + timedelta(seconds=1)
        with mock.patch("django.utils.timezone.now", return_value=later):
            response = self.client.post(reverse("email_code_send"), follow=True)
            self.assertContains(response, "мекенжайына жаңа код жібердік")
            second = latest_code(NEW["email"])
            messages = OutboxMessage.objects.filter(kind=MessageKind.EMAIL_CODE).order_by("id")
            self.assertEqual([m.status for m in messages], [MessageStatus.CANCELLED, MessageStatus.PENDING])
            if first != second:
                response = self.client.post(reverse("verify_email"), {"code": first})
                self.assertContains(response, "Код қате", status_code=400)
            response = self.client.post(reverse("verify_email"), {"code": second})
        self.assertRedirects(response, reverse("dashboard"))

    def test_send_limit_per_hour(self):
        user = make_user(email="limit@nur.example")
        now = timezone.now()
        for i in range(verification.MAX_SENDS_PER_HOUR):
            self.assertTrue(verification.send_code(user, "kk", now=now + i * verification.RESEND_COOLDOWN).sent)
        result = verification.send_code(user, "kk", now=now + verification.MAX_SENDS_PER_HOUR * verification.RESEND_COOLDOWN)
        self.assertFalse(result.sent)
        self.assertGreater(result.wait_seconds, verification.RESEND_COOLDOWN.total_seconds())

    def test_login_of_unconfirmed_account_reuses_active_code(self):
        self.register()
        self.client.cookies.clear()
        self.login()
        self.assertEqual(OutboxMessage.objects.filter(kind=MessageKind.EMAIL_CODE).count(), 1)
        response = self.client.post(reverse("verify_email"), {"code": latest_code(NEW["email"])})
        self.assertRedirects(response, reverse("dashboard"))

    def test_verify_page_without_pending_user_goes_to_login(self):
        self.assertRedirects(self.client.get(reverse("verify_email")), reverse("login"))
        self.assertRedirects(self.client.post(reverse("email_code_send")), reverse("login"))

    @override_settings(EMAIL_VERIFICATION_REQUIRED=False)
    def test_switch_off_keeps_old_registration(self):
        response = self.register()
        self.assertRedirects(response, reverse("dashboard"))
        user = User.objects.get(email=NEW["email"])
        self.assertFalse(user.profile.email_verification_required)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertFalse(OutboxMessage.objects.filter(kind=MessageKind.EMAIL_CODE).exists())

    def test_code_screen_in_three_languages(self):
        self.register()
        for lang, texts in (
            ("ru", ("Подтвердите email", "Код подтверждения", "Отправить новый код")),
            ("en", ("Confirm your email", "Confirmation code", "Send a new code")),
            ("kk", ("Email-ді растаңыз", "Растау коды", "Жаңа код жіберу")),
        ):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.get(reverse("verify_email"))
                for text in texts:
                    self.assertContains(response, text)


def verification_key():
    from accounts.views import PENDING_USER_KEY

    return PENDING_USER_KEY


class ExistingAccountTests(TestCase):
    """Бұрынғы аккаунттар: кіру бұрынғыдай, растау — профильден өз еркімен."""

    def setUp(self):
        self.user = make_user(Role.TEACHER, email="old@nur.example")

    def test_old_account_logs_in_without_code(self):
        response = self.client.post(reverse("login"), {"username": "old@nur.example", "password": PASSWORD})
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)
        self.assertFalse(OutboxMessage.objects.filter(kind=MessageKind.EMAIL_CODE).exists())
        self.assertFalse(self.user.profile.email_verified)

    def test_voluntary_confirmation_from_profile(self):
        self.client.force_login(self.user)
        page = self.client.get(reverse("profile_edit"))
        self.assertContains(page, "Расталмаған")
        self.assertContains(page, f'action="{reverse("email_code_send")}"')
        response = self.client.post(reverse("email_code_send"))
        self.assertRedirects(response, reverse("verify_email"))
        page = self.client.get(reverse("verify_email"))
        self.assertContains(page, "Сіздің аккаунтыңыз үшін растау міндетті емес")
        self.assertContains(page, 'id="sidebar"')  # кабинет қабығында
        # Қате код кіруді бұзбайды.
        self.client.post(reverse("verify_email"), {"code": "000000" if latest_code("old@nur.example") != "000000" else "111111"})
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        response = self.client.post(reverse("verify_email"), {"code": latest_code("old@nur.example")})
        self.assertRedirects(response, reverse("profile_edit"))
        self.user.profile.refresh_from_db()
        self.assertTrue(self.user.profile.email_verified)
        page = self.client.get(reverse("profile_edit"))
        self.assertContains(page, "Расталған")
        self.assertNotContains(page, f'action="{reverse("email_code_send")}"')
        self.assertRedirects(self.client.get(reverse("verify_email")), reverse("profile_edit"))

    def test_skipping_confirmation_keeps_access(self):
        self.client.force_login(self.user)
        self.client.post(reverse("email_code_send"))
        self.client.logout()
        response = self.client.post(reverse("login"), {"username": "old@nur.example", "password": PASSWORD})
        self.assertRedirects(response, reverse("dashboard"))

    def test_confirmation_is_bound_to_current_email(self):
        verification.send_code(self.user, "kk")
        code = latest_code("old@nur.example")
        self.assertEqual(verification.verify_code(self.user, code), verification.VerifyResult.OK)
        self.user.email = "new@nur.example"
        self.user.save(update_fields=["email"])
        self.user.profile.refresh_from_db()
        self.assertFalse(self.user.profile.email_verified)
