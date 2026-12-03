from django.contrib import admin

from .models import AccountAction, RoleChange


@admin.register(RoleChange)
class RoleChangeAdmin(admin.ModelAdmin):
    """Аудит журналы тек оқу үшін (NFR-07)."""

    list_display = ("changed_at", "user", "old_role", "new_role", "changed_by")
    list_filter = ("new_role",)
    search_fields = ("user__email", "changed_by__email")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AccountAction)
class AccountActionAdmin(admin.ModelAdmin):
    """Аккаунтты бұғаттау/жабу аудиті тек оқу үшін (NFR-07)."""

    list_display = ("created_at", "email_snapshot", "action", "actor", "reason")
    list_filter = ("action",)
    search_fields = ("email_snapshot", "name_snapshot", "actor__email")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
