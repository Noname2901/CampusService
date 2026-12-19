"""QR кодтар: аудитория, жеке жабдық, жапсырмалар және QR → кіру → өтінім жолы."""
import io
import re
import unittest

from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Role
from campus import qr
from campus.models import Equipment, IssueCategory, Room
from tickets import services
from tickets.models import Ticket

from .helpers import PASSWORD, latest_code, make_user

try:  # тек requirements-dev.txt ішінде: production образында жоқ
    import zxingcpp
except ImportError:
    zxingcpp = None

PUBLIC = "https://campusservice.onrender.com"


def decode(png):
    return zxingcpp.read_barcodes(Image.open(io.BytesIO(png)))[0].text


@override_settings(PUBLIC_BASE_URL=PUBLIC)
class QrTests(TestCase):
    def setUp(self):
        self.room = Room.objects.get(building__code="C", number="101")
        self.computer = Equipment.objects.get(inventory_number="NUR-C101-PC07-PC")
        self.category = IssueCategory.objects.get(code="computer")
        self.form_url = f"{reverse('ticket_create')}?equipment={self.computer.pk}"
        self.scan_url = f"/q/{self.computer.pk}/"

    def payload(self, **extra):
        return {
            "building": "C",
            "floor": "1",
            "room": self.room.pk,
            "workstation": self.computer.workstation_id,
            "equipment": self.computer.pk,
            "category": self.category.pk,
            "description": "Компьютер қосылмайды",
            **extra,
        }

    @unittest.skipUnless(zxingcpp, "zxing-cpp орнатылмаған")
    def test_room_and_equipment_png_decode_to_public_links(self):
        room = self.client.get("/p/C-101/qr.png?download=1")
        self.assertEqual(room["Content-Disposition"], 'attachment; filename="CampusService-C-101.png"')
        self.assertEqual(decode(room.content), f"{PUBLIC}/p/C-101/")

        device = self.client.get(f"/q/{self.computer.pk}/qr.png")
        self.assertEqual(decode(device.content), f"{PUBLIC}{self.scan_url}")
        self.assertEqual(self.client.get(f"/q/{self.computer.pk}/qr.svg")["Content-Type"], "image/svg+xml")

    def test_every_device_has_its_own_link(self):
        devices = qr.room_devices(self.room)
        self.assertEqual(len(devices), Equipment.objects.active().filter(room=self.room).count())
        self.assertEqual(len({qr.equipment_path(item) for item in devices}), len(devices))
        self.assertIn("Компьютер №7", [item.public_name for item in devices])
        self.assertIn("Монитор №7", [item.public_name for item in devices])

    def test_passport_shows_buttons_without_inventory_numbers(self):
        for role in (None, Role.STUDENT, Role.TEACHER):
            if role:
                self.client.force_login(make_user(role))
            response = self.client.get("/p/C-101/")
            self.assertContains(response, "QR-кодты көрсету")
            self.assertContains(response, 'data-testid="room-qr-button"')
            self.assertContains(response, f'data-testid="device-qr-{self.computer.pk}"')
            self.assertNotContains(response, "NUR-C101")
            self.assertNotContains(response, 'data-testid="labels-link"')

    def test_scan_prefills_form_for_student_and_teacher(self):
        for role in (Role.STUDENT, Role.TEACHER):
            self.client.force_login(make_user(role))
            self.assertRedirects(self.client.get(self.scan_url), self.form_url, fetch_redirect_response=False)
            response = self.client.get(self.form_url)
            form = response.context["form"]
            self.assertEqual(form.device, self.computer)
            self.assertEqual(form.initial["building"], "C")
            self.assertEqual(form.initial["floor"], 1)
            self.assertEqual(form.initial["room"], self.room.pk)
            self.assertEqual(form.initial["workstation"], self.computer.workstation_id)
            self.assertContains(response, "Компьютер №7")
            self.assertNotContains(response, "NUR-C101")

    def test_login_returns_to_the_scanned_device(self):
        make_user(Role.STUDENT, email="s@nur.example")
        step = self.client.get(self.scan_url)
        login = self.client.get(step["Location"])
        self.assertIn("/login/", login["Location"].replace("accounts", ""))
        page = self.client.get(login["Location"])
        next_url = page.context["next"]
        self.assertEqual(next_url, self.form_url)
        response = self.client.post(
            login["Location"], {"username": "s@nur.example", "password": PASSWORD, "next": next_url}
        )
        self.assertRedirects(response, self.form_url, fetch_redirect_response=False)

    @override_settings(EMAIL_VERIFICATION_REQUIRED=True)
    def test_registration_with_email_code_returns_to_the_scanned_device(self):
        self.client.post(
            reverse("register"),
            {
                "first_name": "Жаңа",
                "last_name": "Студент",
                "email": "new@nur.example",
                "password1": PASSWORD,
                "password2": PASSWORD,
                "next": self.form_url,
            },
        )
        response = self.client.post(reverse("verify_email"), {"code": latest_code("new@nur.example")})
        self.assertRedirects(response, self.form_url, fetch_redirect_response=False)

    def test_ticket_keeps_equipment_and_staff_see_it(self):
        student = make_user(Role.STUDENT)
        self.client.force_login(student)
        response = self.client.post(reverse("ticket_create"), self.payload())
        ticket = Ticket.objects.get(author=student)
        self.assertEqual(ticket.equipment, self.computer)
        self.assertEqual(ticket.workstation, self.computer.workstation)
        detail = reverse("ticket_detail", args=[ticket.pk])
        self.assertRedirects(response, detail, fetch_redirect_response=False)
        self.assertNotContains(self.client.get(detail), "NUR-C101")

        admin = make_user(Role.ADMIN)
        specialist = make_user(Role.IT_SPECIALIST)
        services.assign(ticket, specialist, admin)
        for user in (admin, specialist):
            self.client.force_login(user)
            page = self.client.get(detail)
            self.assertContains(page, "Компьютер №7")
            self.assertContains(page, "NUR-C101-PC07-PC")
            self.assertRedirects(
                self.client.get(self.scan_url),
                f"{reverse('queue')}?view=open&room={self.room.pk}",
                fetch_redirect_response=False,
            )

    def test_ticket_with_photo(self):
        student = make_user(Role.STUDENT)
        self.client.force_login(student)
        image = io.BytesIO()
        Image.new("RGB", (40, 40), "red").save(image, "PNG")
        image.seek(0)
        image.name = "photo.png"
        with self.settings(STORAGES=_memory_storages()):
            self.client.post(reverse("ticket_create"), self.payload(photo=image))
            ticket = Ticket.objects.get(author=student)
            self.assertEqual(ticket.photo.width, 40)

    def test_broken_photo_creates_nothing(self):
        self.client.force_login(make_user(Role.STUDENT))
        broken = io.BytesIO(b"not an image")
        broken.name = "photo.png"
        response = self.client.post(reverse("ticket_create"), self.payload(photo=broken))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Ticket.objects.exists())

    def test_server_rejects_mismatched_equipment(self):
        self.client.force_login(make_user(Role.STUDENT))
        other = Room.objects.get(building__code="C", number="102")
        for change in (
            {"room": other.pk, "workstation": ""},
            {"workstation": ""},
            {"equipment": "999999"},
            {"equipment": "abc"},
        ):
            response = self.client.post(reverse("ticket_create"), self.payload(**change))
            self.assertEqual(response.status_code, 200)
        self.assertFalse(Ticket.objects.exists())

    def test_inactive_equipment_is_not_offered(self):
        self.client.force_login(make_user(Role.STUDENT))
        Equipment.objects.filter(pk=self.computer.pk).update(is_active=False)
        self.assertEqual(self.client.get(self.scan_url).status_code, 404)
        self.assertEqual(self.client.get(f"/q/{self.computer.pk}/qr.png").status_code, 404)
        self.assertIsNone(self.client.get(self.form_url).context["form"].device)
        self.client.post(reverse("ticket_create"), self.payload())
        self.assertFalse(Ticket.objects.exists())

    def test_labels_are_admin_only_and_decodable(self):
        url = reverse("equipment_labels", args=["C-101"])
        for role in (Role.STUDENT, Role.TEACHER, Role.IT_SPECIALIST):
            self.client.force_login(make_user(role))
            self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(make_user(Role.ADMIN))
        response = self.client.get(url)
        html = response.content.decode()
        self.assertEqual(html.count('class="label"'), Equipment.objects.active().filter(room=self.room).count())
        self.assertContains(response, "Ақауды хабарлау үшін сканерлеңіз")
        self.assertContains(response, "Компьютер №7")
        self.assertNotContains(response, "NUR-C101")
        self.assertIn(f"{PUBLIC}{self.scan_url}", re.findall(r'data-url="([^"]+)"', html))


def _memory_storages():
    from django.conf import settings

    return {**settings.STORAGES, "ticket_photos": {"BACKEND": "django.core.files.storage.InMemoryStorage"}}
