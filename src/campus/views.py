from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _

from accounts.models import Role
from accounts.permissions import role_required

from .models import Building, Equipment, Room


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@role_required()
def room_picker(request):
    """Аудиторияны таңдау: корпус → қабат → аудитория.

    JavaScript-сіз де жұмыс істейді: әр қадам GET формасы арқылы жіберіледі.
    Қате немесе бір-біріне сәйкес келмейтін параметрлер елеусіз қалдырылады.
    """
    buildings = list(Building.objects.active())
    building = next((b for b in buildings if b.code == request.GET.get("building")), None)

    floors, rooms = [], []
    floor = room = None
    if building:
        floors = list(
            Room.objects.active()
            .filter(building=building)
            .order_by("floor")
            .values_list("floor", flat=True)
            .distinct()
        )
        floor = _int(request.GET.get("floor"))
        if floor not in floors:
            floor = None
    if floor is not None:
        rooms = list(Room.objects.active().filter(building=building, floor=floor).select_related("building"))
        room_id = _int(request.GET.get("room"))
        room = next((r for r in rooms if r.pk == room_id), None)
        if room and request.GET.get("open"):
            return redirect("room_detail", room_id=room.pk)

    return render(
        request,
        "campus/room_picker.html",
        {
            "buildings": buildings,
            "building": building,
            "floors": floors,
            "floor": floor,
            "rooms": rooms,
            "room": room,
        },
    )


@role_required()
def room_detail(request, room_id):
    room = get_object_or_404(Room.objects.active().select_related("building"), pk=room_id)
    room_equipment = Equipment.objects.active().filter(room=room, workstation__isnull=True)
    workstations = room.workstations.active().prefetch_related("equipment")
    return render(
        request,
        "campus/room_detail.html",
        {
            "room": room,
            "room_equipment": room_equipment,
            "workstations": workstations,
            "has_computers": Equipment.objects.active().filter(room=room, equipment_type="computer").exists(),
        },
    )


# ---------- Аудитория паспорты және QR (5-кезең) ----------


def passport(request, code):
    """Жалпыға ашық паспорт: кіру талап етілмейді (QR кодтан ашылады)."""
    from django.http import Http404

    from . import passport as pp

    room = pp.find_room(code)
    if room is None:
        raise Http404
    if room.code != code:
        return redirect("room_passport", code=room.code)
    return render(request, "campus/passport.html", {"room": room, **pp.summary(room)})


@role_required(Role.ADMIN)
def passport_print(request, code):
    """Есікке ілуге арналған басып шығару беті: аудитория нөмірі және паспортқа апаратын QR."""
    from django.http import Http404
    from django.utils import translation

    from . import passport as pp

    room = pp.find_room(code)
    if room is None:
        raise Http404
    url = pp.public_url(request, pp.passport_path(room))
    # Тақтайша үш тілде: оны кез келген келуші оқи алуы керек.
    captions = []
    for lang in ("kk", "ru", "en"):
        with translation.override(lang):
            captions.append((lang, _("Scan to report a problem in this classroom")))
    return render(
        request,
        "campus/passport_print.html",
        {"room": room, "url": url, "qr": pp.qr_svg(url), "captions": captions},
    )
