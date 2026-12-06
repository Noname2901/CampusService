from django.urls import path

from . import views

urlpatterns = [
    path("", views.chat, name="community_chat"),
    path("rules/", views.community_rules, name="community_rules"),
    path("messages/<int:pk>/report/", views.report, name="chat_report"),
    path("messages/<int:pk>/hide/", views.hide, name="chat_hide"),
    path("messages/<int:pk>/restore/", views.restore, name="chat_restore"),
    path("moderation/", views.moderation, name="chat_moderation"),
    path("students/", views.student_list, name="student_list"),
    path("students/<int:pk>/", views.student_profile, name="student_profile"),
    path("students/<int:pk>/friend-request/", views.friend_request_send, name="friend_request_send"),
    path("profile/", views.my_profile, name="my_profile"),
    path("friend-requests/<int:pk>/<str:answer>/", views.friend_request_respond, name="friend_request_respond"),
]
