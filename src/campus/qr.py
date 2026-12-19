"""Аудитория мен жабдықтың QR кодтары.

Жабдықтың тұрақты мекенжайы — /q/<id>/: оның ішінде инвентарлық нөмір де, жеке деректер де жоқ.
Жабдық басқа жұмыс орнына ауыстырылса да жапсырма жарамды болып қалады.
"""
import io
import re

import segno
from django.urls import reverse
from django.utils.translation import gettext as _

from .models import Equipment

PNG_SCALE = 16  # экраннан да, басып шығарғанда да анық оқылатын өлшем (≈ 600 px)


def png_bytes(url):
    buffer = io.BytesIO()
    segno.make(url, error="m").save(buffer, kind="png", scale=PNG_SCALE, border=4, dark="#060f2b", light="#ffffff")
    return buffer.getvalue()


def svg_bytes(url):
    buffer = io.BytesIO()
    segno.make(url, error="m").save(buffer, kind="svg", scale=8, border=4, dark="#060f2b", light="#ffffff")
    return buffer.getvalue()


def equipment_path(item):
    return reverse("equipment_qr_target", args=[item.pk])


def scannable():
    """QR арқылы өтінім беруге болатын жабдық: өзі де, орны да белсенді."""
    return (
        Equipment.objects.active()
        .filter(room__is_active=True, room__building__is_active=True)
        .exclude(workstation__is_active=False)
        .select_related("room__building", "workstation")
    )


def find_equipment(value):
    """Сұраныстағы мәннен белсенді жабдықты табады; табылмаса — None."""
    value = str(value or "")
    if not re.fullmatch(r"[0-9]{1,12}", value):
        return None
    item = scannable().filter(pk=int(value)).first()
    if item and item.workstation and item.workstation.room_id != item.room_id:
        return None
    return item


def workstation_number(workstation):
    """«PC-07» → «7». Санмен аяқталмаса — белгінің өзі."""
    if workstation is None:
        return ""
    match = re.search(r"([0-9]+)$", workstation.label)
    return str(int(match.group(1))) if match else workstation.label


def display_name(item):
    """Инвентарлық нөмірсіз атау: «Компьютер №7», «Проектор», «Wi-Fi нүктесі 2»."""
    label = item.get_equipment_type_display()
    if item.workstation:
        return _("%(type)s No. %(number)s") % {"type": label, "number": workstation_number(item.workstation)}
    # Бір аудиторияда бір түрдің бірнеше данасы болса — тұрақты реттік нөмірмен ажыратамыз.
    same = list(
        Equipment.objects.filter(
            room_id=item.room_id, workstation__isnull=True, equipment_type=item.equipment_type
        )
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    return f"{label} {same.index(item.pk) + 1}" if len(same) > 1 and item.pk in same else label


def room_devices(room):
    """Аудиториядағы QR берілетін жабдық: алдымен ортақ, содан кейін жұмыс орындары бойынша."""
    items = list(scannable().filter(room=room).order_by("equipment_type", "pk"))
    items.sort(key=lambda item: (item.workstation.label if item.workstation else "", item.equipment_type, item.pk))
    for item in items:
        item.public_name = display_name(item)
    return items
