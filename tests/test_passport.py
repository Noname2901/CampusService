"""5-кезең: аудитория паспорты, QR тақтайша және паспорттан өтінімге дейінгі жол (product-plan.md, 4.1)."""
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Role
from campus.models import IssueCategory, Room
from campus.passport import find_room, qr_svg
from tickets import services
from tickets.models import Status, Ticket

from .helpers import PASSWORD, latest_code, make_user

PUBLIC = "https://campusservice.onrender.com"


class PassportTests(TestCase):
    def setUp(self):
        self.room = Room.objects.get(building__code="C", number="101")
        self.author = make_user(Role.STUDENT, email="author@nur.example", first_name="Құпия", last_name="Автор")
        self.admin = make_user(Role.ADMIN)
        self.it = make_user(Role.IT_SPECIALIST)
        category = IssueCategory.objects.get(code="computer")
        self.open_ticket = services.create_ticket(self.author, self.room, category, "Құпия сипаттама 42")
        closed = services.create_ticket(self.author, self.room, category, "Жабылған өтінім")
        Ticket.objects.filter(pk=closed.pk).update(status=Status.CLOSED)
        other_room = Room.objects.get(building__code="C", number="102")
        services.create_ticket(self.author, other_room, category, "Басқа аудитория")
        self.url = reverse("room_passport", args=["C-101"])

    def test_short_public_url(self):
        self.assertEqual(self.url, "/p/C-101/")

    def test_opens_without_login_and_shows_room_facts(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1 class=\"passport-code\" id=\"passport-title\">C-101</h1>", html=False)
        self.assertContains(response, "IT корпусы")
        self.assertContains(response, 'data-metric="floor">1<')
        self.assertContains(response, 'data-metric="capacity">16<')
        self.assertContains(response, "Жұмыс орындары (компьютер және монитор)")
        self.assertContains(response, "× 16")
        self.assertContains(response, "Проектор")

    def test_only_aggregate_ticket_count_is_public(self):
        response = self.client.get(self.url)

        # Тек осы аудиторияның жабылмаған өтінімдері: 1 (жабылғаны және C-102 саналмайды).
        self.assertContains(response, 'data-metric="open-tickets">1<')
        for secret in (self.open_ticket.number, "Құпия сипаттама", "Құпия", "author@nur.example"):
            self.assertNotContains(response, secret)
        self.assertNotContains(response, reverse("ticket_detail", args=[self.open_ticket.pk]))

    def test_report_button_opens_existing_form_with_room(self):
        response = self.client.get(self.url)
        self.assertContains(response, f'href="/requests/new/?room={self.room.pk}"')

    def test_staff_sees_queue_link_instead_of_report_button(self):
        self.client.force_login(self.it)
        response = self.client.get(self.url)
        self.assertNotContains(response, 'data-testid="report-button"')
        self.assertContains(response, f"/requests/queue/?view=open&amp;room={self.room.pk}")

    def test_unknown_or_inactive_room_is_404(self):
        self.assertEqual(self.client.get("/p/C-999/").status_code, 404)
        self.assertEqual(self.client.get("/p/nonsense/").status_code, 404)
        Room.objects.filter(pk=self.room.pk).update(is_active=False)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_lowercase_code_redirects_to_canonical(self):
        self.assertRedirects(self.client.get("/p/c-101/"), self.url)

    def test_lecture_hall_without_computers(self):
        response = self.client.get(reverse("room_passport", args=["A-101"]))
        self.assertContains(response, "Бұл аудиторияда компьютер жоқ.")
        self.assertNotContains(response, "Жұмыс орындары (компьютер және монитор)")

    def test_passport_in_three_languages(self):
        for lang, title in (("kk", "Аудитория паспорты"), ("ru", "Паспорт аудитории"), ("en", "Classroom passport")):
            with self.subTest(lang=lang):
                self.client.cookies["django_language"] = lang
                response = self.client.get(self.url)
                self.assertContains(response, f'<html lang="{lang}">')
                self.assertContains(response, title)


class PrintSignTests(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN)
        self.url = reverse("room_passport_print", args=["C-101"])

    def test_print_page_is_for_administrators(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        for role in (Role.STUDENT, Role.TEACHER, Role.IT_SPECIALIST):
            with self.subTest(role=role):
                self.client.force_login(make_user(role, email=f"{role}@nur.example"))
                self.assertEqual(self.client.get(self.url).status_code, 403)

    @override_settings(PUBLIC_BASE_URL=PUBLIC)
    def test_qr_encodes_public_https_passport_url(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)

        expected = f"{PUBLIC}/p/C-101/"
        self.assertContains(response, expected)
        self.assertContains(response, '<p class="sign-code">C-101</p>')
        # segno детерминирленген: бетте дәл осы мекенжайдың QR коды тұр.
        self.assertIn(str(qr_svg(expected)), response.content.decode())
        self.assertNotIn(str(qr_svg(f"http://testserver/p/C-101/")), response.content.decode())

    def test_captions_in_three_languages(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        for text in (
            "Осы аудиториядағы ақау туралы хабарлау үшін сканерлеңіз",
            "Отсканируйте, чтобы сообщить о проблеме в этой аудитории",
            "Scan to report a problem in this classroom",
        ):
            self.assertContains(response, text)

    def test_local_fallback_uses_request_host(self):
        self.client.force_login(self.admin)
        with self.settings(PUBLIC_BASE_URL=""):
            self.assertContains(self.client.get(self.url), "http://testserver/p/C-101/")


class PassportToRequestFlowTests(TestCase):
    """QR → паспорт → «Ақау туралы хабарлау» → кіру/тіркелу → C-101 сақталған форма → өтінім."""

    def setUp(self):
        self.room = Room.objects.get(building__code="C", number="101")
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        self.create_url = f"/requests/new/?room={self.room.pk}"

    def test_login_keeps_the_classroom(self):
        response = self.client.get(self.create_url)
        self.assertRedirects(response, f"/accounts/login/?next=/requests/new/%3Froom%3D{self.room.pk}", fetch_redirect_response=False)

        login = self.client.post(
            "/accounts/login/", {"username": "student@nur.example", "password": PASSWORD, "next": self.create_url}
        )
        self.assertRedirects(login, self.create_url, fetch_redirect_response=False)

        form = self.client.get(self.create_url)
        self.assertContains(form, "C-101 аудиториясы таңдалды.")
        self.assertContains(form, f'<option value="{self.room.pk}" selected>')
        self.assertContains(form, '<option value="C" selected>')

        self.client.post(
            "/requests/new/",
            {
                "building": "C",
                "floor": "1",
                "room": self.room.pk,
                "category": IssueCategory.objects.get(code="computer").pk,
                "description": "QR арқылы: PC-03 монитор жанбайды.",
            },
        )
        ticket = Ticket.objects.get()
        self.assertEqual((ticket.room, ticket.author, ticket.status), (self.room, self.student, Status.NEW))

    def test_registration_keeps_the_classroom(self):
        page = self.client.get(f"/accounts/register/?next=/requests/new/%3Froom%3D{self.room.pk}")
        self.assertContains(page, f'name="next" value="{self.create_url}"')

        response = self.client.post(
            "/accounts/register/",
            {
                "first_name": "Жаңа",
                "last_name": "Студент",
                "email": "new@nur.example",
                "password1": "Kok-tobe-2026",
                "password2": "Kok-tobe-2026",
                "next": self.create_url,
            },
        )
        # 3-кезең: алдымен email коды, содан кейін таңдалған аудиториямен форма.
        self.assertRedirects(response, reverse("verify_email"))
        response = self.client.post(reverse("verify_email"), {"code": latest_code("new@nur.example")})
        self.assertRedirects(response, self.create_url, fetch_redirect_response=False)

    def test_external_next_is_ignored(self):
        response = self.client.post(
            "/accounts/register/",
            {
                "first_name": "Жаңа",
                "last_name": "Студент",
                "email": "new2@nur.example",
                "password1": "Kok-tobe-2026",
                "password2": "Kok-tobe-2026",
                "next": "https://evil.example/phish",
            },
        )
        response = self.client.post(reverse("verify_email"), {"code": latest_code("new2@nur.example")})
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

    def test_login_tabs_carry_next(self):
        page = self.client.get(f"/accounts/login/?next=/requests/new/%3Froom%3D{self.room.pk}")
        self.assertContains(page, f'/accounts/register/?next=/requests/new/%3Froom%3D{self.room.pk}')

    def test_invalid_room_parameter_does_not_crash(self):
        self.client.force_login(self.student)
        for value in ("abc", "-1", "999999"):
            with self.subTest(value=value):
                response = self.client.get(f"/requests/new/?room={value}")
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "аудиториясы таңдалды")


class FindRoomTests(TestCase):
    def test_parsing(self):
        self.assertEqual(find_room("C-101").code, "C-101")
        self.assertEqual(find_room("c-101").code, "C-101")
        for code in ("", "C", "C-", "-101", "Z-101"):
            with self.subTest(code=code):
                self.assertIsNone(find_room(code))
