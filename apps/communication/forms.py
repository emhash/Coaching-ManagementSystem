from django import forms

from apps.academics.models import Batch
from apps.core.forms import StyledFormMixin
from apps.users.models import CustomUser, Student

from .models import Feedback, LeaveApplication, Message, Notice

Audience = Notice.Audience


class NoticeForm(StyledFormMixin, forms.ModelForm):
    """Teachers may only address their own batches and students."""

    class Meta:
        model = Notice
        fields = ["title", "body", "audience", "batch", "student", "expires_on", "show_on_website"]

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.active()
        if not user.is_manager:
            self.fields["audience"].choices = [c for c in Audience.choices if c[0] in (Audience.BATCH, Audience.STUDENT)]
            self.fields["batch"].queryset = Batch.objects.filter(slots__teacher=user.teacher).distinct()
            self.fields["student"].queryset = Student.objects.taught_by(user.teacher)
            del self.fields["show_on_website"]

    def clean(self):
        data = super().clean()
        for name in (Audience.BATCH, Audience.STUDENT):
            if data.get("audience") != name:
                data[name] = None
            elif not data.get(name):
                self.add_error(name, "কাকে পাঠাবেন তা বেছে দিন।")
        if data.get("show_on_website") and data.get("audience") != Audience.ALL:
            self.add_error("show_on_website", "শুধু “সবাই” এর নোটিশ ওয়েবসাইটে দেখানো যাবে।")
        return data


class MessageForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Message
        fields = ["recipient", "subject", "body"]

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        people = CustomUser.objects.filter(is_active=True).exclude(pk=user.pk)
        if not user.is_manager:
            people = people.filter(student__in=Student.objects.taught_by(user.teacher))
        self.fields["recipient"].queryset = people.select_related("student", "teacher", "guardian")


class LeaveForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = LeaveApplication
        fields = ["reason", "start_date", "end_date", "details", "attachment"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["start_date"].required = self.fields["end_date"].required = True

    def clean(self):
        data = super().clean()
        if data.get("start_date") and data.get("end_date") and data["end_date"] < data["start_date"]:
            self.add_error("end_date", "শেষ তারিখ শুরুর আগে হতে পারে না।")
        return data


class FeedbackForm(StyledFormMixin, forms.ModelForm):
    rating = forms.TypedChoiceField(
        label="রেটিং", coerce=int, widget=forms.RadioSelect,
        choices=[(5, "খুব ভালো"), (4, "ভালো"), (3, "মোটামুটি"), (2, "ভালো না"), (1, "একদমই ভালো না")],
    )

    class Meta:
        model = Feedback
        fields = ["rating", "comment", "may_publish"]
