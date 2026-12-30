from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import FormView, TemplateView, UpdateView

from .forms import (
    PROFILE_FORMS,
    SELF_EDIT_FORMS,
    LoginForm,
    RegistrationForm,
    StyledPasswordChangeForm,
    SubjectChoiceForm,
)
from .models import CustomUser
from .services import ensure_profile, register_user

Role = CustomUser.Role


class LoginView(auth_views.LoginView):
    template_name = "users/login.html"
    form_class = LoginForm
    redirect_authenticated_user = True


class ChooseRoleView(TemplateView):
    template_name = "users/choose_role.html"


class RegisterView(FormView):
    template_name = "users/register.html"
    form_class = RegistrationForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("dashboard:home")
        if kwargs["role"] not in CustomUser.SELF_REGISTER_ROLES:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        user = register_user(form, self.kwargs["role"])
        login(self.request, user, backend="apps.users.backends.EmailOrPhoneBackend")
        return redirect("users:onboarding")

    def get_context_data(self, **kwargs):
        return super().get_context_data(role_label=Role(self.kwargs["role"]).label, **kwargs)


class OnboardingView(LoginRequiredMixin, FormView):
    """Profile, then subjects (students only), then wait for approval."""

    template_name = "users/onboarding.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            if request.user.is_approved:
                return redirect("dashboard:home")
            self.profile = ensure_profile(request.user)
            if self.profile is None:
                raise Http404
            self.step = self.current_step()
        return super().dispatch(request, *args, **kwargs)

    def current_step(self):
        if not self.profile.profile_completed:
            return "profile"
        if self.request.user.role == Role.STUDENT and not self.profile.subjects.exists():
            if self.profile.class_level is None:
                return "profile"
            if self.profile.class_level.subjects.exists():
                return "subjects"
        return "waiting"

    def get_form(self, form_class=None):
        if self.step == "waiting":
            return None
        kwargs = self.get_form_kwargs()
        if self.step == "subjects":
            return SubjectChoiceForm(student=self.profile, **kwargs)
        return PROFILE_FORMS[self.request.user.role](instance=self.profile, **kwargs)

    def post(self, request, *args, **kwargs):
        if self.step == "waiting":
            return redirect("users:onboarding")
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        if self.step == "subjects":
            self.profile.subjects.set(form.cleaned_data["subjects"])
        else:
            form.instance.profile_completed = True
            form.save()
        return redirect("users:onboarding")

    def get_context_data(self, **kwargs):
        steps = [("profile", "তোমার তথ্য" if self.request.user.role == Role.STUDENT else "আপনার তথ্য")]
        if self.request.user.role == Role.STUDENT:
            steps.append(("subjects", "বিষয়"))
        steps.append(("waiting", "অনুমোদন"))
        return super().get_context_data(step=self.step, steps=steps, profile=self.profile, **kwargs)


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    template_name = "users/profile.html"
    success_url = reverse_lazy("users:profile")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.profile:
            return redirect("users:password")
        if request.user.is_authenticated and not request.user.is_approved:
            return redirect("users:onboarding")
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset=None):
        return self.request.user.profile

    def get_form_class(self):
        return SELF_EDIT_FORMS[self.request.user.role]

    def form_valid(self, form):
        messages.success(self.request, "প্রোফাইল সংরক্ষণ হয়েছে।")
        return super().form_valid(form)


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = "users/password.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("users:password")

    def form_valid(self, form):
        messages.success(self.request, "পাসওয়ার্ড বদলানো হয়েছে।")
        return super().form_valid(form)
