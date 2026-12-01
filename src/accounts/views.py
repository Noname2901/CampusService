from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth import views as auth_views
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from .forms import LoginForm, RegistrationForm, RoleForm
from .models import Role
from .permissions import role_required
from .services import set_role

User = get_user_model()


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, _("Registration complete. Your role is Student."))
        return redirect("dashboard")
    return render(request, "accounts/register.html", {"form": form})


@role_required()
def dashboard(request):
    return render(request, "accounts/dashboard.html")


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
