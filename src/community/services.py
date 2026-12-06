"""Қауымдастық әрекеттері. Құқықтар осы жерде тексеріледі (403), ережелер — FriendshipError (422)."""
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import Role
from accounts.services import get_role

from .models import (
    MESSAGE_MAX_LENGTH,
    ChatMessage,
    FriendRequest,
    FriendStatus,
    MessageReport,
    ModerationAction,
    ModerationLog,
)


class FriendshipError(Exception):
    pass


class RulesNotAccepted(PermissionDenied):
    """Студент қауымдастық ережелерінің ағымдағы нұсқасын әлі қабылдамаған (5-кезең)."""


def require_rules(user):
    from .rules import has_accepted

    if not has_accepted(user):
        raise RulesNotAccepted


def is_student(user):
    return get_role(user) == Role.STUDENT


def _require(user, role):
    if get_role(user) != role:
        raise PermissionDenied


# ---------- Чат ----------


def post_message(author, text):
    _require(author, Role.STUDENT)
    require_rules(author)
    text = (text or "").strip()
    if not text or len(text) > MESSAGE_MAX_LENGTH:
        raise ValueError("invalid message")
    return ChatMessage.objects.create(author=author, text=text)


def report_message(message, reporter, reason=""):
    """Шағым. Қайталанған шағым жаңа жазба жасамайды. Өз хабарламасына шағымданбайды."""
    _require(reporter, Role.STUDENT)
    require_rules(reporter)
    if message.author_id == reporter.pk:
        raise FriendshipError(_("You cannot report your own message."))
    report, created = MessageReport.objects.get_or_create(
        message=message, reporter=reporter, defaults={"reason": (reason or "").strip()[:300]}
    )
    return created


@transaction.atomic
def set_hidden(message, actor, hidden):
    """Тек әкімші жасырады не қайтарады; әр әрекет ModerationLog аудитіне жазылады."""
    _require(actor, Role.ADMIN)
    message = ChatMessage.objects.select_for_update().get(pk=message.pk)
    if message.is_hidden == hidden:
        return message
    message.is_hidden = hidden
    message.hidden_by = actor if hidden else None
    message.hidden_at = timezone.now() if hidden else None
    message.save(update_fields=["is_hidden", "hidden_by", "hidden_at"])
    ModerationLog.objects.create(
        message=message, actor=actor, action=ModerationAction.HIDE if hidden else ModerationAction.RESTORE
    )
    return message


# ---------- Достар ----------


def _pair(a, b):
    return Q(from_user=a, to_user=b) | Q(from_user=b, to_user=a)


def relation(user, other):
    """(күй, сұрау): None | 'friends' | 'outgoing' | 'incoming'."""
    request = (
        FriendRequest.objects.filter(_pair(user, other), status__in=[FriendStatus.PENDING, FriendStatus.ACCEPTED])
        .order_by("-id")
        .first()
    )
    if request is None:
        return None, None
    if request.status == FriendStatus.ACCEPTED:
        return "friends", request
    return ("outgoing" if request.from_user_id == user.pk else "incoming"), request


def friends_of(user):
    from django.contrib.auth import get_user_model

    accepted = FriendRequest.objects.filter(Q(from_user=user) | Q(to_user=user), status=FriendStatus.ACCEPTED)
    ids = {r.to_user_id if r.from_user_id == user.pk else r.from_user_id for r in accepted}
    return get_user_model().objects.filter(pk__in=ids).order_by("first_name", "last_name")


def send_friend_request(from_user, to_user):
    _require(from_user, Role.STUDENT)
    if not is_student(to_user):
        raise PermissionDenied
    if from_user.pk == to_user.pk:
        raise FriendshipError(_("You cannot send a friend request to yourself."))
    state, _request = relation(from_user, to_user)
    if state == "friends":
        raise FriendshipError(_("You are already friends."))
    if state in ("outgoing", "incoming"):
        raise FriendshipError(_("There is already an open friend request between you."))
    try:
        # Қатар жіберілген сұраулар үшін соңғы қорғаныс — дерекқордағы бірегейлік шарты.
        with transaction.atomic():
            return FriendRequest.objects.create(from_user=from_user, to_user=to_user)
    except IntegrityError:
        raise FriendshipError(_("There is already an open friend request between you.")) from None


@transaction.atomic
def respond(request, user, accept):
    """Сұрауды тек алушы қабылдайды не қабылдамайды; тек ашық сұрау."""
    request = FriendRequest.objects.select_for_update().get(pk=request.pk)
    if request.to_user_id != user.pk:
        raise PermissionDenied
    if request.status != FriendStatus.PENDING:
        raise FriendshipError(_("This friend request has already been answered."))
    request.status = FriendStatus.ACCEPTED if accept else FriendStatus.DECLINED
    request.responded_at = timezone.now()
    request.save(update_fields=["status", "responded_at"])
    return request
