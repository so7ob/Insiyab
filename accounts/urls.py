from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.SignIn.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("profile/", views.profile, name="profile"),
    path("avatar/", views.avatar, name="avatar"),
    path("password/", views.ChangePassword.as_view(), name="password_change"),
    path("reset/", views.SendReset.as_view(), name="password_reset"),
    path("reset/email/", auth_views.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path(
        "reset/final/", auth_views.PasswordResetCompleteView.as_view(), name="password_reset_complete"
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path("users/", views.users, name="users"),
    path("users/create/", views.create_member, name="user_create"),
    path("users/<int:pk>/", views.update_member, name="user_edit"),
    path("users/<int:pk>/password/", views.set_member_password, name="user_password"),
    path("invitations/", views.invitations, name="invitations"),
    path("invitations/<int:pk>/revoke/", views.revoke_invitation, name="invite_revoke"),
    path("join/", views.invite_accept, name="invite_accept"),
    path("join/<str:code>/", views.invite_open, name="invite_open"),
]
