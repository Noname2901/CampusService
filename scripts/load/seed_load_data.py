"""Жүктеме тесті үшін тест стендін толтыру (тек жергілікті/тест стенд, production-да іске қоспаңыз).

Қолдану: стенд қандай -p және -f-пен іске қосылса, seed те дәл солармен (docs/testing/load/load-test-report.md, 8-бөлім):
    docker compose -p cs-load -f compose.yaml -f compose.load.yaml exec -T \
      -e LOAD_TICKETS=500 -e LOAD_STUDENTS=30 -e LOAD_PASSWORD web python manage.py shell < scripts/load/seed_load_data.py

Жасайды: loadstudentNN@load.test студенттері, loadit1..3@load.test IT мамандары, loadadmin@load.test әкімші
(құпиясөз LOAD_PASSWORD, әдепкі «Load-test-Passw0rd» — тек тест стенді үшін);
өтінімдер саны LOAD_TICKETS-ке жеткенше студенттер атынан өтінімдер (шамамен 30% тағайындалған).
Соңында k6-ға керек ID-лерді JSON ретінде шығарады.
"""
import json
import os
import random

from django.contrib.auth import get_user_model
from django.db import transaction

from accounts.models import Role
from accounts.services import set_role
from campus.models import IssueCategory, Room
from tickets import services
from tickets.models import Ticket

PASSWORD = os.environ.get("LOAD_PASSWORD") or "Load-test-Passw0rd"  # бос мән — әдепкі, run.sh-пен бірдей
TICKETS = int(os.environ.get("LOAD_TICKETS", "500"))
STUDENTS = int(os.environ.get("LOAD_STUDENTS", "30"))
User = get_user_model()
rng = random.Random(42)


def user(email, role):
    u, _ = User.objects.get_or_create(username=email, defaults={"email": email, "first_name": "Load", "last_name": email.split("@")[0]})
    # Құпиясөз әр seed-те қайта қойылады: k6 (run.sh) сол LOAD_PASSWORD-пен кіреді.
    u.set_password(PASSWORD)
    u.save()
    if role != Role.STUDENT:
        with transaction.atomic():
            set_role(u, role, actor=None)
    return u


students = [user(f"loadstudent{n:02d}@load.test", Role.STUDENT) for n in range(1, STUDENTS + 1)]
its = [user(f"loadit{n}@load.test", Role.IT_SPECIALIST) for n in range(1, 4)]
admin = user("loadadmin@load.test", Role.ADMIN)
rooms = list(Room.objects.active().filter(building__code="C", floor=1))
categories = list(IssueCategory.objects.active())
missing = TICKETS - Ticket.objects.count()
for i in range(max(0, missing)):
    ticket = services.create_ticket(rng.choice(students), rng.choice(rooms), rng.choice(categories), f"Жүктеме тесті өтінімі {i}")
    if rng.random() < 0.3:
        services.assign(ticket, rng.choice(its), admin)
room = Room.objects.get(building__code="C", number="101")
print(json.dumps({
    "tickets": Ticket.objects.count(),
    "students": len(students),
    "room_id": room.pk,
    "category_id": IssueCategory.objects.get(code="computer").pk,
}))
