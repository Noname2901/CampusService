from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from accounts.models import Role
from accounts.permissions import role_required

from . import rules, services
from .forms import MessageForm, ReportForm
from .models import ChatMessage, FriendRequest, FriendStatus, ModerationLog
from .services import FriendshipError

CHAT_PAGE = 100


def _students():
    return get_user_model().objects.filter(profile__role=Role.STUDENT, is_active=True)


def _chat_messages(user):
    qs = ChatMessage.objects.select_related("author", "author__profile").annotate(
        reported_by_me=Count("reports", filter=Q(reports__reporter=user))
    )
    return list(qs.order_by("-created_at", "-id")[:CHAT_PAGE])[::-1]


# ---------- Ортақ чат (тек студенттер) ----------


@role_required(Role.STUDENT)
@require_http_methods(["GET", "POST"])
def community_rules(request):
    """Қауымдастық ережелері. Қабылдағаннан кейін бірден чат ашылады.

    Форма студент көрген нұсқаны жібереді. Ол сервердегі ағымдағы нұсқамен сәйкес келмесе
    (мысалы, бет v1 кезінде ашылып, батырма v2 кезінде басылса), қабылдау жазылмайды:
    жаңа нұсқа көрсетіліп, растау қайта сұралады.
    """
    status = 200
    if request.method == "POST":
        seen = request.POST.get("version", "")
        if seen == str(rules.RULES_VERSION):
            rules.accept(request.user)
            return redirect("community_chat")
        messages.warning(request, _("The community rules have been updated. Please read the current version and accept it again."))
        status = 409
    return render(
        request,
        "community/rules.html",
        {"rules": rules.RULES, "version": rules.RULES_VERSION, "acceptance": rules.acceptance(request.user)},
        status=status,
    )


def _rules_gate(request):
    """Чатты оқу мен жазу алдындағы серверлік тексеру. Ережелер қабылданбаса — ережелер беті."""
    if rules.has_accepted(request.user):
        return None
    if request.GET.get("partial") == "1":
        # Фондық жаңарту: HTML-ді журналға салмау үшін 403 (chat.js оны елемейді).
        raise services.RulesNotAccepted
    if request.method == "POST":
        messages.warning(request, _("Accept the community rules to write in the chat."))
    return redirect("community_rules")


@role_required(Role.STUDENT)
@require_http_methods(["GET", "POST"])
def chat(request):
    gate = _rules_gate(request)
    if gate is not None:
        return gate
    form = MessageForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        services.post_message(request.user, form.cleaned_data["text"])
        return redirect(reverse("community_chat") + "#chat-end")
    items = _chat_messages(request.user)
    if request.GET.get("partial") == "1":
        return render(request, "community/chat_messages.html", {"chat_items": items})
    status = 400 if form.errors else 200
    return render(request, "community/chat.html", {"form": form, "chat_items": items, "report_form": ReportForm()}, status=status)


@role_required(Role.STUDENT)
@require_POST
def report(request, pk):
    gate = _rules_gate(request)
    if gate is not None:
        return gate
    message = get_object_or_404(ChatMessage, pk=pk, is_hidden=False)
    form = ReportForm(request.POST)
    reason = form.cleaned_data["reason"] if form.is_valid() else ""
    try:
        services.report_message(message, request.user, reason)
        messages.success(request, _("Thank you. The administrator will review the message."))
    except FriendshipError as error:
        messages.error(request, str(error))
    return redirect(reverse("community_chat") + f"#m{message.pk}")


# ---------- Модерация (тек әкімші) ----------


@role_required(Role.ADMIN)
def moderation(request):
    reported = (
        ChatMessage.objects.select_related("author", "hidden_by")
        .annotate(report_count=Count("reports"))
        .filter(report_count__gt=0)
        .prefetch_related("reports")
        .order_by("is_hidden", "-created_at")[:100]
    )
    recent = ChatMessage.objects.select_related("author").order_by("-created_at", "-id")[:30]
    log = ModerationLog.objects.select_related("actor", "message")[:20]
    return render(request, "community/moderation.html", {"reported": reported, "recent": recent, "log": log})


def _moderate(request, pk, hidden):
    message = get_object_or_404(ChatMessage, pk=pk)
    services.set_hidden(message, request.user, hidden)
    messages.success(request, _("The message is hidden.") if hidden else _("The message is visible again."))
    return redirect("chat_moderation")


@role_required(Role.ADMIN)
@require_POST
def hide(request, pk):
    return _moderate(request, pk, True)


@role_required(Role.ADMIN)
@require_POST
def restore(request, pk):
    return _moderate(request, pk, False)


# ---------- Студенттер және достар ----------


@role_required(Role.STUDENT)
def student_list(request):
    query = request.GET.get("q", "").strip()
    students = _students().select_related("profile").exclude(pk=request.user.pk).order_by("first_name", "last_name")
    if query:
        from accounts.profile import nickname_key

        for word in query.split()[:3]:
            # Никнейм бойынша да іздеу: регистр мен Unicode пішіні маңызды емес (NFKC + casefold).
            students = students.filter(
                Q(first_name__icontains=word) | Q(last_name__icontains=word) | Q(profile__nickname_key__contains=nickname_key(word))
            )
    return render(request, "community/student_list.html", {"students": students[:50], "query": query})


@role_required(Role.STUDENT)
def student_profile(request, pk):
    if pk == request.user.pk:
        return redirect("my_profile")
    other = _students().filter(pk=pk).first()
    if other is None:
        raise Http404
    state, friend_request = services.relation(request.user, other)
    return render(
        request, "community/profile.html", {"other": other, "state": state, "friend_request": friend_request}
    )


@role_required(Role.STUDENT)
@require_POST
def friend_request_send(request, pk):
    other = _students().filter(pk=pk).first()
    if other is None:
        raise Http404
    try:
        services.send_friend_request(request.user, other)
        messages.success(request, _("The friend request is sent."))
    except FriendshipError as error:
        messages.error(request, str(error))
    return redirect("student_profile", pk=pk)


@role_required(Role.STUDENT)
def my_profile(request):
    incoming = FriendRequest.objects.filter(to_user=request.user, status=FriendStatus.PENDING).select_related("from_user")
    outgoing = FriendRequest.objects.filter(from_user=request.user, status=FriendStatus.PENDING).select_related("to_user")
    return render(
        request,
        "community/my_profile.html",
        {"incoming": incoming, "outgoing": outgoing, "friends": services.friends_of(request.user)},
    )


@role_required(Role.STUDENT)
@require_POST
def friend_request_respond(request, pk, answer):
    if answer not in ("accept", "decline"):
        raise Http404
    # Тек өзіне келген сұрау: бөтен сұрау 404 (бар екені де ашылмайды).
    friend_request = get_object_or_404(FriendRequest, pk=pk, to_user=request.user)
    try:
        services.respond(friend_request, request.user, answer == "accept")
        messages.success(
            request, _("The friend request is accepted.") if answer == "accept" else _("The friend request is declined.")
        )
    except FriendshipError as error:
        messages.error(request, str(error))
    return redirect("my_profile")
