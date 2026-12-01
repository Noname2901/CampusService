"""3-кезең: қорғаудағы сценарий толығымен, тек сайттың HTTP беттері арқылы (CS-04–CS-14).

1. Студент C → 1-қабат → C-101 → жұмыс орнын таңдап, өтінім береді, бірегей нөмір алады.
   Оқытушы да өтінім бере алады.
2. Әкімші кезектен сүзгілер арқылы табады және IT маманын тағайындайды.
3. Маман жұмысқа алады, түсініктеме жазады, шешілді деп белгілейді.
4. Автор хабарлама мен тарихты көреді, себеп жазып қайта ашады; қайта шешілгеннен кейін растайды.
5. Жабылған өтінім CS-14 есебінде PostgreSQL жазбаларынан есептеледі.
"""
import re

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from campus.models import IssueCategory, Room
from tickets.models import Notification, Status, Ticket, TicketHistory

from .helpers import make_user


class FullRequestCycleTests(TestCase):
    def setUp(self):
        self.student = make_user(Role.STUDENT, first_name="Айгерім", last_name="Сәрсенова")
        self.teacher = make_user(Role.TEACHER, first_name="Ерлан", last_name="Қасымов")
        self.it = make_user(Role.IT_SPECIALIST, first_name="Дәурен", last_name="Омаров")
        self.other_it = make_user(Role.IT_SPECIALIST, email="it2@nur.example", first_name="Асқар", last_name="Бекұлы")
        self.admin = make_user(Role.ADMIN, first_name="Мәдина", last_name="Ахметова")
        self.room = Room.objects.get(building__code="C", number="101")
        self.workstation = self.room.workstations.get(label="PC-07")
        self.category = IssueCategory.objects.get(code="computer")

    def as_user(self, user):
        self.client.logout()
        self.client.force_login(user)

    def test_defence_scenario(self):
        # 1. Студент: корпус → қабат → аудитория → жұмыс орны (тізімдер жаңарғанда мәтін сақталады).
        self.as_user(self.student)
        create = reverse("ticket_create")
        step = self.client.post(create, {"building": "C", "refresh": "1", "description": "Компьютер қосылмайды"})
        self.assertContains(step, "Компьютер қосылмайды")
        self.assertEqual(step.context["form"].floors, [1, 2, 3])
        step = self.client.post(
            create, {"building": "C", "floor": "1", "room": self.room.pk, "refresh": "1", "description": "Компьютер қосылмайды"}
        )
        self.assertContains(step, "PC-16")
        self.assertFalse(Ticket.objects.exists())

        response = self.client.post(
            create,
            {
                "building": "C",
                "floor": "1",
                "room": self.room.pk,
                "workstation": self.workstation.pk,
                "category": self.category.pk,
                "description": "PC-07 компьютері қосылмайды, индикатор жанбайды.",
            },
        )
        ticket = Ticket.objects.get()
        self.assertRedirects(response, reverse("ticket_detail", args=[ticket.pk]))
        self.assertRegex(ticket.number, r"^NUR-\d{4}-\d{5}$")
        self.assertEqual((ticket.status, ticket.author, ticket.workstation), (Status.NEW, self.student, self.workstation))
        card = self.client.get(reverse("ticket_detail", args=[ticket.pk]))
        self.assertContains(card, ticket.number)
        self.assertContains(card, "Жаңа")

        # Оқытушы да өтінім береді.
        self.as_user(self.teacher)
        projector_room = Room.objects.get(building__code="A", number="101")
        self.client.post(
            create,
            {
                "building": "A",
                "floor": "1",
                "room": projector_room.pk,
                "category": IssueCategory.objects.get(code="projector").pk,
                "description": "Проектор суретті көрсетпейді.",
            },
        )
        teacher_ticket = Ticket.objects.get(author=self.teacher)
        self.assertNotEqual(teacher_ticket.number, ticket.number)

        # 2. Әкімші кезектен сүзгілер арқылы табады және маман тағайындайды.
        self.as_user(self.admin)
        queue = self.client.get(
            reverse("queue"), {"status": "new", "building": "C", "room": self.room.pk, "category": "computer", "assignee": "none"}
        )
        self.assertEqual([t.number for t in queue.context["page"].object_list], [ticket.number])
        self.client.post(reverse("ticket_assign", args=[ticket.pk]), {"specialist": self.it.pk})
        ticket.refresh_from_db()
        self.assertEqual((ticket.status, ticket.assignee), (Status.ASSIGNED, self.it))
        self.assertIsNotNone(ticket.assigned_at)

        # 3. Маман: жұмысқа алу → түсініктеме → шешілді.
        self.as_user(self.it)
        mine = self.client.get(reverse("queue"), {"assignee": self.it.pk})
        self.assertEqual([t.number for t in mine.context["page"].object_list], [ticket.number])
        self.client.post(reverse("ticket_start", args=[ticket.pk]))
        self.client.post(reverse("ticket_comment", args=[ticket.pk]), {"text": "Қуат блогын тексеріп жатырмын."})
        self.client.post(reverse("ticket_solve", args=[ticket.pk]), {"text": "Қуат кабелі ауыстырылды."})
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Status.SOLVED)

        # 4. Автор хабарламалар мен тарихты көреді, қайта ашады.
        self.as_user(self.student)
        notes = self.client.get(reverse("notifications"))
        self.assertContains(notes, f"Өтінім {ticket.number}: жаңа мәртебе — Шешілді.")
        self.assertContains(notes, f"Өтінім {ticket.number} тіркелді. Мәртебесі: Жаңа.")
        card = self.client.get(reverse("ticket_detail", args=[ticket.pk]))
        self.assertContains(card, "Қуат блогын тексеріп жатырмын.")
        self.assertContains(card, "Қуат кабелі ауыстырылды.")
        self.client.post(reverse("ticket_reopen", args=[ticket.pk]), {"text": "Компьютер 5 минуттан кейін қайта сөнеді."})
        ticket.refresh_from_db()
        self.assertEqual((ticket.status, ticket.assignee), (Status.IN_PROGRESS, self.it))

        # Маман қайта ашу туралы хабарлама алады және қайта шешеді.
        self.as_user(self.it)
        self.assertContains(self.client.get(reverse("notifications")), f"Өтінім {ticket.number} автордың шешімімен қайта жұмысқа қайтарылды.")
        self.client.post(reverse("ticket_solve", args=[ticket.pk]), {"text": "Қуат блогы ауыстырылды, 30 минут тексерілді."})

        # Автор растайды → Жабылды.
        self.as_user(self.student)
        self.client.post(reverse("ticket_confirm", args=[ticket.pk]))
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Status.CLOSED)
        self.assertIsNotNone(ticket.closed_at)

        # Тарих: хронологиялық рет, орындаушы, ескі және жаңа мәртебе (CS-10, NFR-07).
        history = list(TicketHistory.objects.filter(ticket=ticket).values_list("old_status", "new_status", "actor"))
        self.assertEqual(
            history,
            [
                ("", Status.NEW, self.student.pk),
                (Status.NEW, Status.ASSIGNED, self.admin.pk),
                (Status.ASSIGNED, Status.IN_PROGRESS, self.it.pk),
                (Status.IN_PROGRESS, Status.SOLVED, self.it.pk),
                (Status.SOLVED, Status.IN_PROGRESS, self.student.pk),
                (Status.IN_PROGRESS, Status.SOLVED, self.it.pk),
                (Status.SOLVED, Status.CLOSED, self.student.pk),
            ],
        )
        reopen_entry = TicketHistory.objects.get(ticket=ticket, kind="reopened")
        self.assertEqual(reopen_entry.note, "Компьютер 5 минуттан кейін қайта сөнеді.")

        # 5. CS-14 есебі: көрсеткіштер дерекқордан.
        self.as_user(self.admin)
        today = timezone.localdate().isoformat()
        report = self.client.get(reverse("report"), {"date_from": today, "date_to": today})
        data = report.context["report"]
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["closed"], 1)
        self.assertEqual(data["unassigned"], 1)
        self.assertEqual(dict((v, n) for v, _, n in data["by_status"])[Status.CLOSED], 1)
        self.assertEqual([(r["name"], r["total"], r["closed"]) for r in data["by_assignee"]], [("Дәурен Омаров", 1, 1)])
        self.assertIsNotNone(data["avg_assign_minutes"])
        html = report.content.decode()
        self.assertRegex(html, r'data-metric="total">\s*2<')
        self.assertRegex(html, r'data-status="closed">\s*1<')

    def test_unique_numbers(self):
        self.as_user(self.student)
        numbers = set()
        for _ in range(3):
            self.client.post(
                reverse("ticket_create"),
                {"building": "C", "floor": "1", "room": self.room.pk, "category": self.category.pk, "description": "Тест"},
            )
        numbers = list(Ticket.objects.values_list("number", flat=True))
        self.assertEqual(len(numbers), 3)
        self.assertEqual(len(set(numbers)), 3)
        self.assertTrue(all(re.match(r"^NUR-\d{4}-\d{5}$", n) for n in numbers))

    def test_notification_is_created_immediately(self):
        """CS-12 / NFR-15: хабарлама оқиғамен бір транзакцияда, 60 секундтан әлдеқайда тез жасалады."""
        self.as_user(self.student)
        before = timezone.now()
        self.client.post(
            reverse("ticket_create"),
            {"building": "C", "floor": "1", "room": self.room.pk, "category": self.category.pk, "description": "Тест"},
        )
        note = Notification.objects.get(recipient=self.student)
        self.assertLess((note.created_at - before).total_seconds(), 60)
