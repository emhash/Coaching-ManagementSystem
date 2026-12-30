from django import forms
from django.utils import timezone

from apps.academics.models import Batch, ClassLevel
from apps.core.forms import StyledFormMixin
from apps.core.sms import sms_enabled

from .models import Attendance


class RegisterSelectForm(StyledFormMixin, forms.Form):
    """Which register to open. Teachers only see the batches they teach."""

    date = forms.DateField(label="তারিখ")
    batch = forms.ModelChoiceField(label="ব্যাচ", queryset=Batch.objects.none())
    class_level = forms.ModelChoiceField(
        label="শ্রেণি", queryset=ClassLevel.objects.none(), required=False, empty_label="সব শ্রেণি"
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        batches, levels = Batch.objects.filter(is_active=True), ClassLevel.objects.all()
        if not user.is_manager:
            batches = batches.filter(slots__teacher=user.teacher).distinct()
            levels = levels.filter(slots__teacher=user.teacher).distinct()
        self.fields["batch"].queryset = batches
        self.fields["class_level"].queryset = levels
        self.fields["date"].widget.attrs["max"] = timezone.localdate().isoformat()

    def clean_date(self):
        day = self.cleaned_data["date"]
        if day > timezone.localdate():
            raise forms.ValidationError("ভবিষ্যতের তারিখে হাজিরা দেওয়া যাবে না।")
        return day


class RegisterForm(forms.Form):
    """One row of radio buttons per student."""

    def __init__(self, *args, students, day, **kwargs):
        super().__init__(*args, **kwargs)
        self.students = list(students)
        saved = dict(Attendance.objects.filter(date=day, student__in=self.students).values_list("student", "status"))
        for student in self.students:
            self.fields[f"s{student.pk}"] = forms.ChoiceField(
                choices=Attendance.Status.choices, widget=forms.RadioSelect,
                initial=saved.get(student.pk, Attendance.Status.PRESENT),
            )
        self.already_saved = bool(saved)
        if sms_enabled():
            self.fields["notify"] = forms.BooleanField(
                label="নতুন অনুপস্থিতদের অভিভাবককে SMS পাঠান", required=False
            )

    def rows(self):
        return [(student, self[f"s{student.pk}"]) for student in self.students]

    def statuses(self):
        return {student: self.cleaned_data[f"s{student.pk}"] for student in self.students}
