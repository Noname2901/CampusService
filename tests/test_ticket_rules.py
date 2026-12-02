"""3-кезең: бөтен өтінімге қатынау, тыйым салынған ауысулар, өтінім беру, кезек, хабарламалар, есеп."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.services import set_role
from campus.models import IssueCategory, Room
from tickets import services
from tickets.models import Comment, Notification, Status, Ticket, TicketHistory
from tickets.services import TransitionError

from .helpers import make_user


class Base(TestCase):
    def setUp(self):
        self.author = make_user(Role.STUDENT, email="author@nur.example")
        self.stranger = make_user(Role.STUDENT, email="stranger@nur.example")
        self.teacher = make_user(Role.TEACHER)
        self.it = make_user(Role.IT_SPECIALIST)
        self.other_it = make_user(Role.IT_SPECIALIST, email="it2@nur.example")
        self.admin = make_user(Role.ADMIN)
        self.room = Room.objects.get(building__code="C", number="101")
        self.category = IssueCategory.objects.get(code="computer")

    def new_ticket(self, author=None, room=None):
        return services.create_ticket(author or self.author, room or self.room, self.category, "Тест өтінімі")

    def ticket_in(self, status):
        ticket = self.new_ticket()
        if status == Status.NEW:
            return ticket
        services.assign(ticket, self.it, self.admin)
        if status == Status.ASSIGNED:
            return ticket
        services.start(ticket, self.it)
        if status == Status.IN_PROGRESS:
            return ticket
        services.solve(ticket, self.it, "Шешілді")
        if status == Status.SOLVED:
            return ticket
        services.confirm(ticket, self.author)
        return ticket

    def post_as(self, user, name, ticket, data=None):
        self.client.logout()
        self.client.force_login(user)
        return self.client.post(reverse(name, args=[ticket.pk]), data or {})


class ForeignTicketAccessTests(Base):
    """CS-11, CS-09, CS-13, NFR-05: бөтен өтінімге 403, мазмұны көрсетілмейді, ештеңе өзгермейді."""

    def test_other_reporters_cannot_open_the_card(self):
        ticket = self.new_ticket()
        for user in (self.stranger, self.teacher):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                response = self.client.get(reverse("ticket_detail", args=[ticket.pk]))
                self.assertEqual(response.status_code, 403)
                self.assertNotContains(response, "Тест өтінімі", status_code=403)
                self.assertNotContains(response, ticket.number, status_code=403)

    def test_staff_can_view_any_card(self):
        ticket = self.new_ticket()
        for user in (self.it, self.other_it, self.admin, self.author):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                self.assertEqual(self.client.get(reverse("ticket_detail", args=[ticket.pk])).status_code, 200)

    def test_my_requests_lists_only_own(self):
        own = self.new_ticket()
        foreign = self.new_ticket(author=self.stranger)
        self.client.force_login(self.author)

        page = self.client.get(reverse("my_tickets")).context["page"]

        self.assertEqual([t.pk for t in page.object_list], [own.pk])
        self.assertNotIn(foreign.number, self.client.get(reverse("my_tickets")).content.decode())

    def test_foreign_actions_are_forbidden_and_change_nothing(self):
        solved = self.ticket_in(Status.SOLVED)
        cases = [
            (self.stranger, "ticket_confirm", {}),
            (self.stranger, "ticket_reopen", {"text": "себеп"}),
            (self.stranger, "ticket_comment", {"text": "бөтен"}),
            (self.other_it, "ticket_comment", {"text": "тағайындалмаған маман"}),
            (self.admin, "ticket_confirm", {}),
            (self.it, "ticket_confirm", {}),
            (self.it, "ticket_reopen", {"text": "маман қайта аша алмайды"}),
        ]
        for user, name, data in cases:
            with self.subTest(user=user.email, action=name):
                response = self.post_as(user, name, solved, data)
                self.assertEqual(response.status_code, 403)
        solved.refresh_from_db()
        self.assertEqual(solved.status, Status.SOLVED)
        self.assertFalse(Comment.objects.exists())

    def test_only_assigned_specialist_works_on_request(self):
        assigned = self.ticket_in(Status.ASSIGNED)
        for user in (self.other_it, self.admin, self.author):
            with self.subTest(user=user.email):
                self.assertEqual(self.post_as(user, "ticket_start", assigned).status_code, 403)
        in_progress = self.ticket_in(Status.IN_PROGRESS)
        for user in (self.other_it, self.admin, self.author):
            with self.subTest(user=user.email):
                self.assertEqual(self.post_as(user, "ticket_solve", in_progress, {"text": "x"}).status_code, 403)
        assigned.refresh_from_db()
        in_progress.refresh_from_db()
        self.assertEqual((assigned.status, in_progress.status), (Status.ASSIGNED, Status.IN_PROGRESS))

    def test_only_admin_assigns(self):
        ticket = self.new_ticket()
        for user in (self.it, self.author, self.teacher):
            with self.subTest(user=user.email):
                self.assertEqual(self.post_as(user, "ticket_assign", ticket, {"specialist": self.it.pk}).status_code, 403)
        ticket.refresh_from_db()
        self.assertIsNone(ticket.assignee)

    def test_anonymous_is_sent_to_login(self):
        ticket = self.new_ticket()
        for name in ("ticket_detail", "ticket_confirm"):
            with self.subTest(name=name):
                response = getattr(self.client, "get" if name == "ticket_detail" else "post")(reverse(name, args=[ticket.pk]))
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("login"), response["Location"])


class ForbiddenTransitionTests(Base):
    """CS-08, CS-13, CS-06: мүмкін емес ауысулар 422, мәртебе мен жауапты өзгермейді."""

    def assert_422(self, response, ticket, status):
        self.assertEqual(response.status_code, 422)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, status)

    def test_solve_new_request_directly(self):
        ticket = self.new_ticket()
        services.assign(ticket, self.it, self.admin)
        # Тағайындалды → Шешілді тікелей мүмкін емес (алдымен «Жұмыста»).
        self.assert_422(self.post_as(self.it, "ticket_solve", ticket, {"text": "Дайын"}), ticket, Status.ASSIGNED)

    def test_solution_text_is_required(self):
        ticket = self.ticket_in(Status.IN_PROGRESS)
        response = self.post_as(self.it, "ticket_solve", ticket, {"text": "   "})
        self.assert_422(response, ticket, Status.IN_PROGRESS)
        self.assertContains(response, "Шешімді сипаттаңыз.", status_code=422)

    def test_author_cannot_close_request_in_progress(self):
        ticket = self.ticket_in(Status.IN_PROGRESS)
        self.assert_422(self.post_as(self.author, "ticket_confirm", ticket), ticket, Status.IN_PROGRESS)

    def test_reopen_requires_reason(self):
        ticket = self.ticket_in(Status.SOLVED)
        response = self.post_as(self.author, "ticket_reopen", ticket, {"text": ""})
        self.assert_422(response, ticket, Status.SOLVED)
        self.assertContains(response, "Мәселе неге шешілмегенін жазыңыз.", status_code=422)

    def test_closed_request_is_final(self):
        ticket = self.ticket_in(Status.CLOSED)
        self.assert_422(self.post_as(self.author, "ticket_reopen", ticket, {"text": "тағы"}), ticket, Status.CLOSED)
        self.assert_422(self.post_as(self.admin, "ticket_assign", ticket, {"specialist": self.other_it.pk}), ticket, Status.CLOSED)
        self.assert_422(self.post_as(self.author, "ticket_comment", ticket, {"text": "кеш"}), ticket, Status.CLOSED)

    def test_start_twice(self):
        ticket = self.ticket_in(Status.IN_PROGRESS)
        self.assert_422(self.post_as(self.it, "ticket_start", ticket), ticket, Status.IN_PROGRESS)

    def test_assign_only_active_it_specialist(self):
        ticket = self.new_ticket()
        services.assign(ticket, self.it, self.admin)
        blocked = make_user(Role.IT_SPECIALIST, email="blocked@nur.example", is_active=False)
        for specialist in (self.teacher, self.admin, blocked):
            with self.subTest(specialist=specialist.email):
                response = self.post_as(self.admin, "ticket_assign", ticket, {"specialist": specialist.pk})
                self.assertEqual(response.status_code, 422)
                ticket.refresh_from_db()
                self.assertEqual(ticket.assignee, self.it)
        self.assertEqual(self.post_as(self.admin, "ticket_assign", ticket, {"specialist": "abc"}).status_code, 422)

    def test_assign_after_work_started_is_rejected(self):
        ticket = self.ticket_in(Status.IN_PROGRESS)
        response = self.post_as(self.admin, "ticket_assign", ticket, {"specialist": self.other_it.pk})
        self.assert_422(response, ticket, Status.IN_PROGRESS)
        self.assertEqual(ticket.assignee, self.it)

    def test_reassign_before_start_keeps_first_assignment_time(self):
        ticket = self.new_ticket()
        services.assign(ticket, self.it, self.admin)
        first = Ticket.objects.get(pk=ticket.pk).assigned_at
        services.assign(ticket, self.other_it, self.admin)
        ticket.refresh_from_db()
        self.assertEqual((ticket.assignee, ticket.status, ticket.assigned_at), (self.other_it, Status.ASSIGNED, first))

    def test_comment_length(self):
        ticket = self.new_ticket()
        self.assertEqual(self.post_as(self.author, "ticket_comment", ticket, {"text": "x" * 2001}).status_code, 422)
        self.assertEqual(self.post_as(self.author, "ticket_comment", ticket, {"text": "x" * 2000}).status_code, 302)

    def test_get_on_action_is_not_allowed(self):
        ticket = self.ticket_in(Status.SOLVED)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(reverse("ticket_confirm", args=[ticket.pk])).status_code, 405)


class HistoryTests(Base):
    def test_every_change_is_recorded_with_actor_and_time(self):
        ticket = self.ticket_in(Status.CLOSED)
        entries = list(TicketHistory.objects.filter(ticket=ticket))
        self.assertEqual(len(entries), 5)
        for entry in entries:
            self.assertIsNotNone(entry.actor_id)
            self.assertIsNotNone(entry.created_at)
        self.assertEqual(entries[1].new_assignee, self.it)

    def test_history_cannot_be_changed_even_by_superuser(self):
        ticket = self.ticket_in(Status.ASSIGNED)
        entry = TicketHistory.objects.filter(ticket=ticket).first()
        root = make_user(Role.ADMIN, email="root@nur.example", is_superuser=True, is_staff=True)
        self.client.force_login(root)
        change = self.client.post(reverse("admin:tickets_tickethistory_change", args=[entry.pk]), {"note": "x"})
        delete = self.client.post(reverse("admin:tickets_tickethistory_delete", args=[entry.pk]), {"post": "yes"})
        self.assertEqual((change.status_code, delete.status_code), (403, 403))
        self.assertTrue(TicketHistory.objects.filter(pk=entry.pk, note="").exists())


class CreateTicketTests(Base):
    def test_missing_room_or_description_keeps_entered_text(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("ticket_create"),
            {"building": "C", "floor": "1", "category": self.category.pk, "description": "Мәтін жоғалмауы керек"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Аудиторияны таңдаңыз.")
        self.assertContains(response, "Мәтін жоғалмауы керек")
        response = self.client.post(
            reverse("ticket_create"),
            {"building": "C", "floor": "1", "room": self.room.pk, "category": self.category.pk, "description": ""},
        )
        self.assertContains(response, "Ақауды сипаттаңыз.")
        self.assertFalse(Ticket.objects.exists())

    def test_workstation_from_another_room_is_rejected(self):
        other = Room.objects.get(building__code="C", number="102").workstations.first()
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("ticket_create"),
            {"building": "C", "floor": "1", "room": self.room.pk, "workstation": other.pk, "category": self.category.pk, "description": "x"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Ticket.objects.exists())

    def test_room_from_other_floor_is_rejected(self):
        self.client.force_login(self.author)
        other_floor = Room.objects.get(building__code="C", number="301")
        self.client.post(
            reverse("ticket_create"),
            {"building": "C", "floor": "1", "room": other_floor.pk, "category": self.category.pk, "description": "x"},
        )
        self.assertFalse(Ticket.objects.exists())

    def test_who_can_create(self):
        url = reverse("ticket_create")
        for user, code in ((self.author, 200), (self.teacher, 200), (self.it, 403), (self.admin, 403)):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, code)
        with self.assertRaises(Exception):
            services.create_ticket(self.it, self.room, self.category, "x")

    def test_prefill_from_room_page(self):
        self.client.force_login(self.author)
        response = self.client.get(reverse("ticket_create"), {"room": self.room.pk})
        self.assertEqual(response.context["form"].has_workstations, True)
        self.assertContains(response, f'<option value="{self.room.pk}" selected>')


class QueueTests(Base):
    def test_queue_is_for_staff_only(self):
        for user, code in ((self.author, 403), (self.teacher, 403), (self.it, 200), (self.admin, 200)):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                self.assertEqual(self.client.get(reverse("queue")).status_code, code)

    def test_default_order_starts_with_oldest_new(self):
        older_new = self.new_ticket()
        assigned = self.ticket_in(Status.ASSIGNED)
        newer_new = self.new_ticket()
        Ticket.objects.filter(pk=assigned.pk).update(created_at=timezone.now() - timedelta(days=3))
        self.client.force_login(self.it)
        order = [t.pk for t in self.client.get(reverse("queue")).context["page"].object_list]
        self.assertEqual(order, [older_new.pk, newer_new.pk, assigned.pk])

    def test_combined_filters_and_clearing(self):
        a = self.ticket_in(Status.ASSIGNED)
        self.new_ticket(room=Room.objects.get(building__code="A", number="101"))
        self.client.force_login(self.it)
        filtered = self.client.get(reverse("queue"), {"status": "assigned", "room": self.room.pk, "assignee": self.it.pk})
        self.assertEqual([t.pk for t in filtered.context["page"].object_list], [a.pk])
        self.assertEqual(self.client.get(reverse("queue")).context["page"].paginator.count, 2)
        by_number = self.client.get(reverse("queue"), {"q": a.number})
        self.assertEqual([t.pk for t in by_number.context["page"].object_list], [a.pk])

    def test_empty_result_and_bad_values(self):
        self.new_ticket()
        self.client.force_login(self.admin)
        response = self.client.get(reverse("queue"), {"status": "closed"})
        self.assertContains(response, "Таңдалған сүзгілерге сәйкес өтінім жоқ.")
        for params in ({"status": "bogus"}, {"room": "x"}, {"assignee": "999999"}, {"page": "abc"}):
            with self.subTest(params=params):
                self.assertEqual(self.client.get(reverse("queue"), params).status_code, 200)


class NotificationTests(Base):
    def test_duplicate_event_creates_one_notification(self):
        ticket = self.new_ticket()
        for _ in range(2):
            services.deliver_notification(self.author, ticket, "status", Status.NEW, "event-42")
        self.assertEqual(Notification.objects.filter(recipient=self.author, event_id="event-42").count(), 1)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Status.NEW)

    def test_author_is_notified_about_every_status_change(self):
        ticket = self.ticket_in(Status.CLOSED)
        statuses = list(
            Notification.objects.filter(recipient=self.author, ticket=ticket).order_by("created_at", "id").values_list("status", flat=True)
        )
        # Жабуды автордың өзі жасады — өзіне хабарлама жіберілмейді.
        self.assertEqual(statuses, [Status.NEW, Status.ASSIGNED, Status.IN_PROGRESS, Status.SOLVED])

    def test_user_sees_only_own_notifications_and_can_mark_read(self):
        self.new_ticket()
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(reverse("notifications")).context["page"].paginator.count, 0)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(reverse("notifications")).context["unread_notifications"], 1)
        self.client.post(reverse("notifications_read"))
        self.assertFalse(Notification.objects.filter(recipient=self.author, is_read=False).exists())


class ReportTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)
        self.today = timezone.localdate()

    def test_report_is_admin_only(self):
        for user in (self.author, self.teacher, self.it):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                self.assertEqual(self.client.get(reverse("report")).status_code, 403)

    def test_end_before_start_is_rejected(self):
        response = self.client.get(
            reverse("report"), {"date_from": self.today.isoformat(), "date_to": (self.today - timedelta(days=1)).isoformat()}
        )
        self.assertIsNone(response.context["report"])
        self.assertContains(response, "Аяқталу күні басталу күнінен бұрын болмауы керек.")

    def test_no_assignments_shows_no_data(self):
        self.new_ticket()
        response = self.client.get(reverse("report"), {"date_from": self.today.isoformat(), "date_to": self.today.isoformat()})
        self.assertIsNone(response.context["report"]["avg_assign_minutes"])
        self.assertContains(response, "Дерек жоқ")

    def test_average_assignment_time_and_period(self):
        first = self.new_ticket()
        second = self.new_ticket()
        services.assign(first, self.it, self.admin)
        services.assign(second, self.other_it, self.admin)
        now = timezone.now()
        Ticket.objects.filter(pk=first.pk).update(created_at=now - timedelta(minutes=30), assigned_at=now)
        Ticket.objects.filter(pk=second.pk).update(created_at=now - timedelta(minutes=90), assigned_at=now)
        old = self.new_ticket()
        Ticket.objects.filter(pk=old.pk).update(created_at=now - timedelta(days=40))

        # Кезең ең ерте өтінімнің (90 минут бұрын) жергілікті күнінен басталады: Asia/Almaty түн
        # ортасынан кейін іске қосылса да тест тұрақты (бұрын 00:00–01:30 аралығында құлайтын).
        date_from = timezone.localdate(now - timedelta(minutes=90))
        data = self.client.get(
            reverse("report"), {"date_from": date_from.isoformat(), "date_to": timezone.localdate(now).isoformat()}
        ).context["report"]

        self.assertEqual(data["total"], 2)
        self.assertEqual(data["avg_assign_minutes"], 60.0)
        self.assertEqual(sorted(r["total"] for r in data["by_assignee"]), [1, 1])

    def test_default_period_is_last_30_days(self):
        self.new_ticket()
        response = self.client.get(reverse("report"))
        self.assertEqual(response.context["report"]["total"], 1)


class RoleChangeEffectTests(Base):
    def test_demoted_specialist_loses_access_to_actions(self):
        ticket = self.ticket_in(Status.ASSIGNED)
        set_role(self.it, Role.STUDENT, actor=self.admin)
        self.assertEqual(self.post_as(self.it, "ticket_start", ticket).status_code, 403)
        with self.assertRaises(TransitionError):
            services.assign(ticket, self.it, self.admin)
