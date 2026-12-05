import math

from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth import views as auth_views
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from django.views.decorators.http import require_http_methods, require_POST

from . import throttle
from .forms import NICKNAME_TAKEN, AvatarForm, LoginForm, ProfileForm, RegistrationForm, RoleForm
from .models import Role
from .permissions import role_required
from .services import NicknameTaken, get_role, remove_avatar, set_avatar, set_role, update_profile

User = get_user_model()


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        # Бұғат болса, құпиясөзді тексермей 429 қайтарамыз (accounts/throttle.py).
        seconds = throttle.lock_seconds(request.POST.get("username"), throttle.client_ip(request))
        if seconds:
            form = self.get_form_class()(request, initial={"username": request.POST.get("username", "")})
            minutes = max(1, math.ceil(seconds / 60))
            context = self.get_context_data(form=form)
            context["throttle_message"] = ngettext(
                "Too many failed attempts. Try again in %(minutes)s minute.",
                "Too many failed attempts. Try again in %(minutes)s minutes.",
                minutes,
            ) % {"minutes": minutes}
            response = self.render_to_response(context, status=429)
            response["Retry-After"] = str(seconds)
            return response
        return super().post(request, *args, **kwargs)


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    # QR → паспорт → «Ақау туралы хабарлау» → тіркелу: таңдалған аудитория сақталады (5-кезең).
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = ""
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user, backend="accounts.backends.ThrottledModelBackend")
        messages.success(request, _("Registration complete. Your role is Student."))
        return redirect(next_url or "dashboard")
    return render(request, "accounts/register.html", {"form": form, "next": next_url})


@role_required()
def dashboard(request):
    from tickets.dashboard import dashboard_context

    role = get_role(request.user)
    return render(
        request,
        "accounts/dashboard.html",
        # IT маманының кабинеті бүйірлік мәзірден кейінгі бүкіл енді пайдаланады.
        {"board": dashboard_context(request.user, role), "page_wide": role == Role.IT_SPECIALIST},
    )


@role_required(Role.ADMIN)
def user_list(request):
    from .models import AccountStatus

    query = request.GET.get("q", "").strip()
    role = request.GET.get("role", "")
    status = request.GET.get("status", "")
    users = User.objects.select_related("profile").order_by("last_name", "first_name", "id")
    if query:
        users = users.filter(
            Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
        )
    if role in Role.values:
        users = users.filter(profile__role=role)
    if status in AccountStatus.values:
        users = users.filter(profile__status=status)
    page = Paginator(users, 50).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "accounts/user_list.html",
        {
            "page": page, "query": query, "roles": Role.choices, "statuses": AccountStatus.choices,
            "role_filter": role, "status_filter": status, "filter_query": params.urlencode(),
        },
    )


@role_required(Role.ADMIN)
def user_detail(request, user_id, close_form=None, block_form=None, status=200):
    from tickets.services import active_specialists

    from . import lifecycle
    from .forms import BlockAccountForm, CloseAccountForm
    from .models import AccountAction, RoleChange

    target = get_object_or_404(User.objects.select_related("profile"), pk=user_id)
    manageable = lifecycle.can_manage(request.user, target)
    assignments = list(lifecycle.open_assignments(target)) if get_role(target) == Role.IT_SPECIALIST else []
    return render(
        request,
        "accounts/user_detail.html",
        {
            "target": target,
            "target_role": get_role(target),
            "manageable": manageable,
            "roles": Role.choices,
            "assignments": assignments,
            "specialists": active_specialists().exclude(pk=target.pk),
            "block_form": block_form or BlockAccountForm(),
            "close_form": close_form or CloseAccountForm(),
            "account_actions": AccountAction.objects.filter(user=target).select_related("actor")[:50],
            "role_changes": RoleChange.objects.filter(user=target).select_related("changed_by")[:50],
        },
        status=status,
    )


def _manage(request, user_id, action, success):
    """Ортақ: құқықты тексеру (403), әрекет, хабарлама, пайдаланушы бетіне оралу."""
    from . import lifecycle

    target = get_object_or_404(User, pk=user_id)
    lifecycle.check_manageable(request.user, target)
    try:
        action(target)
    except lifecycle.AccountActionError as error:
        messages.error(request, str(error))
        return user_detail(request, user_id, status=422)
    messages.success(request, success)
    return redirect("user_detail", user_id=target.pk)


@require_POST
@role_required(Role.ADMIN)
def account_block(request, user_id):
    from . import lifecycle
    from .forms import BlockAccountForm

    form = BlockAccountForm(request.POST)
    reason = form.cleaned_data["reason"] if form.is_valid() else ""
    return _manage(request, user_id, lambda t: lifecycle.block_account(t, request.user, reason),
                   _("The account is blocked. Active sessions are ended."))


@require_POST
@role_required(Role.ADMIN)
def account_unblock(request, user_id):
    from . import lifecycle

    return _manage(request, user_id, lambda t: lifecycle.unblock_account(t, request.user),
                   _("The account is unblocked."))


@require_POST
@role_required(Role.ADMIN)
def account_close(request, user_id):
    from . import lifecycle
    from .forms import CloseAccountForm

    target = get_object_or_404(User, pk=user_id)
    lifecycle.check_manageable(request.user, target)
    form = CloseAccountForm(request.POST)
    if not form.is_valid():
        return user_detail(request, user_id, close_form=form, status=400)
    return _manage(request, user_id, lambda t: lifecycle.close_account(t, request.user, form.cleaned_data["reason"]),
                   _("The account is closed. Its requests and audit are kept."))


@require_POST
@role_required(Role.ADMIN)
def account_reassign(request, user_id):
    """IT маманының жабылмаған өтінімдерін басқа белсенді маманға беру (бұғаттау не жабу алдында)."""
    from tickets.services import TransitionError, reassign_open

    from . import lifecycle

    target = get_object_or_404(User, pk=user_id)
    lifecycle.check_manageable(request.user, target)
    specialist_id = request.POST.get("specialist", "")
    specialist = User.objects.filter(pk=int(specialist_id)).first() if specialist_id.isdigit() else None
    ticket_id = request.POST.get("ticket", "")
    try:
        if ticket_id.isdigit():
            ticket = get_object_or_404(lifecycle.open_assignments(target), pk=int(ticket_id))
            reassign_open(ticket, specialist, request.user,
                          note=_("Reassigned by the administrator before blocking or closing the previous specialist's account."))
            moved = 1
        else:
            moved = lifecycle.reassign_all(target, specialist, request.user)
    except TransitionError as error:
        messages.error(request, str(error))
        return user_detail(request, user_id, status=422)
    messages.success(request, ngettext("%(n)s request is reassigned.", "%(n)s requests are reassigned.", moved) % {"n": moved})
    return redirect("user_detail", user_id=target.pk)


@require_POST
@role_required(Role.ADMIN)
def change_role(request, user_id):
    from . import lifecycle
    from .models import AccountStatus

    target = get_object_or_404(User, pk=user_id)
    form = RoleForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Choose a role from the list."))
    elif target.pk == request.user.pk:
        raise PermissionDenied
    elif lifecycle.account_status(target) == AccountStatus.CLOSED:
        messages.error(request, _("The role of a closed account cannot be changed."))
    elif (
        get_role(target) == Role.IT_SPECIALIST
        and form.cleaned_data["role"] != Role.IT_SPECIALIST
        and lifecycle.open_assignments(target).exists()
    ):
        messages.error(request, _("This IT specialist still has open requests. Reassign them to another active specialist first."))
    else:
        changed = set_role(target, form.cleaned_data["role"], actor=request.user)
        if changed:
            messages.success(
                request,
                _("Role of %(name)s changed to: %(role)s.")
                % {"name": target.get_full_name() or target.email, "role": Role(form.cleaned_data["role"]).label},
            )
    next_url = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = reverse("user_list")
    return redirect(next_url)


# ---------- Өз профилін өңдеу (кез келген кірген пайдаланушы) ----------
# URL-да пайдаланушы id жоқ: әрқашан request.user өңделеді, бөтен профильге қол жетпейді.


def _profile_page(request, form, avatar_form, status=200):
    from .profile import avatars_enabled

    return render(
        request,
        "accounts/profile_edit.html",
        {"form": form, "avatar_form": avatar_form, "avatars_enabled": avatars_enabled()},
        status=status,
    )


@role_required()
@require_http_methods(["GET", "POST"])
def profile_edit(request):
    from .models import Profile

    profile, _created = Profile.objects.get_or_create(user=request.user)
    initial = {"first_name": request.user.first_name, "last_name": request.user.last_name, "nickname": profile.nickname}
    form = ProfileForm(request.POST or None, initial=initial, user=request.user)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            update_profile(request.user, data["first_name"], data["last_name"], data["nickname"])
        except NicknameTaken:
            # Тексеруден кейін басқа біреу дәл осы никнеймді сақтап үлгерді.
            form.add_error("nickname", NICKNAME_TAKEN)
        else:
            messages.success(request, _("The profile is saved."))
            return redirect("profile_edit")
    return _profile_page(request, form, AvatarForm(), status=400 if form.errors else 200)


@role_required()
@require_POST
def avatar_upload(request):
    from .profile import AvatarError, avatars_enabled

    if not avatars_enabled():
        raise PermissionDenied
    avatar_form = AvatarForm(request.POST, request.FILES)
    if avatar_form.is_valid():
        try:
            set_avatar(request.user, avatar_form.cleaned_data["avatar"])
        except AvatarError as error:
            avatar_form.add_error("avatar", str(error))
        else:
            messages.success(request, _("The avatar is updated."))
            return redirect("profile_edit")
    form = ProfileForm(
        initial={"first_name": request.user.first_name, "last_name": request.user.last_name,
                 "nickname": request.user.profile.nickname},
        user=request.user,
    )
    return _profile_page(request, form, avatar_form, status=400)


@role_required()
@require_POST
def avatar_delete(request):
    remove_avatar(request.user)
    messages.success(request, _("The avatar is deleted. Your initials are shown instead."))
    return redirect("profile_edit")


@role_required()
@require_http_methods(["GET", "HEAD"])
def avatar(request, user_id):
    """Аватарды тек кірген пайдаланушыларға береді (bucket жабық). Нұсқа URL-дағы ?v= арқылы ауысады."""
    from django.http import FileResponse, Http404

    from .models import Profile

    profile = Profile.objects.filter(user_id=user_id).first()
    if profile is None or not profile.avatar:
        raise Http404
    try:
        handle = profile.avatar.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404 from None
    response = FileResponse(handle, content_type="image/webp")
    response["Cache-Control"] = "private, max-age=604800, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'"
    return response
