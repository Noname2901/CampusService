from django.contrib import admin
from django.urls import include, path
from django.views.i18n import set_language

from core import views

urlpatterns = [
    path("", views.home, name="home"),
    path("health/", views.health, name="health"),
    path("i18n/setlang/", set_language, name="set_language"),
    path("accounts/", include("accounts.urls")),
    path("rooms/", include("campus.urls")),
    path("", include("tickets.urls")),
    path("admin/", admin.site.urls),
]
