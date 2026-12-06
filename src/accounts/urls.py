from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("password-reset/", views.password_reset_request, name="password_reset"),
    path("password-reset/sent/", views.password_reset_sent, name="password_reset_sent"),
    path("password-reset/<uidb64>/<token>/", views.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("password-reset/done/", views.password_reset_complete, name="password_reset_complete"),
    path("verify-email/", views.verify_email, name="verify_email"),
    path("verify-email/send/", views.email_code_send, name="email_code_send"),
    path("cabinet/", views.dashboard, name="dashboard"),
    path("profile/", views.profile_edit, name="profile_edit"),
    path("profile/status-emails/", views.status_emails_update, name="status_emails_update"),
    path("profile/avatar/", views.avatar_upload, name="avatar_upload"),
    path("profile/avatar/delete/", views.avatar_delete, name="avatar_delete"),
    path("avatars/<int:user_id>/", views.avatar, name="avatar"),
    path("users/", views.user_list, name="user_list"),
    path("users/<int:user_id>/", views.user_detail, name="user_detail"),
    path("users/<int:user_id>/role/", views.change_role, name="change_role"),
    path("users/<int:user_id>/block/", views.account_block, name="account_block"),
    path("users/<int:user_id>/unblock/", views.account_unblock, name="account_unblock"),
    path("users/<int:user_id>/close/", views.account_close, name="account_close"),
    path("users/<int:user_id>/password-reset/", views.account_password_reset, name="account_password_reset"),
    path("users/<int:user_id>/reassign/", views.account_reassign, name="account_reassign"),
]
