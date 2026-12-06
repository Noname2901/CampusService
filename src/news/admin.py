from django.contrib import admin

from .models import NewsItem


@admin.register(NewsItem)
class NewsItemAdmin(admin.ModelAdmin):
    """Тек қарау: жазбалар «Кампус жаңалықтары» бөлімінде news.services арқылы басқарылады."""

    list_display = ("title", "kind", "status", "starts_at", "published_at", "updated_at")
    list_filter = ("kind", "status")
    search_fields = ("title",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
