from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import Role
from accounts.permissions import role_required

from . import services, translation
from .forms import OfferForm
from .models import CareerOffer, OfferKind, OfferStatus

PUBLISH = "publish"


@role_required(Role.STUDENT, Role.ADMIN)
@require_GET
def offer_list(request):
    """Студент беті: тек жарияланған және мерзімі өтпеген карточкалар; ?type= бойынша сүзгі."""
    kind = request.GET.get("type", "")
    if kind not in OfferKind.values:
        kind = ""
    offers = services.visible_offers(kind=kind or None)
    return render(request, "careers/list.html", {"offers": offers, "kind": kind, "kinds": OfferKind.choices})


@role_required(Role.ADMIN)
@require_GET
def manage_list(request):
    status = request.GET.get("status", "")
    offers = CareerOffer.objects.select_related("updated_by").order_by("-updated_at", "-id")
    if status in OfferStatus.values:
        offers = offers.filter(status=status)
    return render(request, "careers/manage_list.html", {
        "offers": offers[:200], "statuses": OfferStatus.choices, "status": status, "today": services.today(),
    })


def _form_page(request, form, offer, status=200):
    return render(request, "careers/manage_form.html", {"form": form, "offer": offer, "today": services.today()}, status=status)


def _translate(request, offer):
    """Gemini тек осында шақырылады: жариялағанда не жарияланған мәтінді өңдегенде."""
    if offer.is_published and not translation.translate_offer(offer):
        messages.warning(request, _("Automatic translation is unavailable. The original text is visible on the site."))


def _save(request, form, offer):
    publish = request.POST.get("action") == PUBLISH
    offer = services.save_offer(request.user, offer, form.cleaned_data, publish=publish)
    _translate(request, offer)
    if publish:
        messages.success(request, _("The card is published."))
    elif offer.is_published:
        messages.success(request, _("The changes are saved and visible to students."))
    else:
        messages.success(request, _("The draft is saved. Students do not see it."))
    if offer.is_published and services.is_expired(offer):
        messages.warning(request, _("The application deadline has passed, so students do not see this card."))
    return redirect("career_edit", pk=offer.pk)


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def create(request):
    form = OfferForm(request.POST or None, initial={"kind": request.GET.get("type") or OfferKind.INTERNSHIP})
    if request.method == "POST" and form.is_valid():
        return _save(request, form, CareerOffer())
    return _form_page(request, form, None, status=400 if form.errors else 200)


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def edit(request, pk):
    offer = get_object_or_404(CareerOffer, pk=pk)
    initial = {f: getattr(offer, f) for f in (*services.FIELDS, "source_language")}
    form = OfferForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        return _save(request, form, offer)
    return _form_page(request, form, offer, status=400 if form.errors else 200)


def _back(request, pk):
    return redirect("career_manage") if request.POST.get("back") == "list" else redirect("career_edit", pk=pk)


@role_required(Role.ADMIN)
@require_POST
def publish(request, pk):
    offer = services.set_published(request.user, get_object_or_404(CareerOffer, pk=pk), True)
    _translate(request, offer)
    messages.success(request, _("The card is published."))
    if services.is_expired(offer):
        messages.warning(request, _("The application deadline has passed, so students do not see this card."))
    return _back(request, pk)


@role_required(Role.ADMIN)
@require_POST
def unpublish(request, pk):
    services.set_published(request.user, get_object_or_404(CareerOffer, pk=pk), False)
    messages.success(request, _("The card is unpublished. Students no longer see it."))
    return _back(request, pk)
