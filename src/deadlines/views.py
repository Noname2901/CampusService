from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from accounts.permissions import role_required
from mailer.models import MessageStatus

from .forms import DeadlineForm
from .models import Deadline
from .services import delete_deadline, save_deadline


def _own(request, pk):
    """Тек иесінің дедлайны. Бөтен дедлайн 404 береді: оның бар екені де ашылмайды."""
    return get_object_or_404(Deadline, pk=pk, owner=request.user)


def _reminder_state(deadline):
    if deadline.remind_at is None:
        return None
    message = deadline.outbox_messages.filter(deadline_version=deadline.version).order_by("-id").first()
    return message.status if message else MessageStatus.PENDING


@role_required()
def deadline_list(request):
    now = timezone.now()
    mine = Deadline.objects.filter(owner=request.user)
    upcoming = list(mine.filter(due_at__gte=now))
    past = list(mine.filter(due_at__lt=now).order_by("-due_at")[:20])
    for item in upcoming + past:
        item.reminder_state = _reminder_state(item)
    return render(request, "deadlines/list.html", {"upcoming": upcoming, "past": past})


@role_required()
@require_http_methods(["GET", "POST"])
def deadline_create(request):
    form = DeadlineForm(request.POST or None, instance=Deadline(owner=request.user))
    if request.method == "POST" and form.is_valid():
        save_deadline(form.instance, request.LANGUAGE_CODE)
        messages.success(request, _("The deadline is saved."))
        return redirect("deadline_list")
    return render(request, "deadlines/form.html", {"form": form, "is_new": True})


@role_required()
@require_http_methods(["GET", "POST"])
def deadline_edit(request, pk):
    deadline = _own(request, pk)
    form = DeadlineForm(request.POST or None, instance=deadline)
    if request.method == "POST" and form.is_valid():
        save_deadline(form.instance, request.LANGUAGE_CODE)
        messages.success(request, _("The deadline is updated."))
        return redirect("deadline_list")
    return render(request, "deadlines/form.html", {"form": form, "is_new": False, "deadline": deadline})


@role_required()
@require_http_methods(["GET", "POST"])
def deadline_delete(request, pk):
    deadline = _own(request, pk)
    if request.method == "POST":
        delete_deadline(deadline)
        messages.success(request, _("The deadline is deleted. Its reminder will not be sent."))
        return redirect("deadline_list")
    return render(request, "deadlines/confirm_delete.html", {"deadline": deadline})
