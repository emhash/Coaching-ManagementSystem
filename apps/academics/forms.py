from django import forms

from apps.core.forms import StyledFormMixin

from .models import Batch, ClassLevel, Homework, HomeworkSubmission, RoutineSlot, Shift, StudyNote, Subject
from .schedule import WEEKDAYS
from .selectors import slots_for_teacher


class SubjectForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Subject
        fields = ["name"]


class ShiftForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Shift
        fields = ["name"]


class ClassLevelForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ClassLevel
        fields = ["name", "group", "order", "monthly_fee", "admission_fee", "subjects", "is_active"]
        widgets = {"subjects": forms.CheckboxSelectMultiple}


class BatchForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Batch
        fields = ["name", "shift", "capacity", "start_time", "end_time", "is_extra_care", "is_active"]


class RoutineSlotForm(StyledFormMixin, forms.ModelForm):
    days = forms.TypedMultipleChoiceField(
        label="বার", choices=WEEKDAYS, coerce=int, required=False, widget=forms.CheckboxSelectMultiple,
        help_text="কোনো বার না দিলে প্রতিদিন ধরা হবে",
    )

    class Meta:
        model = RoutineSlot
        fields = ["class_level", "batch", "subject", "teacher", "days", "start_time", "end_time", "room"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("start_time", "end_time", "teacher"):
            self.fields[name].required = True

    def clean(self):
        data = super().clean()
        class_level, subject = data.get("class_level"), data.get("subject")
        if class_level and subject and not class_level.subjects.filter(pk=subject.pk).exists():
            self.add_error("subject", "এই শ্রেণির বিষয়ের তালিকায় এটি নেই।")
        return data


class TeachingScopeForm(StyledFormMixin, forms.ModelForm):
    """Teachers can only choose a class, batch and subject they actually teach together."""

    def __init__(self, *args, teacher, **kwargs):
        super().__init__(*args, **kwargs)
        self.slots = slots_for_teacher(teacher)
        self.fields["class_level"].queryset = ClassLevel.objects.filter(slots__in=self.slots).distinct()
        self.fields["batch"].queryset = Batch.objects.filter(slots__in=self.slots).distinct()
        self.fields["subject"].queryset = Subject.objects.filter(slots__in=self.slots).distinct()

    def clean(self):
        data = super().clean()
        if data.get("class_level") and data.get("subject"):
            slots = self.slots.filter(class_level=data["class_level"], subject=data["subject"])
            if data.get("batch"):
                slots = slots.filter(batch=data["batch"])
            if not slots.exists():
                raise forms.ValidationError("রুটিন অনুযায়ী আপনি এই শ্রেণি, ব্যাচ ও বিষয় একসাথে পড়ান না।")
        return data


class StudyNoteForm(TeachingScopeForm):
    class Meta:
        model = StudyNote
        fields = ["title", "class_level", "batch", "subject", "file"]


class HomeworkForm(TeachingScopeForm):
    class Meta:
        model = Homework
        fields = ["title", "details", "class_level", "batch", "subject", "due_date"]


class HomeworkSubmissionForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = HomeworkSubmission
        fields = ["text", "file"]

    def clean(self):
        data = super().clean()
        if not data.get("text") and not data.get("file"):
            raise forms.ValidationError("উত্তর লিখো অথবা খাতার ছবি/ফাইল দাও।")
        return data


class SubmissionReviewForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = HomeworkSubmission
        fields = ["feedback"]


class TeachingGroupForm(StyledFormMixin, forms.Form):
    """Pick one class + batch + subject from the routine. Used for marks and attendance."""

    group = forms.ChoiceField(label="শ্রেণি, ব্যাচ ও বিষয়")

    def __init__(self, *args, slots, **kwargs):
        super().__init__(*args, **kwargs)
        self.slots = {}
        for slot in slots:  # the same group may have several weekly slots
            self.slots.setdefault(f"{slot.class_level_id}-{slot.batch_id}-{slot.subject_id}", slot)
        self.fields["group"].choices = [("", "বেছে নিন")] + [(k, str(s)) for k, s in self.slots.items()]

    @property
    def slot(self):
        return self.slots[self.cleaned_data["group"]]
