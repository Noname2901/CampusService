from django.urls import path

from . import views

urlpatterns = [
    path("", views.room_picker, name="room_picker"),
    path("<int:room_id>/", views.room_detail, name="room_detail"),
]
