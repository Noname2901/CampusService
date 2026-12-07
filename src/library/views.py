from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import Role
from accounts.permissions import role_required

from . import services
from .forms import ItemForm
from .models import ItemStatus, LibraryItem

PUBLISH = "publish"


@role_required(Role.STUDENT, Role.TEACHER, Role.ADMIN)
@require_GET
def catalog(request):
    """Каталог: тек жарияланған жазбалар; ?q= атауы не авторы бойынша іздеу; ?page= беттеу."""
    q = services.clean_query(request.GET.get("q"))
    page = Paginator(services.catalog(q), services.PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "library/catalog.html", {
        "page": page, "q": q, "query": urlencode({"q": q}) if q else "",
    })


@role_required(Role.ADMIN)
@require_GET
def manage_list(request):
    status = request.GET.get("status", "")
    q = services.clean_query(request.GET.get("q"))
    items = LibraryItem.objects.order_by("-updated_at", "-id")
    if status in ItemStatus.values:
        items = items.filter(status=status)
    else:
        status = ""
    items = services.search(items, q)
    params = {k: v for k, v in (("status", status), ("q", q)) if v}
    page = Paginator(items, 20).get_page(request.GET.get("page"))
    return render(request, "library/manage_list.html", {
        "page": page, "statuses": ItemStatus.choices, "status": status, "q": q, "query": urlencode(params),
    })


def _form_page(request, form, item, status=200):
    return render(request, "library/manage_form.html", {"form": form, "item": item}, status=status)


def _save(request, form, item):
    publish = request.POST.get("action") == PUBLISH
    item = services.save_item(request.user, item, form.cleaned_data, publish=publish)
    if publish:
        messages.success(request, _("The entry is published."))
    elif item.is_published:
        messages.success(request, _("The changes are saved and visible in the catalog."))
    else:
        messages.success(request, _("The draft is saved. Only administrators see it."))
    return redirect("library_edit", pk=item.pk)


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def create(request):
    form = ItemForm(request.POST or None, initial={"kind": "book"})
    if request.method == "POST" and form.is_valid():
        return _save(request, form, LibraryItem())
    return _form_page(request, form, None, status=400 if form.errors else 200)


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def edit(request, pk):
    item = get_object_or_404(LibraryItem, pk=pk)
    form = ItemForm(request.POST or None, initial={f: getattr(item, f) for f in services.FIELDS})
    if request.method == "POST" and form.is_valid():
        return _save(request, form, item)
    return _form_page(request, form, item, status=400 if form.errors else 200)


def _back(request, pk):
    return redirect("library_manage") if request.POST.get("back") == "list" else redirect("library_edit", pk=pk)


@role_required(Role.ADMIN)
@require_POST
def publish(request, pk):
    services.set_published(request.user, get_object_or_404(LibraryItem, pk=pk), True)
    messages.success(request, _("The entry is published."))
    return _back(request, pk)


@role_required(Role.ADMIN)
@require_POST
def unpublish(request, pk):
    services.set_published(request.user, get_object_or_404(LibraryItem, pk=pk), False)
    messages.success(request, _("The entry is unpublished. Only administrators see it now."))
    return _back(request, pk)
