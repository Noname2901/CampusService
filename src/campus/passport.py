"""Аудитория паспорты және QR коды (product-plan.md, 4.1; 5-кезең).

Паспорт — жалпыға ашық бет. Онда тек аудитория туралы мәліметтер мен ашық өтінімдердің
жалпы саны көрсетіледі: авторлар, сипаттамалар және түсініктемелер жарияланбайды.
"""
from collections import Counter

import segno
from django.conf import settings
from django.db.models import Count
from django.urls import reverse
from django.utils.safestring import mark_safe

from .models import Equipment, EquipmentType, Room


def find_room(code):
    """«C-101» түріндегі кодтан белсенді аудиторияны табады; табылмаса — None."""
    building, _, number = (code or "").partition("-")
    if not building or not number:
        return None
    return (
        Room.objects.active()
        .filter(building__code__iexact=building, building__is_active=True, number=number)
        .select_related("building")
        .first()
    )


def passport_path(room):
    return reverse("room_passport", kwargs={"code": room.code})


def public_url(request, path):
    """QR ішіндегі толық мекенжай.

    Render-де RENDER_EXTERNAL_URL (https://….onrender.com) немесе DJANGO_PUBLIC_BASE_URL қолданылады,
    сондықтан QR әрқашан жалпыға ашық HTTPS мекенжайына апарады. Жергілікті ортада — сұраудың өз мекенжайы.
    """
    base = getattr(settings, "PUBLIC_BASE_URL", "")
    if base:
        return base.rstrip("/") + path
    return request.build_absolute_uri(path)


def qr_svg(url):
    """Басып шығаруға арналған QR (SVG, өлшемі CSS арқылы). Қате түзету деңгейі — M."""
    qr = segno.make(url, error="m")
    return mark_safe(qr.svg_inline(scale=1, border=2, dark="#060f2b", omitsize=True))


def summary(room):
    """Паспорттағы мәліметтер. Өтінімдер бойынша — тек жалпы сан."""
    from tickets.models import Status, Ticket

    equipment = Equipment.objects.active().filter(room=room)
    room_level = Counter(equipment.filter(workstation__isnull=True).values_list("equipment_type", flat=True))
    labels = dict(EquipmentType.choices)
    items = [
        {"type": code, "label": labels.get(code, code), "count": count}
        for code, count in sorted(room_level.items(), key=lambda item: list(labels).index(item[0]) if item[0] in labels else 99)
    ]
    workstations = room.workstations.active().aggregate(
        total=Count("id"),
    )["total"]
    computers = equipment.filter(equipment_type=EquipmentType.COMPUTER).count()
    open_tickets = Ticket.objects.filter(room=room).exclude(status=Status.CLOSED).count()
    return {
        "equipment": items,
        "workstations": workstations,
        "computers": computers,
        "open_tickets": open_tickets,
    }
