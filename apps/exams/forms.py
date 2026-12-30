from django import forms

from apps.academics.forms import TeachingGroupForm
from apps.academics.models import ClassLevel
from apps.core.forms import BnDecimalField, StyledFormMixin

from .models import Exam, ExamSchedule, Mark


class ExamForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Exam
        fields = ["name", "kind", "class_level", "date", "out_of", "is_published"]

    def clean_out_of(self):
        out_of = self.cleaned_data["out_of"]
        if self.instance.pk and self.instance.marks.filter(score__gt=out_of).exists():
            raise forms.ValidationError("এর চেয়ে বেশি নম্বর আগেই দেওয়া আছে।")
        return out_of


class ExamScheduleForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ExamSchedule
        fields = ["title", "batch", "file"]


class MarkSheetSelectForm(TeachingGroupForm):
    exam = forms.ModelChoiceField(label="পরীক্ষা", queryset=Exam.objects.filter(is_published=False))
    field_order = ["exam", "group"]

    def clean(self):
        data = super().clean()
        exam = data.get("exam")
        if exam and data.get("group") and exam.class_level_id not in (None, self.slot.class_level_id):
            raise forms.ValidationError(f"এই পরীক্ষা শুধু {exam.class_level} শ্রেণির জন্য।")
        return data


class MarkSheetForm(forms.Form):
    """One number box per student. An empty box means no mark."""

    def __init__(self, *args, exam, subject, students, **kwargs):
        super().__init__(*args, **kwargs)
        self.students = list(students)
        saved = dict(
            Mark.objects.filter(exam=exam, subject=subject, student__in=self.students).values_list("student", "score")
        )
        for student in self.students:
            self.fields[f"m{student.pk}"] = BnDecimalField(
                min_value=0, max_value=exam.out_of, max_digits=6, decimal_places=2, required=False,
                initial=saved.get(student.pk),
                widget=forms.TextInput(
                    attrs={"class": "input input-mark", "inputmode": "decimal", "aria-label": f"{student} এর নম্বর"}
                ),
            )

    def rows(self):
        return [(student, self[f"m{student.pk}"]) for student in self.students]

    def scores(self):
        return {student: self.cleaned_data[f"m{student.pk}"] for student in self.students}


class MeritListForm(StyledFormMixin, forms.Form):
    exam = forms.ModelChoiceField(label="পরীক্ষা", queryset=Exam.objects.all())
    class_level = forms.ModelChoiceField(label="শ্রেণি", queryset=ClassLevel.objects.all())

