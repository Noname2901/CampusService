"""Аккаунттың өмірлік циклі: бұғаттау, бұғаттан шығару, жабу (тек әкімші, тек осы модуль арқылы).

- Әкімші өз аккаунтына және басқа әкімшілерге бұл әрекеттерді қолдана алмайды (403).
- Бұғаттау және жабу кіруді тоқтатады және белсенді сессияларды жояды.
- IT маманында жабылмаған өтінімдер болса, алдымен оларды басқа белсенді маманға тағайындау керек.
- Жабу: email мен никнейм босатылады, құпиясөз жарамсыз, аватар жойылады; өтінімдер, тарих,
  чат хабарламалары және аудит сақталады. Сол email-мен қайта тіркелу — жаңа студент аккаунты.
- Әр әрекет AccountAction аудитіне жазылады (кім, кімге, қашан, не, себебі).
"""
from datetime import timedelta

from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from .models import AccountAction, AccountActionKind, AccountStatus, Profile, Role
from .services import get_role

MANAGED_ROLES = (Role.STUDENT, Role.TEACHER, Role.IT_SPECIALIST)
REASON_MAX = 500


class AccountActionError(Exception):
    """Әрекет қазір мүмкін емес (422): мысалы, маманда жабылмаған өтінімдер бар."""


def account_status(user):
    profile = Profile.objects.filter(user=user).first()
    return profile.status if profile else AccountStatus.ACTIVE


def can_manage(actor, target):
    """Әкімші өзін, басқа әкімшілерді және superuser-ді басқара алмайды."""
    return (
        actor.is_authenticated
        and get_role(actor) == Role.ADMIN
        and target.pk != actor.pk
        and not target.is_superuser
        and get_role(target) in MANAGED_ROLES
    )


def check_manageable(actor, target):
    if not can_manage(actor, target):
        raise PermissionDenied


def open_assignments(user):
    from tickets.models import Status, Ticket

    return (
        Ticket.objects.filter(assignee=user)
        .exclude(status=Status.CLOSED)
        .select_related("room", "category", "author")
        .order_by("created_at")
    )


def revoke_sessions(user):
    """Пайдаланушының барлық белсенді сессияларын жояды. Жойылған сессиялар санын қайтарады."""
    removed = 0
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        try:
            data = session.get_decoded()
        except Exception:  # noqa: BLE001 — бүлінген сессия: елемейміз
            continue
        if str(data.get("_auth_user_id")) == str(user.pk):
            session.delete()
            removed += 1
    return removed


def _audit(user, actor, action, reason=""):
    return AccountAction.objects.create(
        user=user,
        actor=actor,
        action=action,
        reason=reason,
        email_snapshot=user.email,
        name_snapshot=user.get_full_name(),
        role_snapshot=get_role(user),
    )


def _locked_profile(user):
    profile, _created = Profile.objects.select_for_update().get_or_create(user=user)
    return profile


def _require_no_open_assignments(user):
    if get_role(user) == Role.IT_SPECIALIST and open_assignments(user).exists():
        raise AccountActionError(_("This IT specialist still has open requests. Reassign them to another active specialist first."))


@transaction.atomic
def block_account(target, actor, reason=""):
    check_manageable(actor, target)
    profile = _locked_profile(target)
    if profile.status != AccountStatus.ACTIVE:
        raise AccountActionError(_("Only an active account can be blocked."))
    _require_no_open_assignments(target)
    profile.status = AccountStatus.BLOCKED
    profile.save(update_fields=["status"])
    target.is_active = False
    target.save(update_fields=["is_active"])
    _audit(target, actor, AccountActionKind.BLOCK, (reason or "").strip()[:REASON_MAX])
    revoke_sessions(target)
    return target


@transaction.atomic
def unblock_account(target, actor, reason=""):
    check_manageable(actor, target)
    profile = _locked_profile(target)
    if profile.status != AccountStatus.BLOCKED:
        raise AccountActionError(_("Only a blocked account can be unblocked."))
    profile.status = AccountStatus.ACTIVE
    profile.save(update_fields=["status"])
    target.is_active = True
    target.save(update_fields=["is_active"])
    _audit(target, actor, AccountActionKind.UNBLOCK, (reason or "").strip()[:REASON_MAX])
    return target


@transaction.atomic
def close_account(target, actor, reason):
    """Аккаунтты қайтарымсыз жабу. Себеп міндетті."""
    check_manageable(actor, target)
    reason = (reason or "").strip()[:REASON_MAX]
    if not reason:
        raise AccountActionError(_("Write the reason for closing the account."))
    profile = _locked_profile(target)
    if profile.status == AccountStatus.CLOSED:
        raise AccountActionError(_("The account is already closed."))
    _require_no_open_assignments(target)

    # Аудит алдымен: жабылғанға дейінгі email мен аты-жөні сақталады.
    _audit(target, actor, AccountActionKind.CLOSE, reason)

    # Email мен никнейм босатылады: сол email-мен жаңа аккаунт тіркелуі мүмкін (ол ескі деректерді көрмейді).
    placeholder = f"closed-{target.pk}@closed.invalid"
    target.email = placeholder
    target.username = placeholder
    target.is_active = False
    target.set_unusable_password()
    target.save(update_fields=["email", "username", "is_active", "password"])

    old_avatar = profile.avatar.name if profile.avatar else ""
    storage = profile.avatar.storage
    profile.nickname = ""
    profile.avatar = ""
    profile.status = AccountStatus.CLOSED
    profile.save(update_fields=["nickname", "nickname_key", "avatar", "status"])
    if old_avatar:
        transaction.on_commit(lambda: storage.delete(old_avatar))

    _cleanup_personal_items(target)
    revoke_sessions(target)
    return target


def _cleanup_personal_items(user):
    """Ашық достық сұраулары қабылданбады деп белгіленеді; дедлайн еске салғыштары болдырылмайды."""
    from django.db.models import Q

    from community.models import FriendRequest, FriendStatus
    from mailer.outbox import cancel_pending

    FriendRequest.objects.filter(Q(from_user=user) | Q(to_user=user), status=FriendStatus.PENDING).update(
        status=FriendStatus.DECLINED, responded_at=timezone.now()
    )
    cancel_pending(deadline__owner=user)


def reassign_all(target, new_specialist, actor):
    """Маманның барлық жабылмаған өтінімдерін басқа белсенді маманға береді."""
    from tickets.services import reassign_open

    note = _("Reassigned by the administrator before blocking or closing the previous specialist's account.")
    moved = 0
    for ticket in list(open_assignments(target)):
        reassign_open(ticket, new_specialist, actor, note=note)
        moved += 1
    return moved



# Әкімшіден бір аккаунтқа жіберілетін сілтемелер шегі (барлық әкімшілер бойынша ортақ).
ADMIN_RESET_LIMIT = 3
ADMIN_RESET_WINDOW = timedelta(hours=24)


@transaction.atomic
def send_password_reset(target, actor, language=""):
    """Әкімші иесіне құпиясөзді қалпына келтіру сілтемесін жібереді (тек расталған email-ге) және аудитке жазады.

    Әкімші сілтемені көрмейді: ол тек outbox арқылы иесінің поштасына кетеді.
    Алушы аккаунтқа 24 сағатта ең көбі ADMIN_RESET_LIMIT сілтеме (аудит бойынша есептеледі).
    """
    from .password_reset import eligible, queue_link

    check_manageable(actor, target)
    _locked_profile(target)  # бір аккаунтқа қатар жіберулер шекті айналып өтпейді
    if not eligible(target):
        raise AccountActionError(_("A reset link can be sent only to an active account with a confirmed email."))
    recent = AccountAction.objects.filter(
        user=target, action=AccountActionKind.PASSWORD_RESET, created_at__gte=timezone.now() - ADMIN_RESET_WINDOW
    ).count()
    if recent >= ADMIN_RESET_LIMIT:
        raise AccountActionError(
            _("Too many reset links were sent to this account. Try again later: at most %(limit)s links in 24 hours.")
            % {"limit": ADMIN_RESET_LIMIT}
        )
    queue_link(target, language, by_admin=True)
    _audit(target, actor, AccountActionKind.PASSWORD_RESET)
    return target
