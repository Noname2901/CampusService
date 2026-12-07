from django.contrib import admin
from django.urls import include, path
from django.views.i18n import set_language

from campus.urls import passport_urlpatterns
from core import views

urlpatterns = [
    path("", views.home, name="home"),
    path("health/", views.health, name="health"),
    path("safety/", views.safety_support, name="safety_support"),
    path("i18n/setlang/", set_language, name="set_language"),
    path("accounts/", include("accounts.urls")),
    path("rooms/", include("campus.urls")),
    path("deadlines/", include("deadlines.urls")),
    path("community/", include("community.urls")),
    path("bagdar/", include("bagdar.urls")),
    path("news/", include("news.urls")),
    path("careers/", include("careers.urls")),
    path("library/", include("library.urls")),
    *passport_urlpatterns,  # /p/C-101/ — жалпыға ашық аудитория паспорты
    path("", include("tickets.urls")),
    path("admin/", admin.site.urls),
]
