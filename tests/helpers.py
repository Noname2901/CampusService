from django.contrib.auth import get_user_model

from accounts.models import Role
from accounts.services import set_role

PASSWORD = "Nur-test-Passw0rd"


def make_user(role=Role.STUDENT, email=None, **extra):
    User = get_user_model()
    email = email or f"{role}@nur.example"
    user = User.objects.create_user(
        username=email,
        email=email,
        password=PASSWORD,
        first_name=extra.pop("first_name", "Тест"),
        last_name=extra.pop("last_name", role.title()),
        **extra,
    )
    if role != Role.STUDENT:
        set_role(user, role, actor=None)
    user.refresh_from_db()
    return user


def make_all_roles():
    return {role: make_user(role) for role in Role.values}


def latest_code(email):
    """Тесттерде: outbox-тағы соңғы растау хатының коды (хат әлі жіберілмеген)."""
    from mailer.models import MessageKind, OutboxMessage

    message = OutboxMessage.objects.filter(kind=MessageKind.EMAIL_CODE, to_email=email).order_by("-id").first()
    return message.payload["code"]
