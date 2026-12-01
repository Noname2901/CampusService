import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Role
from accounts.services import set_role

DEMO_USERS = [
    ("student@nur.example", "Айгерім", "Сәрсенова", Role.STUDENT),
    ("teacher@nur.example", "Ерлан", "Қасымов", Role.TEACHER),
    ("it@nur.example", "Дәурен", "Омаров", Role.IT_SPECIALIST),
    ("admin@nur.example", "Мәдина", "Ахметова", Role.ADMIN),
]


class Command(BaseCommand):
    help = (
        "Creates one demo account per role (fictional people, @nur.example). "
        "The password is taken from --password or DEMO_USERS_PASSWORD and is never stored in the repository."
    )

    def add_arguments(self, parser):
        parser.add_argument("--password", default=os.environ.get("DEMO_USERS_PASSWORD"))

    @transaction.atomic
    def handle(self, password, **options):
        if not password:
            raise CommandError("Pass --password or set DEMO_USERS_PASSWORD.")
        User = get_user_model()
        for email, first_name, last_name, role in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=email,
                defaults={"email": email, "first_name": first_name, "last_name": last_name},
            )
            user.set_password(password)
            user.save()
            set_role(user, role, actor=None)
            self.stdout.write(f"{'created' if created else 'updated'}: {email} — {role}")
