from django.contrib import admin

from .models import ModerationLog, RulesAcceptance


@admin.register(RulesAcceptance)
class RulesAcceptanceAdmin(admin.ModelAdmin):
    """Ережелерді қабылдау журналы — тек оқу."""

    list_display = ("accepted_at", "user", "version")
    list_filter = ("version",)
    search_fields = ("user__email",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ModerationLog)
class ModerationLogAdmin(admin.ModelAdmin):
    """Модерация аудиті тек оқуға арналған (өзгертуге де, жоюға да болмайды)."""

    list_display = ("created_at", "actor", "action", "message")
    list_filter = ("action",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
