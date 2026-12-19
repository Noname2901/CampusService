from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from accounts.models import Role
from accounts.permissions import role_required
from accounts.services import get_role
from campus import qr
from campus.models import Room

from . import services
from . import photos
from .forms import AssignForm, PhotoForm, QueueFilterForm, ReportForm, TextForm, TicketForm
from .models import Status, Ticket
from .overdue import mark_assignment_overdue
from .reports import build_report
from .services import TransitionError

User = get_user_model()


# ---------- Өтінім беру (CS-04) ----------


@role_required(Role.STUDENT, Role.TEACHER)
@require_http_methods(["GET", "POST"])
def create(request):
    photos_on = photos.photos_enabled()
    status = 200
    if request.method == "POST":
        form = TicketForm(request.POST)
        photo_form = PhotoForm(request.POST, request.FILES)
        if request.POST.get("refresh"):
            # Корпус/қабат/аудитория өзгерді: тізімдерді жаңартып, мәтінді сақтаймыз.
            form = TicketForm(initial=request.POST.dict())
        elif form.is_valid():
            data = form.cleaned_data
            upload = request.FILES.get("photo") if photos_on else None
            try:
                if upload:
                    # Жарамсыз фото өтінім жасалмай тұрып қабылданбайды.
                    if not photo_form.is_valid():
                        raise photos.PhotoError(" ".join(photo_form.errors["photo"]))
                    photos.process_photo(upload)
                    upload.seek(0)
                ticket = services.create_ticket(
                    request.user,
                    data["room"],
                    data["category"],
                    data["description"],
                    data["workstation"],
                    data["equipment"],
                )
            except photos.PhotoError as error:
                form.add_error(None, str(error))
                status = 400
            except TransitionError as error:
                form.add_error(None, error.message)
            else:
                messages.success(
                    request,
                    _("Request %(number)s is registered. Status: %(status)s.")
                    % {"number": ticket.number, "status": ticket.get_status_display()},
                )
                if upload:
                    try:
                        photos.attach_photo(ticket, request.user, upload)
                    except photos.PhotoError as error:
                        messages.error(request, str(error))
                return redirect("ticket_detail", pk=ticket.pk)
        preset_room = None
    else:
        initial = {}
        device = qr.find_equipment(request.GET.get("equipment"))
        room_id = request.GET.get("room", "")
        preset_room = (
            device.room
            if device
            else Room.objects.active().filter(pk=int(room_id), building__is_active=True).select_related("building").first()
            if room_id.isdigit()
            else None
        )
        if preset_room:
            initial = {"building": preset_room.building.code, "floor": preset_room.floor, "room": preset_room.pk}
        elif request.GET.get("building"):
            initial = {"building": request.GET["building"]}
        if device:
            initial["equipment"] = str(device.pk)
            initial["workstation"] = device.workstation_id
        elif request.GET.get("equipment"):
            messages.warning(request, _("This equipment is no longer available. Choose the place manually."))
        form = TicketForm(initial=initial)
    return render(
        request,
        "tickets/create.html",
        {
            "form": form,
            "preset_room": preset_room,
            "photos_on": photos_on,
            "photo_max_mb": photos.PHOTO_MAX_BYTES // (1024 * 1024),
        },
        status=status,
    )


# ---------- Тізімдер ----------


@role_required(Role.STUDENT, Role.TEACHER)
def my_tickets(request):
    tickets = services.visible_tickets(request.user).filter(author=request.user).order_by("-created_at")
    page = Paginator(tickets, 25).get_page(request.GET.get("page"))
    return render(request, "tickets/my_list.html", {"page": page})


def queue_views(user, role):
    """Кезек көріністері (Jira Service Management-тегі «queues» сияқты): атауы және шарты."""
    views = [
        ("open", _("Open"), ~Q(status=Status.CLOSED)),
        ("unassigned", _("Not assigned"), Q(status=Status.NEW)),
    ]
    if role == Role.IT_SPECIALIST:
        views.append(("mine", _("Assigned to me"), Q(assignee=user) & ~Q(status=Status.CLOSED)))
    views += [
        ("in_work", _("In work"), Q(status__in=[Status.ASSIGNED, Status.IN_PROGRESS])),
        ("solved", _("Waiting for the author"), Q(status=Status.SOLVED)),
        ("closed", _("Closed"), Q(status=Status.CLOSED)),
        ("all", _("All requests"), Q()),
    ]
    return views


@role_required(Role.IT_SPECIALIST, Role.ADMIN)
def queue(request):
    """Ортақ кезек (CS-05, CS-07). Әдепкі рет: ең ескі «Жаңа» өтінімдер алдымен."""
    role = get_role(request.user)
    form = QueueFilterForm(request.GET or None)
    base = services.visible_tickets(request.user)
    views = queue_views(request.user, role)
    codes = [code for code, _, _ in views]
    current = request.GET.get("view")
    if current not in codes:
        # Мәртебе сүзгісі нақты берілсе, барлық өтінімдер ішінен іздейміз.
        current = "all" if request.GET.get("status") else "open"
    condition = next(cond for code, _, cond in views if code == current)

    counts = base.aggregate(**{code: Count("id", filter=cond) for code, _, cond in views})
    tickets = base.filter(condition)
    if form.is_bound:
        tickets = form.filter(tickets)
    tickets = tickets.annotate(
        is_new=Case(When(status=Status.NEW, then=Value(0)), default=Value(1), output_field=IntegerField())
    ).order_by("is_new", "created_at")
    page = Paginator(tickets, 25).get_page(request.GET.get("page"))
    if role == Role.ADMIN:
        # CS-16: «Тағайындау кешікті» белгісі тек әкімшінің кезегінде.
        page.object_list = mark_assignment_overdue(page.object_list)
    query = request.GET.copy()
    query.pop("page", None)
    filter_names = [name for name in form.fields if request.GET.get(name)]
    return render(
        request,
        "tickets/queue.html",
        {
            "form": form,
            "page": page,
            "query": query.urlencode(),
            "views": [(code, label, counts[code]) for code, label, _ in views],
            "current_view": current,
            "current_label": next(label for code, label, _ in views if code == current),
            "active_filters": len(filter_names),
            "is_filtered": bool(filter_names),
        },
    )


# ---------- Карточка және әрекеттер ----------


def _get_visible(request, pk):
    ticket = get_object_or_404(
        Ticket.objects.select_related("room__building", "workstation", "equipment__workstation", "category", "assignee", "author"), pk=pk
    )
    if not services.can_view(request.user, ticket):
        # CS-11: бөтен өтінім мазмұны көрсетілмейді.
        raise PermissionDenied
    return ticket


def _render_detail(request, ticket, status=200, **forms):
    actions = services.allowed_actions(request.user, ticket)
    context = {
        "ticket": ticket,
        "device_name": qr.display_name(ticket.equipment) if ticket.equipment else "",
        "show_inventory": get_role(request.user) in (Role.IT_SPECIALIST, Role.ADMIN),
        "actions": actions,
        "history": ticket.history.select_related("actor", "old_assignee", "new_assignee"),
        "comments": ticket.comments.select_related("author"),
        "assign_form": forms.get("assign_form") or AssignForm(initial={"specialist": ticket.assignee_id}),
        "solve_form": forms.get("solve_form") or TextForm(),
        "reopen_form": forms.get("reopen_form") or TextForm(),
        "comment_form": forms.get("comment_form") or TextForm(),
        "is_author": services.is_author(request.user, ticket),
        # CS-15: фото — тек өтінімді көре алатындарға (бұл бет сол тексерістен кейін ғана ашылады).
        "photo": photos.get_photo(ticket),
        "photo_form": forms.get("photo_form") or PhotoForm(),
        "can_attach_photo": photos.can_attach(request.user, ticket),
        "photo_max_mb": photos.PHOTO_MAX_BYTES // (1024 * 1024),
    }
    return render(request, "tickets/detail.html", context, status=status)


@role_required()
def detail(request, pk):
    ticket = _get_visible(request, pk)
    notification = request.GET.get("n")
    if notification and notification.isdigit():
        request.user.notifications.filter(pk=int(notification), ticket=ticket).update(is_read=True)
    return _render_detail(request, ticket)


@role_required()
@require_POST
def photo_upload(request, pk):
    """CS-15: автор өз өтініміне бір фото тіркейді. Қате болса — карточка қатемен, өтінім мен фото өзгермейді."""
    ticket = _get_visible(request, pk)
    if not services.is_author(request.user, ticket):
        raise PermissionDenied
    form = PhotoForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            photos.attach_photo(ticket, request.user, form.cleaned_data["photo"])
        except photos.PhotoError as error:
            form.add_error("photo", str(error))
            ticket.refresh_from_db()  # өтінімді осы аралықта жауып үлгеруі мүмкін
        else:
            messages.success(request, _("The photo is attached."))
            return redirect(f"{reverse('ticket_detail', args=[ticket.pk])}#photo")
    messages.error(request, _("The photo was not attached. The request and the current photo have not changed."))
    return _render_detail(request, ticket, status=400, photo_form=form)


@role_required()
@require_http_methods(["GET", "HEAD"])
def photo(request, pk):
    """Фото файлы — тек өтінімді көру құқығы бар пайдаланушыға (қойма жабық, тікелей сілтеме жоқ)."""
    ticket = _get_visible(request, pk)
    item = photos.get_photo(ticket)
    if item is None:
        raise Http404
    try:
        handle = item.image.open("rb")
    except Exception:  # noqa: BLE001 — файл қоймада жоқ не қойма қолжетімсіз
        raise Http404 from None
    response = FileResponse(handle, content_type=item.content_type)
    response["Content-Disposition"] = f'inline; filename="{ticket.number}{photos.FORMATS_BY_TYPE[item.content_type]}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'"
    return response


def _action(request, pk, perform, form_name=None, success_message=None):
    """Ортақ өңдеуші. Деректерді сервис тексереді:
    рұқсат жоқ — 403, ауысу мүмкін емес не мәтін жарамсыз — 422 (карточкада қатемен).
    """
    ticket = _get_visible(request, pk)
    try:
        perform(ticket)
    except TransitionError as error:
        messages.error(request, error.message)
        ticket.refresh_from_db()
        forms = {}
        if form_name == "assign_form":
            forms[form_name] = AssignForm(request.POST)
        elif form_name:
            forms[form_name] = TextForm(request.POST)
        return _render_detail(request, ticket, status=422, **forms)
    if success_message:
        messages.success(request, success_message)
    return redirect("ticket_detail", pk=ticket.pk)


def _text(request):
    return request.POST.get("text", "")


@require_POST
@role_required(Role.ADMIN)
def assign(request, pk):
    specialist_id = request.POST.get("specialist", "")
    specialist = User.objects.filter(pk=int(specialist_id)).first() if specialist_id.isdigit() else None
    return _action(
        request,
        pk,
        lambda t: services.assign(t, specialist, request.user),
        "assign_form",
        _("The specialist is assigned."),
    )


@require_POST
@role_required()
def start(request, pk):
    return _action(request, pk, lambda t: services.start(t, request.user), None, _("The request is in progress."))


@require_POST
@role_required()
def solve(request, pk):
    return _action(
        request,
        pk,
        lambda t: services.solve(t, request.user, _text(request)),
        "solve_form",
        _("The request is marked as solved."),
    )


@require_POST
@role_required()
def confirm(request, pk):
    return _action(request, pk, lambda t: services.confirm(t, request.user), None, _("Thank you! The request is closed."))


@require_POST
@role_required()
def reopen(request, pk):
    return _action(
        request,
        pk,
        lambda t: services.reopen(t, request.user, _text(request)),
        "reopen_form",
        _("The request is returned to work."),
    )


@require_POST
@role_required()
def comment(request, pk):
    return _action(
        request,
        pk,
        lambda t: services.add_comment(t, request.user, _text(request)),
        "comment_form",
        _("The comment is added."),
    )


# ---------- Хабарламалар (CS-12) ----------


@role_required()
def notifications(request):
    items = request.user.notifications.select_related("ticket", "ticket__room__building")
    page = Paginator(items, 30).get_page(request.GET.get("page"))
    return render(request, "tickets/notifications.html", {"page": page})


@require_POST
@role_required()
def notifications_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return redirect("notifications")


# ---------- Есеп (CS-14) ----------


@role_required(Role.ADMIN)
def report(request):
    today = timezone.localdate()
    if "date_from" in request.GET or "date_to" in request.GET:
        form = ReportForm(request.GET)
    else:
        form = ReportForm({"date_from": (today - timedelta(days=29)).isoformat(), "date_to": today.isoformat()})
    data = build_report(form.cleaned_data["date_from"], form.cleaned_data["date_to"]) if form.is_valid() else None
    return render(request, "tickets/report.html", {"form": form, "report": data})
