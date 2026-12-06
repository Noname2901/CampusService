from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import DeliveryAttempt, OutboxMessage
from .outbox import SECRET_KINDS

# payload өрісі тікелей көрсетілмейді: оның орнына payload_display (құпия хаттарда — жасырын).
FIELDS = [f.name if f.name != "payload" else "payload_display" for f in OutboxMessage._meta.fields]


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
    fields = FIELDS
    readonly_fields = FIELDS

    @admin.display(description=_("Content"))
    def payload_display(self, obj):
        """Растау коды мен құпиясөз сілтемесі әкімшіде ешқашан көрсетілмейді — кезекте тұрғанда да."""
        if obj.kind in SECRET_KINDS:
            return _("Hidden: the email contains a one-time secret.")
        return obj.payload

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
