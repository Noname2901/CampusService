from django.urls import path

from . import views

urlpatterns = [
    path("", views.room_picker, name="room_picker"),
    path("<int:room_id>/", views.room_detail, name="room_detail"),
]

# Жалпыға ашық паспорт: қысқа мекенжай QR үшін (/p/C-101/).
passport_urlpatterns = [
    path("p/<str:code>/", views.passport, name="room_passport"),
    path("p/<str:code>/print/", views.passport_print, name="room_passport_print"),
    path("p/<str:code>/labels/", views.equipment_labels, name="equipment_labels"),
    path("p/<str:code>/qr.<str:kind>", views.room_qr, name="room_qr"),
    path("q/<int:pk>/", views.equipment_target, name="equipment_qr_target"),
    path("q/<int:pk>/qr.<str:kind>", views.equipment_qr, name="equipment_qr_image"),
]
