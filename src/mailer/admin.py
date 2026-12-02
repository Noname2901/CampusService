from django.contrib import admin

from .models import DeliveryAttempt, OutboxMessage


class AttemptInline(admin.TabularInline):
    model = DeliveryAttempt
    extra = 0
    can_delete = False
    readonly_fields = ("attempted_at", "success", "error")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(OutboxMessage)
class OutboxMessageAdmin(admin.ModelAdmin):
    """Жіберу журналы: тек қарау (әкімші рөлі де, суперпайдаланушы да өзгерте алмайды)."""

    list_display = ("created_at", "kind", "to_email", "status", "attempts", "send_after", "sent_at", "last_error")
    list_filter = ("status", "kind")
    search_fields = ("to_email", "dedupe_key")
    inlines = [AttemptInline]
    readonly_fields = [f.name for f in OutboxMessage._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
