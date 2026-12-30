"""Clear field names and shared profile fields. Renames keep all existing data."""
import secrets

from django.db import migrations

RENAMES = {
    "teacher": {
        "t_name": "name", "profile_pic": "photo", "teacher_background": "background",
        "t_present_adress": "present_address", "t_permnt_adress": "permanent_address",
        "t_extra_phone": "extra_phone", "t_approval": "is_approved", "basic_step_of_reg": "profile_completed",
    },
    "student": {
        "s_name": "name", "profile_pic": "photo", "s_id": "student_id", "s_phone": "phone",
        "s_approval": "is_approved", "basic_step_of_reg": "profile_completed",
        "guardian_phone_is_verified": "guardian_phone_verified", "class_subjects": "class_level",
    },
    "guardian": {
        "g_name": "name", "present_adress": "present_address", "extra_phone_no": "extra_phone",
        "g_approval": "is_approved", "basic_step_of_reg": "profile_completed",
    },
}


def tidy(apps, schema_editor):
    """Nulls to '', default avatars to no photo, duplicate student IDs to new ones."""
    Student, Teacher, Guardian, User = (
        apps.get_model("users", n) for n in ("Student", "Teacher", "Guardian", "CustomUser")
    )
    for model, fields in (
        (Student, ["name", "phone", "guardian_email"]),
        (Teacher, ["present_address", "permanent_address", "extra_phone"]),
        (Guardian, ["present_address", "extra_phone"]),
    ):
        for field in fields:
            model.objects.filter(**{f"{field}__isnull": True}).update(**{field: ""})
    Student.objects.filter(photo="avatar.png").update(photo="")
    Teacher.objects.filter(photo="teacher.png").update(photo="")
    seen = set()
    for student in Student.objects.exclude(student_id=None).order_by("pk"):
        if student.student_id in seen or student.student_id < 0:
            while student.student_id in seen or student.student_id < 0:
                student.student_id = secrets.randbelow(900_000) + 100_000
            student.save(update_fields=["student_id"])
        seen.add(student.student_id)
    User.objects.filter(is_superuser=True, role="").update(role="manager")


class Migration(migrations.Migration):
    dependencies = [("users", "0021_quizcategory_start_from")]

    operations = [
        *[
            migrations.RenameField(model, old, new)
            for model, fields in RENAMES.items() for old, new in fields.items()
        ],
        migrations.RunPython(tidy, migrations.RunPython.noop),
    ]
