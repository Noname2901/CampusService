from django.contrib import admin

from .models import Comment, Notification, Ticket, TicketHistory


class ReadOnlyAdmin(admin.ModelAdmin):
    """Өтінімдер тек сайттың өз беттері арқылы өзгереді: Django admin-де тек қарау.

    Тарих журналын суперпайдаланушы да өзгерте не жоя алмайды (NFR-07, CS-10).
    """

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Ticket)
class TicketAdmin(ReadOnlyAdmin):
    list_display = ("number", "status", "room", "category", "author", "assignee", "created_at")
    list_filter = ("status", "category", "room__building")
    search_fields = ("number",)


@admin.register(TicketHistory)
class TicketHistoryAdmin(ReadOnlyAdmin):
    list_display = ("ticket", "kind", "old_status", "new_status", "actor", "created_at")
    list_filter = ("kind", "new_status")


@admin.register(Comment)
class CommentAdmin(ReadOnlyAdmin):
    list_display = ("ticket", "author", "created_at")


@admin.register(Notification)
class NotificationAdmin(ReadOnlyAdmin):
    list_display = ("recipient", "ticket", "kind", "status", "event_id", "is_read", "created_at")
