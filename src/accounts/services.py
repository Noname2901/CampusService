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
] + [("accounts", "view", "rolechange"), ("mailer", "view", "outboxmessage"), ("mailer", "view", "deliveryattempt"), ("community", "view", "moderationlog")]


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
