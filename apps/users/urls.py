from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "users"

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("register/", views.ChooseRoleView.as_view(), name="choose_role"),
    path("register/<str:role>/", views.RegisterView.as_view(), name="register"),
    path("onboarding/", views.OnboardingView.as_view(), name="onboarding"),
    path("profile/", views.ProfileUpdateView.as_view(), name="profile"),
    path("password/", views.PasswordChangeView.as_view(), name="password"),
]
