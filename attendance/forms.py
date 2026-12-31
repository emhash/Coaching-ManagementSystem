from django import forms

from .models import AbsenceNote, Attendance


class RegisterForm(forms.Form):
    """One row of radio buttons per student. Everybody starts as present, except those who asked for leave."""

    def __init__(self, *args, students, day, **kwargs):
        super().__init__(*args, **kwargs)
        self.day = day
        self.students = list(students)
        saved = dict(Attendance.objects.filter(date=day, student__in=self.students).values_list("student", "status"))
        self.is_new = not saved
        # Told beforehand: starts as absent, and the reason is shown beside the name
        self.notes = {n.student_id: n.reason for n in AbsenceNote.objects.on(day).filter(student__in=self.students)}
        for student in self.students:
            self.fields[f"s{student.pk}"] = forms.ChoiceField(
                choices=Attendance.STATUS_CHOICES, widget=forms.RadioSelect,
                initial=saved.get(student.pk, "absent" if student.pk in self.notes else "present"),
            )

    def rows(self):
        return [(student, self[f"s{student.pk}"], self.notes.get(student.pk)) for student in self.students]

    def save(self, user):
        for student in self.students:
            Attendance.objects.update_or_create(
                student=student, date=self.day,
                defaults={"status": self.cleaned_data[f"s{student.pk}"], "marked_by": user},
            )
