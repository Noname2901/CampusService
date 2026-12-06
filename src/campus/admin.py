from django.contrib import admin

from .models import Building, Equipment, IssueCategory, Room, WorkCalendarDay, Workstation


class NoDeleteAdmin(admin.ModelAdmin):
    """Қолданылған жазба жойылмайды, белсенді емес күйге ауыстырылады (CS-03)."""

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Building)
class BuildingAdmin(NoDeleteAdmin):
    list_display = ("code", "name_kk", "floors_count", "address", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name_kk", "name_ru", "name_en")


class WorkstationInline(admin.TabularInline):
    model = Workstation
    extra = 0
    can_delete = False


@admin.register(Room)
class RoomAdmin(NoDeleteAdmin):
    list_display = ("code", "building", "floor", "room_type", "capacity", "is_active")
    list_filter = ("building", "room_type", "floor", "is_active")
    search_fields = ("number", "building__code")
    inlines = [WorkstationInline]


@admin.register(Workstation)
class WorkstationAdmin(NoDeleteAdmin):
    list_display = ("__str__", "room", "label", "is_active")
    list_filter = ("room__building", "is_active")
    search_fields = ("label", "room__number")


@admin.register(Equipment)
class EquipmentAdmin(NoDeleteAdmin):
    list_display = ("inventory_number", "equipment_type", "room", "workstation", "model_name", "is_active")
    list_filter = ("equipment_type", "room__building", "is_active")
    search_fields = ("inventory_number", "model_name", "room__number")
    raw_id_fields = ("room", "workstation")


@admin.register(IssueCategory)
class IssueCategoryAdmin(NoDeleteAdmin):
    list_display = ("code", "name_kk", "name_ru", "name_en", "sort_order", "is_active")
    list_filter = ("is_active",)


@admin.register(WorkCalendarDay)
class WorkCalendarDayAdmin(admin.ModelAdmin):
    """CS-16: жұмыс күнтізбесінің ерекше күндері. Әдепкі кесте: дс–жм 09:00–18:00, үзіліс 13:00–14:00."""

    list_display = ("date", "kind", "name", "source")
    list_filter = ("kind",)
    search_fields = ("name", "source")
    date_hierarchy = "date"
