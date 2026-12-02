"""4-кезең: кіру әрекеттерін шектеу (docs/adr/0003)."""
from datetime import timedelta

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import throttle
from accounts.models import LoginThrottle, Role

from .helpers import PASSWORD, make_user

LOCKED_KK = "Сәтсіз әрекеттер тым көп. 15 минуттан кейін қайталаңыз."


class LoginThrottleTests(TestCase):
    def setUp(self):
        self.user = make_user(Role.STUDENT, email="student@nur.example")
        self.url = reverse("login")

    def attempt(self, password="wrong-password", email="student@nur.example", ip="203.0.113.10"):
        return self.client.post(self.url, {"username": email, "password": password}, REMOTE_ADDR=ip)

    def test_five_failures_lock_even_the_correct_password(self):
        for _ in range(5):
            self.assertEqual(self.attempt().status_code, 200)

        response = self.attempt(password=PASSWORD)

        self.assertEqual(response.status_code, 429)
        self.assertContains(response, LOCKED_KK, status_code=429)
        self.assertIn("Retry-After", response)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_lock_expires(self):
        for _ in range(5):
            self.attempt()
        LoginThrottle.objects.update(locked_until=timezone.now() - timedelta(seconds=1))

        response = self.attempt(password=PASSWORD)

        self.assertRedirects(response, reverse("dashboard"))

    def test_success_resets_the_account_counter(self):
        for _ in range(4):
            self.attempt()
        self.assertRedirects(self.attempt(password=PASSWORD), reverse("dashboard"))
        self.client.logout()
        for _ in range(4):
            self.attempt()
        self.assertRedirects(self.attempt(password=PASSWORD), reverse("dashboard"))

    def test_other_ip_is_not_locked_by_one_attacker(self):
        for _ in range(5):
            self.attempt(ip="203.0.113.10")
        self.assertEqual(self.attempt(ip="203.0.113.10", password=PASSWORD).status_code, 429)

        response = self.attempt(ip="198.51.100.7", password=PASSWORD)

        self.assertRedirects(response, reverse("dashboard"))

    def test_account_is_locked_when_attacker_rotates_ips(self):
        for n in range(10):
            self.attempt(ip=f"203.0.113.{n + 1}")

        self.assertEqual(self.attempt(ip="198.51.100.7", password=PASSWORD).status_code, 429)

    def test_ip_is_locked_after_password_spraying(self):
        for n in range(30):
            self.attempt(email=f"user{n}@nur.example", ip="203.0.113.50")

        self.assertEqual(self.attempt(ip="203.0.113.50", password=PASSWORD).status_code, 429)

    def test_django_admin_login_is_throttled_too(self):
        admin = make_user(Role.ADMIN, email="admin@nur.example")
        admin_login = reverse("admin:login")
        for _ in range(5):
            self.client.post(admin_login, {"username": "admin@nur.example", "password": "x"}, REMOTE_ADDR="203.0.113.9")

        self.client.post(admin_login, {"username": "admin@nur.example", "password": PASSWORD}, REMOTE_ADDR="203.0.113.9")

        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(admin.is_staff)

    def test_empty_form_does_not_count(self):
        for _ in range(10):
            self.client.post(self.url, {"username": "", "password": ""})
        self.assertFalse(LoginThrottle.objects.exists())

    def test_no_plain_email_or_ip_is_stored(self):
        self.attempt()
        for row in LoginThrottle.objects.all():
            self.assertEqual(len(row.key), 64)
            self.assertNotIn("student", row.key)
            self.assertNotIn("203.0.113", row.key)
        self.assertEqual(set(LoginThrottle.objects.values_list("scope", flat=True)), {"account", "account_ip", "ip"})

    def test_message_is_translated(self):
        for _ in range(5):
            self.attempt()
        for lang, text in (
            ("ru", "Слишком много неудачных попыток. Повторите через 15 минут."),
            ("en", "Too many failed attempts. Try again in 15 minutes."),
        ):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                self.assertContains(self.attempt(), text, status_code=429)


class ClientIpTests(TestCase):
    def request(self, **meta):
        return type("Request", (), {"META": {"REMOTE_ADDR": "10.0.0.1", **meta}})()

    @override_settings(CLIENT_IP_HEADER="X-Forwarded-For")
    def test_first_forwarded_address_is_used(self):
        self.assertEqual(throttle.client_ip(self.request(HTTP_X_FORWARDED_FOR="203.0.113.5, 10.1.1.1")), "203.0.113.5")

    @override_settings(CLIENT_IP_HEADER="X-Forwarded-For")
    def test_invalid_header_falls_back_to_remote_addr(self):
        self.assertEqual(throttle.client_ip(self.request(HTTP_X_FORWARDED_FOR="not-an-ip")), "10.0.0.1")

    @override_settings(CLIENT_IP_HEADER="")
    def test_header_is_ignored_unless_configured(self):
        self.assertEqual(throttle.client_ip(self.request(HTTP_X_FORWARDED_FOR="203.0.113.5")), "10.0.0.1")
