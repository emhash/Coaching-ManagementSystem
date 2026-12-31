from django import forms

from .models import Attendance


class RegisterForm(forms.Form):
    """One row of radio buttons per student. Everybody starts as present."""

    def __init__(self, *args, students, day, **kwargs):
        super().__init__(*args, **kwargs)
        self.day = day
        self.students = list(students)
        saved = dict(Attendance.objects.filter(date=day, student__in=self.students).values_list("student", "status"))
        self.is_new = not saved
        for student in self.students:
            self.fields[f"s{student.pk}"] = forms.ChoiceField(
                choices=Attendance.STATUS_CHOICES, widget=forms.RadioSelect,
                initial=saved.get(student.pk, "present"),
            )

    def rows(self):
        return [(student, self[f"s{student.pk}"]) for student in self.students]

    def save(self, user):
        for student in self.students:
            Attendance.objects.update_or_create(
                student=student, date=self.day,
                defaults={"status": self.cleaned_data[f"s{student.pk}"], "marked_by": user},
            )
