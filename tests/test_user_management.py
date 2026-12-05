"""Пайдаланушылар және рөлдер: іздеу, сүзгілер, бұғаттау, бұғаттан шығару, жабу, аудит, қорғаныс."""
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import AccountAction, AccountStatus, Profile, Role
from campus.models import IssueCategory, Room
from tickets import services as ticket_services
from tickets.models import HistoryKind, Status, Ticket

from .helpers import PASSWORD, latest_code, make_user

User = get_user_model()


class Base(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, email="admin@nur.example", first_name="Әкім", last_name="Әкімов")
        self.student = make_user(Role.STUDENT, email="aru@nur.example", first_name="Аружан", last_name="Серікова")
        self.teacher = make_user(Role.TEACHER, email="teacher@nur.example", first_name="Ерлан", last_name="Оспанов")
        self.it = make_user(Role.IT_SPECIALIST, email="it@nur.example", first_name="Нұрлан", last_name="Омаров")
        self.it2 = make_user(Role.IT_SPECIALIST, email="it2@nur.example", first_name="Дана", last_name="Сапарова")
        self.room = Room.objects.get(building__code="C", number="101")
        self.category = IssueCategory.objects.get(code="computer")
        self.client.force_login(self.admin)

    def ticket(self, author=None):
        return ticket_services.create_ticket(author or self.student, self.room, self.category, "Проектор істемейді")

    def post(self, name, user, data=None):
        return self.client.post(reverse(name, args=[user.pk]), data or {})

    def logged_in_client(self, user):
        client = Client()
        self.assertTrue(client.login(username=user.username, password=PASSWORD))
        self.assertEqual(client.get(reverse("dashboard")).status_code, 200)
        return client

    def status(self, user):
        return Profile.objects.get(user=user).status


class ListTests(Base):
    def test_admin_sees_all_roles_with_search_and_filters(self):
        response = self.client.get(reverse("user_list"))
        for person in (self.student, self.teacher, self.it):
            self.assertContains(response, person.email)
        self.assertContains(self.client.get(reverse("user_list"), {"q": "Серік"}), "aru@nur.example")
        self.assertNotContains(self.client.get(reverse("user_list"), {"q": "Серік"}), "teacher@nur.example")
        self.assertContains(self.client.get(reverse("user_list"), {"q": "it2@nur"}), "Дана Сапарова")
        by_role = self.client.get(reverse("user_list"), {"role": Role.TEACHER})
        self.assertContains(by_role, "teacher@nur.example")
        self.assertNotContains(by_role, "aru@nur.example")
        self.post("account_block", self.teacher)
        blocked = self.client.get(reverse("user_list"), {"status": AccountStatus.BLOCKED})
        self.assertContains(blocked, "teacher@nur.example")
        self.assertNotContains(blocked, "aru@nur.example")
        self.assertContains(blocked, "Бұғатталған")

    def test_pages_are_admin_only(self):
        for role_user in (self.student, self.teacher, self.it):
            client = Client()
            client.force_login(role_user)
            with self.subTest(role=role_user.profile.role):
                self.assertEqual(client.get(reverse("user_detail", args=[self.student.pk])).status_code, 403)
                for name in ("account_block", "account_unblock", "account_close", "account_reassign"):
                    self.assertEqual(client.post(reverse(name, args=[self.student.pk])).status_code, 403)
        anonymous = Client()
        self.assertIn(reverse("login"), anonymous.get(reverse("user_detail", args=[self.student.pk]))["Location"])
        self.assertEqual(self.status(self.student), AccountStatus.ACTIVE)


class BlockTests(Base):
    def test_block_and_unblock_each_role(self):
        for person in (self.student, self.teacher, self.it):
            with self.subTest(role=person.profile.role):
                other_client = self.logged_in_client(person)
                response = self.post("account_block", person, {"reason": "Тексеру"})
                self.assertRedirects(response, reverse("user_detail", args=[person.pk]))
                person.refresh_from_db()
                self.assertEqual((self.status(person), person.is_active), (AccountStatus.BLOCKED, False))
                # Белсенді сессия жойылды: келесі сұрау кіру бетіне жібереді.
                self.assertIn(reverse("login"), other_client.get(reverse("dashboard"))["Location"])
                self.assertFalse(Client().login(username=person.username, password=PASSWORD))

                self.assertRedirects(self.post("account_unblock", person), reverse("user_detail", args=[person.pk]))
                person.refresh_from_db()
                self.assertEqual((self.status(person), person.is_active), (AccountStatus.ACTIVE, True))
                self.assertTrue(Client().login(username=person.username, password=PASSWORD))
        actions = AccountAction.objects.filter(actor=self.admin)
        self.assertEqual(actions.filter(action="block").count(), 3)
        self.assertEqual(actions.filter(action="unblock").count(), 3)
        first = actions.filter(user=self.student, action="block").get()
        self.assertEqual((first.reason, first.email_snapshot, first.role_snapshot), ("Тексеру", "aru@nur.example", Role.STUDENT))

    def test_sessions_are_removed_from_the_database(self):
        self.logged_in_client(self.student)
        self.logged_in_client(self.student)
        before = Session.objects.count()
        self.post("account_block", self.student)
        self.assertEqual(Session.objects.count(), before - 2)

    def test_blocked_user_keeps_requests(self):
        ticket = self.ticket()
        self.post("account_block", self.student)
        self.assertTrue(Ticket.objects.filter(pk=ticket.pk, author=self.student).exists())

    def test_cannot_block_twice_or_unblock_active(self):
        self.post("account_block", self.student)
        self.assertEqual(self.post("account_block", self.student).status_code, 422)
        self.assertEqual(self.post("account_unblock", self.teacher).status_code, 422)


class CloseTests(Base):
    def close(self, user, **data):
        payload = {"reason": "Оқудан шығарылды", "confirm": "on"}
        payload.update(data)
        return self.post("account_close", user, payload)

    def test_reason_and_confirmation_are_required(self):
        self.assertEqual(self.close(self.student, reason="  ").status_code, 400)
        self.assertEqual(self.close(self.student, confirm="").status_code, 400)
        self.assertEqual(self.status(self.student), AccountStatus.ACTIVE)
        self.assertContains(self.close(self.student, reason=""), "Аккаунтты жабу себебін жазыңыз.", status_code=400)

    def test_close_each_role_frees_email_and_nickname(self):
        for person in (self.student, self.teacher, self.it):
            with self.subTest(role=person.profile.role):
                Profile.objects.filter(user=person).update(nickname=f"nick_{person.pk}", nickname_key=f"nick_{person.pk}")
                email = person.email
                other_client = self.logged_in_client(person)
                self.assertRedirects(self.close(person), reverse("user_detail", args=[person.pk]))
                person.refresh_from_db()
                profile = Profile.objects.get(user=person)
                self.assertEqual(profile.status, AccountStatus.CLOSED)
                self.assertFalse(person.is_active)
                self.assertFalse(person.has_usable_password())
                self.assertNotEqual(person.email, email)
                self.assertTrue(person.email.endswith("@closed.invalid"))
                self.assertEqual((profile.nickname, profile.nickname_key), ("", None))
                self.assertIn(reverse("login"), other_client.get(reverse("dashboard"))["Location"])
                audit = AccountAction.objects.get(user=person, action="close")
                self.assertEqual((audit.actor, audit.reason, audit.email_snapshot), (self.admin, "Оқудан шығарылды", email))
                # Никнейм босатылды: басқа адам оны ала алады.
                Profile.objects.filter(user=self.it2).update(nickname=f"nick_{person.pk}", nickname_key=f"nick_{person.pk}")

    def test_closed_account_cannot_be_reopened_or_changed(self):
        self.close(self.student)
        self.assertEqual(self.post("account_unblock", self.student).status_code, 422)
        self.assertEqual(self.close(self.student).status_code, 422)
        self.post("change_role", self.student, {"role": Role.TEACHER})
        self.assertEqual(Profile.objects.get(user=self.student).role, Role.STUDENT)

    def test_registration_with_same_email_creates_a_new_student(self):
        old_ticket = self.ticket()
        self.close(self.student)
        client = Client()
        response = client.post(reverse("register"), {
            "first_name": "Аружан", "last_name": "Серікова", "email": "aru@nur.example",
            "password1": "Nur-new-Passw0rd!", "password2": "Nur-new-Passw0rd!",
        })
        self.assertEqual(response.status_code, 302)
        new = User.objects.get(username="aru@nur.example")
        client.post(reverse("verify_email"), {"code": latest_code("aru@nur.example")})
        self.assertNotEqual(new.pk, self.student.pk)
        self.assertEqual((new.profile.role, new.profile.status), (Role.STUDENT, AccountStatus.ACTIVE))
        # Ескі өтінім сақталған, бірақ жаңа аккаунтқа көрінбейді.
        self.assertTrue(Ticket.objects.filter(pk=old_ticket.pk, author=self.student).exists())
        self.assertNotContains(client.get(reverse("my_tickets")), old_ticket.number)
        self.assertEqual(client.get(reverse("ticket_detail", args=[old_ticket.pk])).status_code, 403)
        self.assertFalse(Client().login(username=self.student.username, password=PASSWORD))

    def test_old_requests_and_audit_are_kept(self):
        ticket = self.ticket()
        self.close(self.student)
        ticket.refresh_from_db()
        self.assertEqual(ticket.author_id, self.student.pk)
        self.client.force_login(self.it)
        self.assertContains(self.client.get(reverse("ticket_detail", args=[ticket.pk])), "Аружан Серікова")
        self.client.force_login(self.admin)
        page = self.client.get(reverse("user_detail", args=[self.student.pk]))
        self.assertContains(page, "Оқудан шығарылды")
        self.assertContains(page, "aru@nur.example")


class SpecialistTests(Base):
    def setUp(self):
        super().setUp()
        self.assigned = self.ticket()
        ticket_services.assign(self.assigned, self.it, self.admin)
        self.in_progress = self.ticket()
        ticket_services.assign(self.in_progress, self.it, self.admin)
        ticket_services.start(self.in_progress, self.it)
        self.closed = self.ticket()
        ticket_services.assign(self.closed, self.it, self.admin)
        ticket_services.start(self.closed, self.it)
        ticket_services.solve(self.closed, self.it, "Ауыстырылды")
        ticket_services.confirm(self.closed, self.student)

    def test_open_requests_block_actions_until_reassigned(self):
        page = self.client.get(reverse("user_detail", args=[self.it.pk]))
        self.assertContains(page, self.assigned.number)
        self.assertContains(page, self.in_progress.number)
        self.assertNotContains(page, self.closed.number)
        self.assertEqual(self.post("account_block", self.it).status_code, 422)
        self.assertEqual(self.post("account_close", self.it, {"reason": "x", "confirm": "on"}).status_code, 422)
        self.post("change_role", self.it, {"role": Role.STUDENT})
        self.assertEqual(Profile.objects.get(user=self.it).role, Role.IT_SPECIALIST)
        self.assertEqual(self.status(self.it), AccountStatus.ACTIVE)

        # Біреуін жеке, қалғанын бірден қайта тағайындау; мәртебелер өзгермейді.
        self.post("account_reassign", self.it, {"specialist": self.it2.pk, "ticket": self.assigned.pk})
        self.post("account_reassign", self.it, {"specialist": self.it2.pk})
        for ticket, status in ((self.assigned, Status.ASSIGNED), (self.in_progress, Status.IN_PROGRESS)):
            ticket.refresh_from_db()
            self.assertEqual((ticket.assignee, ticket.status), (self.it2, status))
            entry = ticket.history.filter(kind=HistoryKind.ASSIGNED).last()
            self.assertEqual((entry.old_assignee, entry.new_assignee, entry.actor), (self.it, self.it2, self.admin))
        self.closed.refresh_from_db()
        self.assertEqual(self.closed.assignee, self.it)  # жабылған өтінім өзгермейді

        self.assertRedirects(self.post("account_block", self.it), reverse("user_detail", args=[self.it.pk]))
        self.assertEqual(self.status(self.it), AccountStatus.BLOCKED)

    def test_cannot_reassign_to_blocked_or_closed_specialist(self):
        third = make_user(Role.IT_SPECIALIST, email="it3@nur.example")
        self.post("account_block", third)
        response = self.post("account_reassign", self.it, {"specialist": third.pk})
        self.assertEqual(response.status_code, 422)
        self.assigned.refresh_from_db()
        self.assertEqual(self.assigned.assignee, self.it)

    def test_blocked_and_closed_specialists_leave_the_assignment_list(self):
        third = make_user(Role.IT_SPECIALIST, email="it3@nur.example")
        fourth = make_user(Role.IT_SPECIALIST, email="it4@nur.example")
        self.post("account_block", third)
        self.post("account_close", fourth, {"reason": "Жұмыстан кетті", "confirm": "on"})
        specialists = set(ticket_services.active_specialists())
        self.assertIn(self.it2, specialists)
        self.assertNotIn(third, specialists)
        self.assertNotIn(fourth, specialists)
        fresh = self.ticket()
        page = self.client.get(reverse("ticket_detail", args=[fresh.pk]))
        self.assertContains(page, "Дана Сапарова")
        self.assertNotContains(page, "it3@nur.example")
        # Сервер да тексереді: бұғатталған маманға тағайындау — 422.
        response = self.client.post(reverse("ticket_assign", args=[fresh.pk]), {"specialist": third.pk})
        self.assertEqual(response.status_code, 422)


class ProtectionTests(Base):
    def test_admin_cannot_act_on_self_or_other_admins(self):
        other_admin = make_user(Role.ADMIN, email="admin2@nur.example")
        for target in (self.admin, other_admin):
            with self.subTest(target=target.email):
                for name, data in (("account_block", {}), ("account_unblock", {}), ("account_close", {"reason": "x", "confirm": "on"}),
                                   ("account_reassign", {"specialist": self.it2.pk})):
                    self.assertEqual(self.post(name, target, data).status_code, 403)
                target.refresh_from_db()
                self.assertTrue(target.is_active)
                self.assertEqual(self.status(target), AccountStatus.ACTIVE)
        self.assertFalse(AccountAction.objects.exists())
        page = self.client.get(reverse("user_detail", args=[other_admin.pk]))
        self.assertContains(page, "Әкімші аккаунттары қорғалған")
        self.assertNotContains(page, reverse("account_block", args=[other_admin.pk]))
        own = self.client.get(reverse("user_detail", args=[self.admin.pk]))
        self.assertContains(own, "Өз аккаунтыңызды бұғаттауға")

    def test_superuser_is_protected(self):
        root = User.objects.create_superuser("root@nur.example", "root@nur.example", PASSWORD)
        self.assertEqual(self.post("account_block", root).status_code, 403)

    def test_service_layer_checks_rights(self):
        from django.core.exceptions import PermissionDenied

        from accounts import lifecycle

        with self.assertRaises(PermissionDenied):
            lifecycle.block_account(self.student, self.teacher)
        with self.assertRaises(PermissionDenied):
            lifecycle.close_account(self.admin, self.admin, "x")

    def test_role_change_is_reused_from_detail_page(self):
        page = self.client.get(reverse("user_detail", args=[self.student.pk]))
        self.assertContains(page, reverse("change_role", args=[self.student.pk]))
        self.post("change_role", self.student, {"role": Role.TEACHER, "next": reverse("user_detail", args=[self.student.pk])})
        self.assertEqual(Profile.objects.get(user=self.student).role, Role.TEACHER)

    def test_unsafe_next_is_ignored(self):
        response = self.post("change_role", self.student, {"role": Role.TEACHER, "next": "https://evil.example/"})
        self.assertEqual(response["Location"], reverse("user_list"))
