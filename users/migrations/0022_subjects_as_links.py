"""your_subjects was the text "math,english". Turn it into real links, so গনিত no longer matches উচ্চতর গনিত."""
import random

from django.db import migrations, models


def forwards(apps, schema_editor):
    Student, Subjects, Marks, Exam = (
        apps.get_model("users", n) for n in ("Student", "Subjects", "MarksOfStudent", "CreateExam")
    )
    by_name = {s.name.strip().lower(): s for s in Subjects.objects.order_by("-pk")}
    seen = set()
    for student in Student.objects.order_by("pk"):
        names = [n.strip().lower() for n in str(student.your_subjects or "").split(",")]
        student.subject_links.set([by_name[n] for n in names if n in by_name])
        # s_id becomes unique
        if student.s_id in seen:
            while student.s_id in seen:
                student.s_id = random.randint(100000, 999999)
            student.save(update_fields=["s_id"])
        if student.s_id is not None:
            seen.add(student.s_id)
    # One mark per student, subject and exam: keep the newest
    if Marks.objects.filter(exam_type=None).exists():
        Marks.objects.filter(exam_type=None).update(exam_type=Exam.objects.create(exam_name="অন্যান্য", out_of=100))
    keys = set()
    for mark in Marks.objects.order_by("-pk"):
        key = (mark.std_id, mark.subject, mark.exam_type_id)
        if key in keys:
            mark.delete()
        keys.add(key)


class Migration(migrations.Migration):
    dependencies = [("users", "0021_quizcategory_start_from")]

    operations = [
        migrations.AddField("student", "subject_links", models.ManyToManyField(blank=True, to="users.subjects")),
        migrations.RunPython(forwards, migrations.RunPython.noop),
        migrations.RemoveField("student", "your_subjects"),
        migrations.RenameField("student", "subject_links", "your_subjects"),
    ]
