from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView, UpdateView, View

from apps.core.crud import Column, Crud
from apps.core.views import private_file
from apps.users.mixins import ApprovedUserMixin, ManagerRequiredMixin, Role, StudentRequiredMixin, TeacherRequiredMixin
from apps.users.policies import require

from .forms import FeedbackForm, LeaveForm, MessageForm, NoticeForm
from .models import Feedback, LeaveApplication, Message, Notice


class StaffAccessMixin(ApprovedUserMixin):
    roles = (Role.TEACHER, Role.MANAGER)


class NoticeCrud(Crud):
    """Managers handle every notice, teachers only their own."""

    model = Notice
    form_class = NoticeForm
    access_mixin = StaffAccessMixin
    namespace = "communication"
    route = "notices/manage"
    search_fields = ["title", "body"]
    columns = [
        Column("শিরোনাম", "title"),
        Column("কার জন্য", "audience_label"),
        Column("তৈরি", "created_at", "date"),
        Column("শেষ দিন", "expires_on", "date"),
    ]

    @classmethod
    def get_queryset(cls, request):
        notices = Notice.objects.select_related("batch__shift", "student")
        return notices if request.user.is_manager else notices.filter(created_by=request.user)

    @classmethod
    def get_form_kwargs(cls, request):
        return {"user": request.user}

    @classmethod
    def before_save(cls, request, instance):
        instance.created_by = instance.created_by or request.user


class LeaveCrud(Crud):
    """A teacher's own applications; decided ones can no longer be changed."""

    model = LeaveApplication
    form_class = LeaveForm
    access_mixin = TeacherRequiredMixin
    namespace = "communication"
    name = "leave"
    route = "my-leave"
    can_update = can_delete = False
    columns = [
        Column("কারণ", "reason"),
        Column("শুরু", "start_date", "date"),
        Column("শেষ", "end_date", "date"),
        Column("অবস্থা", "badge", "badge"),
    ]
    empty_text = "এখনো কোনো ছুটির আবেদন করেননি।"

    @classmethod
    def get_queryset(cls, request):
        return request.user.teacher.leaves.all()

    @classmethod
    def before_save(cls, request, instance):
        instance.teacher = request.user.teacher


class LeaveDecisionView(ManagerRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        decision = request.POST.get("decision")
        leave = get_object_or_404(LeaveApplication, pk=pk)
        require(decision in (LeaveApplication.Status.APPROVED, LeaveApplication.Status.REJECTED))
        leave.status = decision
        leave.save(update_fields=["status", "updated_at"])
        Message.objects.create(
            sender=request.user, recipient=leave.teacher.user, subject=f"ছুটির আবেদন {leave.get_status_display()}",
            body=leave.reason,
        )
        messages.success(request, f"আবেদন {leave.get_status_display()} করা হয়েছে।")
        return redirect("dashboard:leaves")


class LeaveFileView(ApprovedUserMixin, View):
    def get(self, request, pk):
        leave = get_object_or_404(LeaveApplication, pk=pk)
        require(request.user.is_manager or leave.teacher.user_id == request.user.pk)
        return private_file(leave.attachment)


class NoticeListView(ApprovedUserMixin, ListView):
    template_name = "communication/notices.html"
    context_object_name = "notices"
    paginate_by = 20

    def get_queryset(self):
        return Notice.objects.visible_to(self.request.user)


class InboxView(ApprovedUserMixin, ListView):
    template_name = "communication/inbox.html"
    context_object_name = "inbox"
    paginate_by = 20

    def get_queryset(self):
        return self.request.user.received_messages.select_related("sender")


class MessageDetailView(ApprovedUserMixin, DetailView):
    template_name = "communication/message.html"
    context_object_name = "item"

    def get_queryset(self):
        return self.request.user.received_messages.all()

    def get_object(self, queryset=None):
        item = super().get_object(queryset)
        if item.read_at is None:
            item.read_at = timezone.now()
            item.save(update_fields=["read_at", "updated_at"])
        return item


class MessageCreateView(StaffAccessMixin, CreateView):
    template_name = "crud/form.html"
    form_class = MessageForm
    success_url = reverse_lazy("communication:inbox")
    extra_context = {"title": "নতুন বার্তা", "list_url": success_url, "submit_label": "পাঠান"}

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "user": self.request.user}

    def form_valid(self, form):
        form.instance.sender = self.request.user
        messages.success(self.request, "বার্তা পাঠানো হয়েছে।")
        return super().form_valid(form)


class FeedbackView(StudentRequiredMixin, UpdateView):
    template_name = "crud/form.html"
    form_class = FeedbackForm
    success_url = reverse_lazy("communication:feedback")
    extra_context = {"title": "তোমার মতামত"}

    def get_object(self, queryset=None):
        return Feedback.objects.filter(student=self.student).first() or Feedback(student=self.student)

    def form_valid(self, form):
        form.instance.is_published = False  # edited text needs a fresh look before it goes public
        messages.success(self.request, "ধন্যবাদ! তোমার মতামত সংরক্ষণ হয়েছে।")
        return super().form_valid(form)
