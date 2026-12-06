from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import Role
from accounts.permissions import role_required

from . import services, translation
from .forms import NewsForm
from .models import NewsItem, NewsKind, NewsStatus

PUBLISH = "publish"


@role_required()
@require_GET
def feed(request):
    """Кірген пайдаланушыға арналған толық лента: тек жарияланған жазбалар.
    Хабарландырулар — ең жаңасы бірінші, іс-шаралар — ең жақыны бірінші."""
    page = Paginator(services.announcements(), services.FEED_PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "news/feed.html", {"page": page, "events": services.upcoming_events(limit=None)})


@require_GET
def detail(request, pk):
    """Жалпыға ашық бет. Жоба мен жариялаудан алынған жазба — 404 (әкімшіге ғана алдын ала қарау)."""
    item = services.visible_item(request.user, pk)
    if item is None:
        raise Http404
    return render(request, "news/detail.html", {"item": item, "is_past": item.is_event and item.starts_at < timezone.now()})


@role_required(Role.ADMIN)
@require_GET
def manage_list(request):
    status = request.GET.get("status", "")
    items = NewsItem.objects.select_related("updated_by").order_by("-updated_at", "-id")
    if status in NewsStatus.values:
        items = items.filter(status=status)
    return render(
        request,
        "news/manage_list.html",
        {"items": items[:200], "statuses": NewsStatus.choices, "status": status, "now": timezone.now()},
    )


def _form_page(request, form, item, kind, status=200):
    return render(request, "news/manage_form.html", {"form": form, "item": item, "kind": kind,
                                                      "kind_label": NewsKind(kind).label}, status=status)


def _translate(request, item):
    if item.is_published and not translation.translate_item(item):
        messages.warning(request, _("Automatic translation is unavailable. The original text is visible on the site."))


def _save(request, form, item, kind):
    publish = request.POST.get("action") == PUBLISH
    item = services.save_item(request.user, item, form.cleaned_data, publish=publish)
    _translate(request, item)
    if publish:
        messages.success(request, _("The entry is published."))
    elif item.status == NewsStatus.PUBLISHED:
        messages.success(request, _("The changes are saved and visible on the site."))
    else:
        messages.success(request, _("The draft is saved. Guests and students do not see it."))
    return redirect("news_edit", pk=item.pk)


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def create(request, kind):
    if kind not in NewsKind.values:
        raise Http404
    form = NewsForm(request.POST or None, kind=kind)
    if request.method == "POST" and form.is_valid():
        return _save(request, form, NewsItem(kind=kind), kind)
    return _form_page(request, form, None, kind, status=400 if form.errors else 200)


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def edit(request, pk):
    item = get_object_or_404(NewsItem, pk=pk)
    initial = {
        "source_language": item.source_language,
        "title": item.title,
        "body": item.body,
        "starts_at": item.starts_at,
        "location": item.location,
    }
    form = NewsForm(request.POST or None, initial=initial, kind=item.kind, original_start=item.starts_at)
    if request.method == "POST" and form.is_valid():
        return _save(request, form, item, item.kind)
    return _form_page(request, form, item, item.kind, status=400 if form.errors else 200)


def _back(request, pk):
    return redirect("news_manage") if request.POST.get("back") == "list" else redirect("news_edit", pk=pk)


@role_required(Role.ADMIN)
@require_POST
def publish(request, pk):
    item = get_object_or_404(NewsItem, pk=pk)
    item = services.set_published(request.user, item, True)
    _translate(request, item)
    messages.success(request, _("The entry is published."))
    return _back(request, pk)


@role_required(Role.ADMIN)
@require_POST
def unpublish(request, pk):
    item = get_object_or_404(NewsItem, pk=pk)
    services.set_published(request.user, item, False)
    messages.success(request, _("The entry is unpublished. Guests and students no longer see it."))
    return _back(request, pk)
