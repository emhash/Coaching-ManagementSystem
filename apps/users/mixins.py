from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .models import CustomUser
from .policies import can_see_fees, get_visible_student

Role = CustomUser.Role


class ApprovedUserMixin(AccessMixin):
    """Logged in, profile completed and approved by the office. Limit further with ``roles``."""

    roles = ()

    def dispatch(self, request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return self.handle_no_permission()
        if not user.is_approved:
            return redirect("users:onboarding")
        if self.roles and not self.has_role(user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def has_role(self, user):
        return user.role in self.roles or (Role.MANAGER in self.roles and user.is_manager)


class ManagerRequiredMixin(ApprovedUserMixin):
    roles = (Role.MANAGER,)


class ProfileRoleMixin(ApprovedUserMixin):
    """For pages that belong to one person, so a superuser without that profile stays out."""

    def has_role(self, user):
        return user.role in self.roles and user.profile is not None


class TeacherRequiredMixin(ProfileRoleMixin):
    roles = (Role.TEACHER,)

    @property
    def teacher(self):
        return self.request.user.teacher


class StudentRequiredMixin(ProfileRoleMixin):
    roles = (Role.STUDENT,)

    @property
    def student(self):
        return self.request.user.student


class StudentScopedMixin(ApprovedUserMixin):
    """Pages about one student at ``student/<pk>/...``.

    The student, their guardian, their teachers and the office share the same page.
    """

    active_tab = ""
    fees_page = False

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.is_approved:
            self.student = get_visible_student(request.user, kwargs["pk"])
            if self.fees_page and not can_see_fees(request.user):
                raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        user = self.request.user
        return super().get_context_data(
            student=self.student,
            active_tab=self.active_tab,
            is_self=user.role == Role.STUDENT,
            show_fees=can_see_fees(user),
            **kwargs,
        )
