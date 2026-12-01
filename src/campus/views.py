from django.shortcuts import get_object_or_404, redirect, render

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
