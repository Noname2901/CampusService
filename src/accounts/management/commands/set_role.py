from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounts.models import Role
from accounts.services import set_role


class Command(BaseCommand):
    help = (
        "Sets a user's role from the server command line. "
        "Used to appoint the first administrator; later roles are changed on the Users page."
    )

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("role", choices=Role.values)

    def handle(self, email, role, **options):
        User = get_user_model()
        try:
            user = User.objects.get(username__iexact=email.strip())
        except User.DoesNotExist as error:
            raise CommandError(f"User not found: {email}") from error
        changed = set_role(user, role, actor=None)
        state = "changed" if changed else "unchanged"
        self.stdout.write(self.style.SUCCESS(f"{user.username}: {role} ({state})"))
