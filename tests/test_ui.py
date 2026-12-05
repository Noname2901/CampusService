"""Редизайн: қосымша қабығы, рөлдер бойынша кабинет және кезек көріністері.

Кабинеттегі сандар мен тізімдер дерекқордан алынады және рөл құқықтарын сақтайды.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone, translation

from accounts.models import Role
from campus.models import IssueCategory, Room
from tickets import services
from tickets.models import Status, Ticket
from tickets.templatetags.ticket_tags import age

from .helpers import make_user


class Data(TestCase):
    def setUp(self):
        self.student = make_user(Role.STUDENT, email="student@nur.example")
        self.other = make_user(Role.STUDENT, email="other@nur.example")
        self.teacher = make_user(Role.TEACHER)
        self.it = make_user(Role.IT_SPECIALIST)
        self.it2 = make_user(Role.IT_SPECIALIST, email="it2@nur.example")
        self.admin = make_user(Role.ADMIN)
        self.room = Room.objects.get(building__code="C", number="101")
        self.category = IssueCategory.objects.get(code="computer")

        self.new_own = self.ticket(self.student)
        self.new_other = self.ticket(self.other)
        self.assigned_it = self.ticket(self.other, Status.ASSIGNED, self.it)
        self.progress_it2 = self.ticket(self.teacher, Status.IN_PROGRESS, self.it2)
        self.solved_own = self.ticket(self.student, Status.SOLVED, self.it)
        self.closed_own = self.ticket(self.student, Status.CLOSED, self.it)

    def ticket(self, author, status=Status.NEW, specialist=None):
        t = services.create_ticket(author, self.room, self.category, f"Тест {author.email} {status}")
        if status == Status.NEW:
            return t
        services.assign(t, specialist, self.admin)
        if status == Status.ASSIGNED:
            return t
        services.start(t, specialist)
        if status == Status.IN_PROGRESS:
            return t
        services.solve(t, specialist, "Шешілді")
        if status == Status.SOLVED:
            return t
        services.confirm(t, author)
        return t

    def board(self, user):
        self.client.force_login(user)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        return response, response.context["board"]


class AdminDashboardTests(Data):
    def test_counts_and_lists_come_from_the_database(self):
        response, board = self.board(self.admin)

        self.assertEqual(board["counts"]["unassigned"], Ticket.objects.filter(status=Status.NEW).count())
        self.assertEqual(board["counts"]["unassigned"], 2)
        self.assertEqual(board["counts"]["new_today"], 6)
        self.assertEqual(board["counts"]["in_work"], 2)
        self.assertEqual(board["counts"]["awaiting"], 1)
        # Тағайындалмағандар ең ескісінен бастап.
        self.assertEqual([t.pk for t in board["unassigned"]], [self.new_own.pk, self.new_other.pk])
        self.assertEqual(board["recent"][0].pk, self.closed_own.pk)
        self.assertContains(response, 'data-metric="unassigned">2<')

    def test_queue_is_the_main_action(self):
        response, _ = self.board(self.admin)
        self.assertContains(response, 'class="btn btn-accent btn-lg focus-cta" href="/requests/queue/?view=unassigned"')

    def test_empty_unassigned_list_offers_next_action(self):
        Ticket.objects.filter(status=Status.NEW).update(status=Status.CLOSED)
        response, board = self.board(self.admin)
        self.assertEqual(board["unassigned"], [])
        self.assertContains(response, "Барлық өтінімге маман тағайындалған.")


class SpecialistDashboardTests(Data):
    def test_only_own_assigned_requests_first(self):
        response, board = self.board(self.it)

        self.assertEqual([t.pk for t in board["assigned"]], [self.assigned_it.pk])
        self.assertEqual(board["counts"], {"to_start": 1, "in_progress": 0, "awaiting": 1, "queue_new": 2})
        self.assertNotContains(response, self.progress_it2.number)

    def test_empty_state(self):
        Ticket.objects.filter(assignee=self.it).update(status=Status.CLOSED)
        response, board = self.board(self.it)
        self.assertEqual(board["assigned"], [])
        self.assertContains(response, "Сізге тағайындалған ашық өтінім жоқ.")
        self.assertContains(response, f'class="btn btn-secondary btn-sm" href="{reverse("queue")}"')

    def test_wide_layout_without_duplicate_focus_block(self):
        response, board = self.board(self.it)
        self.assertContains(response, 'class="page page-wide has-bottom-nav"')
        self.assertNotContains(response, 'class="focus')
        self.assertContains(response, 'class="stat-tile"', count=4)
        queue = reverse("queue")
        self.assertContains(response, f'href="{queue}?view=open"')
        self.assertContains(response, f'href="{queue}?view=mine"')
        # Кезектегі жаңа өтінімдер: маман барлығын көреді (тек оқу).
        self.assertEqual({t.pk for t in board["queue_latest"]}, {self.new_own.pk, self.new_other.pk})

    def test_bottom_nav_only_for_it_specialist(self):
        for user, visible in ((self.it, True), (self.admin, False), (self.student, False)):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                response = self.client.get(reverse("dashboard"))
                (self.assertContains if visible else self.assertNotContains)(response, 'class="bottom-nav"')
                if not visible:
                    self.assertNotContains(response, "page-wide")


class ReporterDashboardTests(Data):
    def test_student_sees_only_own_requests(self):
        response, board = self.board(self.student)

        self.assertEqual(board["counts"], {"open": 1, "awaiting": 1, "closed": 1, "total": 3})
        self.assertEqual([t.pk for t in board["needs_action"]], [self.solved_own.pk])
        self.assertEqual({t.pk for t in board["recent"]}, {self.new_own.pk, self.closed_own.pk})
        for foreign in (self.new_other, self.assigned_it, self.progress_it2):
            self.assertNotContains(response, foreign.number)
        self.assertContains(response, reverse("ticket_create"))

    def test_teacher_dashboard(self):
        response, board = self.board(self.teacher)
        self.assertEqual(board["counts"]["open"], 1)
        self.assertEqual([t.pk for t in board["recent"]], [self.progress_it2.pk])

    def test_empty_state_offers_report_button(self):
        newcomer = make_user(Role.STUDENT, email="new@nur.example")
        response, board = self.board(newcomer)
        self.assertEqual(board["counts"]["total"], 0)
        self.assertContains(response, "Сіз әлі өтінім жібермегенсіз.")
        self.assertContains(response, 'class="btn btn-primary" href="/requests/new/"')


class NavigationTests(Data):
    def test_sidebar_marks_active_section_and_counts(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("queue"))
        self.assertContains(response, 'id="sidebar"')
        self.assertContains(response, 'href="/requests/queue/" aria-current="page"')
        self.assertEqual(response.context["nav_counts"], {"queue": 2})
        self.assertContains(response, 'aria-controls="sidebar" aria-expanded="false"')

    def test_role_specific_badges(self):
        self.client.force_login(self.it)
        self.assertEqual(self.client.get(reverse("dashboard")).context["nav_counts"], {"queue": 1})
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("dashboard")).context["nav_counts"], {"awaiting": 1})

    def test_admin_links_only_for_admin(self):
        for user, visible in ((self.admin, True), (self.it, False), (self.student, False)):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                response = self.client.get(reverse("dashboard"))
                (self.assertContains if visible else self.assertNotContains)(response, reverse("report"))

    def test_guests_get_the_public_header(self):
        self.client.logout()
        response = self.client.get(reverse("home"))
        self.assertNotContains(response, 'id="sidebar"')
        self.assertContains(response, 'class="site-header"')
        login = self.client.get(reverse("login"))
        self.assertNotContains(login, 'id="sidebar"')
        self.assertContains(login, "brain-canvas")


class QueueViewTests(Data):
    def view(self, user, **params):
        self.client.force_login(user)
        response = self.client.get(reverse("queue"), params)
        return response, {t.pk for t in response.context["page"].object_list}

    def test_default_view_is_open_requests(self):
        response, pks = self.view(self.admin)
        self.assertEqual(response.context["current_view"], "open")
        self.assertNotIn(self.closed_own.pk, pks)
        self.assertEqual(len(pks), 5)

    def test_view_counts(self):
        response, _ = self.view(self.admin)
        counts = {code: count for code, _, count in response.context["views"]}
        self.assertEqual(counts, {"open": 5, "unassigned": 2, "in_work": 2, "solved": 1, "closed": 1, "all": 6})

    def test_each_view_filters(self):
        expected = {
            "unassigned": {self.new_own.pk, self.new_other.pk},
            "in_work": {self.assigned_it.pk, self.progress_it2.pk},
            "solved": {self.solved_own.pk},
            "closed": {self.closed_own.pk},
        }
        for code, pks in expected.items():
            with self.subTest(view=code):
                self.assertEqual(self.view(self.admin, view=code)[1], pks)

    def test_mine_view_only_for_specialists(self):
        response, pks = self.view(self.it, view="mine")
        self.assertEqual(response.context["current_view"], "mine")
        self.assertEqual(pks, {self.assigned_it.pk, self.solved_own.pk})
        response, _ = self.view(self.admin, view="mine")
        self.assertEqual(response.context["current_view"], "open")

    def test_status_filter_without_view_searches_all(self):
        response, pks = self.view(self.admin, status="closed")
        self.assertEqual(response.context["current_view"], "all")
        self.assertEqual(pks, {self.closed_own.pk})

    def test_unknown_view_falls_back(self):
        response, _ = self.view(self.admin, view="bogus")
        self.assertEqual(response.context["current_view"], "open")


class AgeFilterTests(TestCase):
    def test_compact_age(self):
        now = timezone.now()
        translation.activate("en")
        self.addCleanup(translation.deactivate)
        self.assertEqual(age(now - timedelta(minutes=5)), "5 min")
        self.assertEqual(age(now - timedelta(hours=3)), "3 h")
        self.assertEqual(age(now - timedelta(days=3)), "3 d")
        self.assertEqual(age(None), "")

    def test_compact_age_in_kazakh(self):
        with translation.override("kk"):
            self.assertEqual(age(timezone.now() - timedelta(hours=2)), "2 сағ")
