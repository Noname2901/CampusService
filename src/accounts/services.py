"""Рөлдерді басқару ережелері. Рөл тек осы модуль арқылы өзгереді."""
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.db import transaction

from .models import Profile, Role, RoleChange

DIRECTORY_ADMINS_GROUP = "CampusService: directory administrators"

# Әкімші Django admin арқылы анықтамалықтарды қосады және өзгертеді.
# Жою құқығы берілмейді: қолданылған жазба белсенді емес күйге ауыстырылады (CS-03).
DIRECTORY_PERMISSIONS = [
    ("campus", action, model)
    for model in ("building", "room", "workstation", "equipment", "issuecategory")
    for action in ("add", "change", "view")
] + [
    # CS-16: мерекелер мен ауыстырулар жыл сайын енгізіледі, қате жазба жойылады.
    ("campus", action, "workcalendarday") for action in ("add", "change", "view", "delete")
] + [("accounts", "view", "rolechange"), ("mailer", "view", "outboxmessage"), ("mailer", "view", "deliveryattempt"), ("community", "view", "moderationlog"), ("accounts", "view", "accountaction")]


def get_role(user):
    if not user.is_authenticated:
        return None
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile.role


def ensure_directory_admins_group():
    group, _ = Group.objects.get_or_create(name=DIRECTORY_ADMINS_GROUP)
    permissions = [
        Permission.objects.get(
            content_type__app_label=app_label, codename=f"{action}_{model}"
        )
        for app_label, action, model in DIRECTORY_PERMISSIONS
    ]
    group.permissions.set(permissions)
    return group


@transaction.atomic
def set_role(user, new_role, actor=None):
    """Пайдаланушы рөлін өзгертеді және аудитке жазады.

    actor=None — сервердегі басқару командасы (мысалы, бірінші әкімшіні тағайындау).
    Веб арқылы өзгертуді тек «әкімші» рөліндегі пайдаланушы жасай алады.
    """
    if new_role not in Role.values:
        raise ValueError(f"Unknown role: {new_role}")
    if actor is not None:
        if get_role(actor) != Role.ADMIN:
            raise PermissionDenied
        if actor.pk == user.pk:
            raise PermissionDenied

    profile, _ = Profile.objects.select_for_update().get_or_create(user=user)
    old_role = profile.role
    if old_role == new_role:
        return False

    profile.role = new_role
    profile.save(update_fields=["role"])

    group = ensure_directory_admins_group()
    is_admin = new_role == Role.ADMIN
    if not user.is_superuser:
        user.is_staff = is_admin
        user.save(update_fields=["is_staff"])
    if is_admin:
        user.groups.add(group)
    else:
        user.groups.remove(group)

    RoleChange.objects.create(user=user, old_role=old_role, new_role=new_role, changed_by=actor)
    return True


# ---------- Профиль: аты-жөні, никнейм, аватар ----------


class NicknameTaken(Exception):
    pass


def update_profile(user, first_name, last_name, nickname):
    """Пайдаланушы тек өз профилін өзгертеді (view request.user-ді ғана береді).

    Никнейм бірегейлігін PostgreSQL тексереді (unique_nickname_key): екі адам бір уақытта
    бір никнеймді сақтаса, біреуі NicknameTaken алады.
    """
    from django.db import IntegrityError

    from .profile import normalize_nickname

    try:
        with transaction.atomic():
            user.first_name = first_name
            user.last_name = last_name
            user.save(update_fields=["first_name", "last_name"])
            profile, _ = Profile.objects.select_for_update().get_or_create(user=user)
            profile.nickname = normalize_nickname(nickname)
            profile.save(update_fields=["nickname"])
    except IntegrityError:
        raise NicknameTaken from None
    return profile


@transaction.atomic
def set_status_emails(user, enabled, language=""):
    """CS-18: мәртебе туралы email хабарламаларына келісім (әдепкі — жоқ). Өзгеріс уақыты сақталады."""
    from django.utils import timezone

    profile, _created = Profile.objects.select_for_update().get_or_create(user=user)
    enabled = bool(enabled)
    if profile.status_emails == enabled and (not enabled or profile.status_emails_language == language):
        return profile
    profile.status_emails = enabled
    profile.status_emails_changed_at = timezone.now()
    if enabled:
        profile.status_emails_language = language
    profile.save(update_fields=["status_emails", "status_emails_changed_at", "status_emails_language"])
    return profile


def set_avatar(user, upload):
    """Аватарды тексеріп, қайта кодтап сақтайды; ескі файл транзакция сәтті аяқталғанда жойылады."""
    from .profile import process_avatar

    content = process_avatar(upload)
    with transaction.atomic():
        profile, _ = Profile.objects.select_for_update().get_or_create(user=user)
        old = profile.avatar.name if profile.avatar else ""
        profile.avatar.save("avatar.webp", content, save=False)
        profile.save(update_fields=["avatar"])
        _delete_file_later(profile, old)
    return profile


def remove_avatar(user):
    with transaction.atomic():
        profile, _ = Profile.objects.select_for_update().get_or_create(user=user)
        old = profile.avatar.name if profile.avatar else ""
        profile.avatar = ""
        profile.save(update_fields=["avatar"])
        _delete_file_later(profile, old)
    return profile


def _delete_file_later(profile, name):
    if not name:
        return
    storage = profile.avatar.storage
    transaction.on_commit(lambda: storage.delete(name))
