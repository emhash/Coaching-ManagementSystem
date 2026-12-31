from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from users.models import CustomUser, MessageForStudent, MessageForTeacher
from website.models import SiteInfo

from ..forms import PROFILE_FORMS, CommonRegistrationForm, GuardianForm, PassChangeForm, StudentForm, TeacherForm
from ..services import make_profile

ROLES = dict(CustomUser.ROLE_CHOICES)
DASHBOARDS = {'student': 'student_dashb', 'teacher': 'teacher_dashb', 'guardian': 'guardian_dashb'}


def page_403(request, exception=None):
    return render(request, 'main/404.html', {'forbidden': True}, status=403)


def page_404(request, exception=None):
    return render(request, 'main/404.html', status=404)


class Login(LoginView):
    template_name = 'main/login.html'
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        # LoginView puts Django's own "site" in the page, which hides ours
        return {**super().get_context_data(**kwargs), 'site': SiteInfo.load(), 'can_reset': bool(settings.EMAIL_HOST)}

    def form_valid(self, form):
        if not self.request.POST.get('remember'):
            self.request.session.set_expiry(0)  # ends when the browser is closed
        return super().form_valid(form)


userlogin = Login.as_view()


@require_POST
def logout_view(request):
    logout(request)
    return redirect('home')


# ------------------------------- Registration -------------------------------
def register_role(request):
    if request.method == 'POST' and request.POST.get('role') in ROLES:
        request.session['selected_role'] = request.POST['role']
        return redirect('registration')
    return render(request, 'registration/choose_role.html', {'step': 1})


def registration(request):
    if request.user.is_authenticated:
        return redirect('authentication')
    role = request.session.get('selected_role')
    if role not in ROLES:
        return redirect('register_role')

    form = CommonRegistrationForm(request.POST or None)
    if form.is_valid():
        user = form.save(commit=False)
        user.role = role
        user.save()
        make_profile(user)
        login(request, user)
        return redirect('authentication')
    return render(request, 'main/registration.html', {'form': form, 'role': role, 'step': 2})


@login_required
def authentication(request):
    """Decides what a logged in person sees: the next registration step, the waiting page or the dashboard link."""
    user = request.user
    if user.role not in ROLES:
        if user.is_staff:
            return redirect('office', 'home')
        raise PermissionDenied
    profile = user.profile or make_profile(user)
    if not profile.basic_step_of_reg:
        return basic_step(request, profile)
    if user.role == 'student' and not profile.choose_subjects:
        return subject_step(request, profile)
    if user.is_approved:
        return redirect(DASHBOARDS[user.role], 'home')
    return render(request, 'registration/waiting.html', {'student_profile': profile, 'step': 4})


def basic_step(request, profile):
    form_class = {'student': StudentForm, 'teacher': TeacherForm, 'guardian': GuardianForm}[request.user.role]
    form = form_class(request.POST or None, instance=profile)
    if form.is_valid():
        form.instance.basic_step_of_reg = True
        form.save()
        return redirect('authentication')
    return render(request, 'registration/details.html', {'form': form, 'step': 3})


def subject_step(request, student):
    subjects = student.class_subjects.subjects.all() if student.class_subjects else []
    if request.method == 'POST':
        chosen = [s for s in subjects if str(s.pk) in request.POST.getlist('selected_subjects')]
        if chosen:
            student.your_subjects.set(chosen)
            student.choose_subjects = True
            student.save()
            return redirect('authentication')
        messages.error(request, "অন্তত একটি বিষয় বেছে নিন।")
    return render(request, 'home/choose_subjects.html', {'student_profile': student, 'subjects': subjects, 'step': 3})


# ------------------------------- Settings, for every role -------------------------------
def needs_panel(request):
    """Redirect for people without a panel, otherwise None."""
    if request.user.role not in ROLES:
        return redirect('admin:password_change' if request.user.is_staff else 'home')
    return None if request.user.is_approved else redirect('authentication')


@login_required
def change_password(request):
    blocked = needs_panel(request)
    if blocked:
        return blocked
    form = PassChangeForm(request.user, request.POST or None)
    if form.is_valid():
        update_session_auth_hash(request, form.save())
        messages.success(request, "আপনার পাসওয়ার্ড সফল ভাবে পরিবর্তন হয়েছে")
        return redirect('change_password')
    return render(request, 'main/change_password.html', {'form': form})


@login_required
def edit_profile(request):
    blocked = needs_panel(request)
    if blocked:
        return blocked
    form = PROFILE_FORMS[request.user.role](request.POST or None, request.FILES or None, instance=request.user.profile)
    if form.is_valid():
        form.save()
        messages.success(request, "আপনার প্রোফাইল সফলভাবে আপডেট হয়েছে")
        return redirect('edit_profile')
    return render(request, 'main/edit_profile.html', {'form': form, 'student': getattr(request.user, 'student', None)})


@login_required
def seen_message(request, msg_id):
    """Only the receiver can open a message."""
    model = {'student': MessageForStudent, 'teacher': MessageForTeacher}.get(request.user.role)
    if model is None or not request.user.is_approved:
        raise PermissionDenied
    sms = get_object_or_404(model, id=msg_id, message_for=request.user.profile)
    if not sms.visited:
        sms.visited = True
        sms.save(update_fields=['visited'])
    return render(request, 'main/read_msg.html', {'sms': sms})
