"""2-кезең: тіркелу, кіру, шығу (CS-01) және рөлдер ережесі (CS-02, NFR-06, NFR-07)."""
from io import StringIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import Profile, Role, RoleChange
from accounts.services import DIRECTORY_ADMINS_GROUP, set_role

from .helpers import PASSWORD, make_user

User = get_user_model()

VALID = {
    "first_name": "Айгерім",
    "last_name": "Сәрсенова",
    "email": "Aigerim.Sarsenova@Nur.example",
    "password1": "Kok-tobe-2026",
    "password2": "Kok-tobe-2026",
}


class RegistrationTests(TestCase):
    def test_registration_creates_student_waiting_for_email_code(self):
        response = self.client.post(reverse("register"), VALID)

        # 3-кезең: жаңа аккаунт email кодпен расталғанша кірмейді.
        self.assertRedirects(response, reverse("verify_email"))
        user = User.objects.get()
        self.assertEqual(user.username, "aigerim.sarsenova@nur.example")
        self.assertEqual(user.email, "aigerim.sarsenova@nur.example")
        self.assertEqual(user.profile.role, Role.STUDENT)
        self.assertTrue(user.profile.email_verification_required)
        self.assertFalse(user.is_staff)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_password_is_stored_as_argon2_hash(self):
        self.client.post(reverse("register"), VALID)

        user = User.objects.get()
        self.assertTrue(user.password.startswith("argon2$argon2id$"))
        self.assertNotIn(VALID["password1"], user.password)

    def test_role_sent_by_client_is_ignored(self):
        for field in ("role", "profile-role", "is_staff", "is_superuser"):
            with self.subTest(field=field):
                User.objects.all().delete()
                data = dict(VALID, **{field: "admin" if field.endswith("role") else "on"})
                self.client.post(reverse("register"), data)
                user = User.objects.get()
                self.assertEqual(user.profile.role, Role.STUDENT)
                self.assertFalse(user.is_staff)
                self.assertFalse(user.is_superuser)
                self.client.logout()

    def test_duplicate_email_is_rejected_case_insensitively(self):
        make_user(email="aigerim.sarsenova@nur.example")

        response = self.client.post(reverse("register"), VALID)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Бұл email-мен тіркелген есептік жазба бар.")
        self.assertEqual(User.objects.count(), 1)

    def test_password_rules_are_shown_in_kazakh(self):
        cases = {
            "1234567890": "Құпиясөз тек цифрлардан тұра алмайды.",
            "Ab1-x": "Құпиясөзде кемінде 8 таңба болуы керек.",
            "password123": "Бұл құпиясөз тым кең таралған.",
        }
        for password, message in cases.items():
            with self.subTest(password=password):
                data = dict(VALID, password1=password, password2=password)
                response = self.client.post(reverse("register"), data)
                self.assertContains(response, message)
        self.assertFalse(User.objects.exists())

    def test_mismatched_passwords(self):
        response = self.client.post(reverse("register"), dict(VALID, password2="Other-pass-2026"))

        self.assertContains(response, "Құпиясөздер сәйкес келмейді.")
        self.assertFalse(User.objects.exists())

    def test_required_fields_errors_are_translated(self):
        for lang, message in (
            ("kk", "Бұл өрісті толтыру міндетті."),
            ("ru", "Это поле обязательно."),
            ("en", "This field is required."),
        ):
            with self.subTest(lang=lang):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.post(reverse("register"), {})
                self.assertContains(response, message, count=5)

    def test_authenticated_user_is_sent_to_cabinet(self):
        self.client.force_login(make_user())

        self.assertRedirects(self.client.get(reverse("register")), reverse("dashboard"))
        self.assertRedirects(self.client.get(reverse("login")), reverse("dashboard"))


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = make_user(email="student@nur.example")

    def test_login_with_correct_credentials(self):
        response = self.client.post(
            reverse("login"), {"username": "Student@Nur.example", "password": PASSWORD}
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_login_redirects_to_requested_page(self):
        response = self.client.post(
            reverse("login") + "?next=/rooms/",
            {"username": "student@nur.example", "password": PASSWORD, "next": "/rooms/"},
        )

        self.assertRedirects(response, "/rooms/")

    def test_wrong_password_and_unknown_email_give_the_same_error(self):
        wrong_password = self.client.post(
            reverse("login"), {"username": "student@nur.example", "password": "wrong-password"}
        )
        unknown_email = self.client.post(
            reverse("login"), {"username": "nobody@nur.example", "password": "wrong-password"}
        )

        for response in (wrong_password, unknown_email):
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Email немесе құпиясөз қате.")
            self.assertNotIn("_auth_user_id", self.client.session)

    def test_inactive_user_cannot_log_in(self):
        self.user.is_active = False
        self.user.save()

        response = self.client.post(
            reverse("login"), {"username": "student@nur.example", "password": PASSWORD}
        )

        self.assertContains(response, "Email немесе құпиясөз қате.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)

        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("home"))
        self.assertNotIn("_auth_user_id", self.client.session)


class RoleRulesTests(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN)
        self.student = make_user(Role.STUDENT)

    def test_every_new_user_gets_a_student_profile(self):
        user = User.objects.create_user(username="new@nur.example", password=PASSWORD)

        self.assertEqual(Profile.objects.get(user=user).role, Role.STUDENT)

    def test_admin_assigns_roles_with_audit(self):
        for role in (Role.TEACHER, Role.IT_SPECIALIST, Role.ADMIN, Role.STUDENT):
            with self.subTest(role=role):
                before = self.student.profile.role
                self.assertTrue(set_role(self.student, role, actor=self.admin))
                self.student.refresh_from_db()
                self.assertEqual(self.student.profile.role, role)
                change = RoleChange.objects.filter(user=self.student).first()
                self.assertEqual(
                    (change.old_role, change.new_role, change.changed_by), (before, role, self.admin)
                )
                self.assertIsNotNone(change.changed_at)

    def test_admin_role_grants_and_revokes_directory_access(self):
        set_role(self.student, Role.ADMIN, actor=self.admin)
        self.student.refresh_from_db()
        self.assertTrue(self.student.is_staff)
        self.assertTrue(self.student.groups.filter(name=DIRECTORY_ADMINS_GROUP).exists())

        set_role(self.student, Role.TEACHER, actor=self.admin)
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_staff)
        self.assertFalse(self.student.groups.exists())

    def test_non_admins_cannot_assign_roles(self):
        for role in (Role.STUDENT, Role.TEACHER, Role.IT_SPECIALIST):
            with self.subTest(actor_role=role):
                actor = make_user(role, email=f"actor-{role}@nur.example")
                with self.assertRaises(PermissionDenied):
                    set_role(self.student, Role.ADMIN, actor=actor)
        self.student.refresh_from_db()
        self.assertEqual(self.student.profile.role, Role.STUDENT)

    def test_admin_cannot_change_own_role(self):
        with self.assertRaises(PermissionDenied):
            set_role(self.admin, Role.STUDENT, actor=self.admin)

        self.client.force_login(self.admin)
        response = self.client.post(reverse("change_role", args=[self.admin.pk]), {"role": "student"})

        self.assertEqual(response.status_code, 403)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.profile.role, Role.ADMIN)

    def test_unknown_role_is_rejected(self):
        self.client.force_login(self.admin)
        audit_before = RoleChange.objects.count()

        self.client.post(reverse("change_role", args=[self.student.pk]), {"role": "superuser"})

        self.student.refresh_from_db()
        self.assertEqual(self.student.profile.role, Role.STUDENT)
        self.assertEqual(RoleChange.objects.count(), audit_before)

    def test_new_role_applies_on_next_request(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("user_list")).status_code, 403)

        set_role(self.student, Role.ADMIN, actor=self.admin)

        self.assertEqual(self.client.get(reverse("user_list")).status_code, 200)

    def test_first_admin_is_appointed_from_command_line(self):
        out = StringIO()
        call_command("set_role", "STUDENT@nur.example", "admin", stdout=out)

        self.student.refresh_from_db()
        self.assertEqual(self.student.profile.role, Role.ADMIN)
        change = RoleChange.objects.filter(user=self.student).first()
        self.assertIsNone(change.changed_by)


class DemoUsersCommandTests(TestCase):
    def test_creates_one_account_per_role(self):
        call_command("create_demo_users", password="Demo-pass-2026", stdout=StringIO())

        roles = sorted(Profile.objects.values_list("role", flat=True))
        self.assertEqual(roles, sorted(Role.values))
        self.assertTrue(self.client.login(username="it@nur.example", password="Demo-pass-2026"))

    def test_password_is_required(self):
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command("create_demo_users", password="", stdout=StringIO())


class AuthPageTests(TestCase):
    def test_login_page_is_kazakh_by_default_and_translated(self):
        for lang, title in (
            (None, "CampusService жүйесіне кіру"),
            ("ru", "Вход в CampusService"),
            ("en", "Log in to CampusService"),
        ):
            with self.subTest(lang=lang):
                if lang:
                    self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
                response = self.client.get(reverse("login"), HTTP_ACCEPT_LANGUAGE="ru")
                self.assertContains(response, f'<html lang="{lang or 'kk'}">')
                self.assertContains(response, title)

    def test_auth_pages_have_brain_canvas_and_mobile_friendly_fields(self):
        for name in ("login", "register"):
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertContains(response, '<canvas class="brain-canvas" aria-hidden="true">')
                self.assertContains(response, "/static/js/brain.")
                self.assertContains(response, 'type="email"')
                self.assertContains(response, 'autocomplete="')
        self.assertContains(self.client.get(reverse("register")), 'autocomplete="new-password"')
