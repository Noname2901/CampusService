from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.http import Http404
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import Role
from accounts.permissions import role_required

from . import services
from .forms import ItemForm
from .models import MATERIAL_LANGUAGES, ItemStatus, LibraryItem, Topic

PUBLISH = "publish"


READERS = (Role.STUDENT, Role.TEACHER, Role.ADMIN)


def _filter_links(q, topic, lang):
    """Сүзгі «чиптері»: әр сілтеме қалған параметрлерді (іздеу, екінші сүзгі) сақтайды, бетті 1-ге қайтарады."""
    def href(**change):
        params = {"q": q, "topic": topic, "lang": lang, **change}
        return "?" + urlencode({k: v for k, v in params.items() if v})
    topics = [{"label": _("All topics"), "href": href(topic=""), "current": not topic}]
    topics += [{"label": label, "href": href(topic=value), "current": topic == value} for value, label in Topic.choices]
    langs = [{"label": _("All languages"), "href": href(lang=""), "current": not lang}]
    langs += [{"label": label, "href": href(lang=value), "current": lang == value, "lang": value}
              for value, label in MATERIAL_LANGUAGES]
    return topics, langs


@role_required(*READERS)
@require_GET
def catalog(request):
    """Каталог: тек жарияланған жазбалар; ?q= іздеу, ?topic= және ?lang= сүзгілер, ?page= беттеу.

    Сүзгілер іздеу формасында (жасырын өрістер), беттеуде және «Сақтау» батырмасынан кейін сақталады.
    """
    q = services.clean_query(request.GET.get("q"))
    topic = services.clean_topic(request.GET.get("topic"))
    lang = services.clean_language(request.GET.get("lang"))
    page = Paginator(services.catalog(q, topic, lang), services.PAGE_SIZE).get_page(request.GET.get("page"))
    topics, langs = _filter_links(q, topic, lang)
    params = {k: v for k, v in (("q", q), ("topic", topic), ("lang", lang)) if v}
    return render(request, "library/catalog.html", {
        "page": page, "q": q, "topic": topic, "lang": lang, "query": urlencode(params),
        "filtered": bool(params), "topic_links": topics, "lang_links": langs,
        "topic_label": dict(Topic.choices).get(topic, ""), "lang_label": dict(MATERIAL_LANGUAGES).get(lang, ""),
        "saved": services.saved_ids(request.user, page.object_list),
        "saved_count": services.saved_items(request.user).count(), "tab": "catalog",
    })


@role_required(*READERS)
@require_GET
def saved(request):
    """«Сақталғандар»: тек өз аккаунтының тізімі және тек жарияланған жазбалар."""
    items = services.saved_items(request.user)
    page = Paginator(items, services.PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "library/saved.html", {
        "page": page, "query": "", "saved": {item.pk for item in page.object_list},
        "saved_count": page.paginator.count, "tab": "saved",
    })


def _next(request, default):
    url = request.POST.get("next", "")
    if url and url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return url
    return default


@role_required(*READERS)
@require_POST
def save(request, pk):
    item, created = services.save_for(request.user, pk)
    if item is None:
        raise Http404
    if created:
        messages.success(request, _("Added to Saved. The list is linked to your account and opens on any device."))
    else:
        messages.info(request, _("This entry is already in Saved."))
    return redirect(f"{_next(request, reverse('library_catalog'))}#item-{pk}")


@role_required(*READERS)
@require_POST
def unsave(request, pk):
    if services.unsave_for(request.user, pk):
        messages.success(request, _("Removed from Saved."))
    return redirect(f"{_next(request, reverse('library_saved'))}#item-{pk}")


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
