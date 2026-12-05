"""«Қауіпсіздік және қолдау»: жалпыға ашық бет, gov.kz бойынша шұғыл нөмірлер, сілтемелер."""
from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role

from .helpers import make_user

# gov.kz «Қазақстан туралы» (https://www.gov.kz/article/19305), 05.12.2026 тексерілген.
GOV_NUMBERS = ("112", "102", "101", "103", "104", "150")


class SafetySupportPageTests(TestCase):
    def test_open_without_login(self):
        response = self.client.get(reverse("safety_support"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1 id=\"safety-title\">Қауіпсіздік және қолдау</h1>", html=False)

    def test_emergency_numbers_have_tel_buttons_and_source(self):
        html = self.client.get(reverse("safety_support")).content.decode()
        for number in GOV_NUMBERS:
            with self.subTest(number=number):
                self.assertIn(f'href="tel:{number}"', html)
        # 112 — бірінші, ерекшеленген карточка.
        self.assertLess(html.index('href="tel:112"'), html.index('href="tel:102"'))
        self.assertIn('href="https://www.gov.kz/article/19305?lang=kk" target="_blank" rel="noopener noreferrer"', html)
        self.assertIn("ТЖ бірыңғай кезекшілік-диспетчерлік қызметі", html)
        self.assertIn("Тексерілген күні: 05.12.2026.", html)

    def test_three_languages_and_source_language(self):
        for lang, texts in (
            ("ru", ("Безопасность и поддержка", "Скорая медицинская помощь", "article/19305?lang=ru")),
            ("en", ("Safety and support", "Gas emergency service", "article/19305?lang=en")),
        ):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.get(reverse("safety_support"))
                for text in texts:
                    self.assertContains(response, text)

    def test_link_to_technical_request(self):
        response = self.client.get(reverse("safety_support"))
        self.assertContains(response, f'class="btn btn-primary" href="{reverse("ticket_create")}"')
        self.client.force_login(make_user(Role.IT_SPECIALIST))
        response = self.client.get(reverse("safety_support"))
        self.assertContains(response, f'class="btn btn-primary" href="{reverse("queue")}"')

    def test_footer_and_help_menu_links(self):
        url = reverse("safety_support")
        for page in (reverse("home"), reverse("login")):
            with self.subTest(page=page):
                self.assertContains(self.client.get(page), f'<nav class="footer-nav" aria-label="Көмек">\n      <a href="{url}">')
        for role in (Role.STUDENT, Role.IT_SPECIALIST, Role.ADMIN):
            with self.subTest(role=role):
                self.client.force_login(make_user(role, email=f"{role}@nur.example"))
                response = self.client.get(reverse("dashboard"))
                self.assertContains(response, '<p class="side-nav-label">Көмек</p>')
                self.assertContains(response, f'<li><a href="{url}" >')
