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
from .forms import LoginForm, RegistrationForm, RoleForm
from .models import Role
from .permissions import role_required
from .services import get_role, set_role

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
    return render(request, "accounts/dashboard.html", {"board": dashboard_context(request.user, role)})


@role_required(Role.ADMIN)
def user_list(request):
    query = request.GET.get("q", "").strip()
    users = User.objects.select_related("profile").order_by("last_name", "first_name", "id")
    if query:
        users = users.filter(
            Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
        )
    page = Paginator(users, 50).get_page(request.GET.get("page"))
    return render(
        request,
        "accounts/user_list.html",
        {"page": page, "query": query, "roles": Role.choices},
    )


@require_POST
@role_required(Role.ADMIN)
def change_role(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    form = RoleForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Choose a role from the list."))
    elif target.pk == request.user.pk:
        raise PermissionDenied
    else:
        changed = set_role(target, form.cleaned_data["role"], actor=request.user)
        if changed:
            messages.success(
                request,
                _("Role of %(name)s changed to: %(role)s.")
                % {"name": target.get_full_name() or target.email, "role": Role(form.cleaned_data["role"]).label},
            )
    return redirect(request.POST.get("next") or reverse("user_list"))
