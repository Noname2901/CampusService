from django.urls import path

from . import views

urlpatterns = [
    path("requests/new/", views.create, name="ticket_create"),
    path("requests/my/", views.my_tickets, name="my_tickets"),
    path("requests/queue/", views.queue, name="queue"),
    path("requests/<int:pk>/", views.detail, name="ticket_detail"),
    path("requests/<int:pk>/assign/", views.assign, name="ticket_assign"),
    path("requests/<int:pk>/start/", views.start, name="ticket_start"),
    path("requests/<int:pk>/solve/", views.solve, name="ticket_solve"),
    path("requests/<int:pk>/confirm/", views.confirm, name="ticket_confirm"),
    path("requests/<int:pk>/reopen/", views.reopen, name="ticket_reopen"),
    path("requests/<int:pk>/comment/", views.comment, name="ticket_comment"),
    path("requests/<int:pk>/photo/", views.photo, name="ticket_photo"),
    path("requests/<int:pk>/photo/upload/", views.photo_upload, name="ticket_photo_upload"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/read/", views.notifications_read, name="notifications_read"),
    path("reports/", views.report, name="report"),
]
