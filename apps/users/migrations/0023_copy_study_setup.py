"""Copy subjects, classes, shifts, batches and routine to the academics app, keeping every id."""
import unicodedata

from django.core.management.color import no_style
from django.db import migrations


def nfc(text):
    """Bangla য় can be stored as one or two code points; compare them as one spelling."""
    return unicodedata.normalize("NFC", text)


SPELLING = {"অস্টম": "অষ্টম", "দাদশ": "দ্বাদশ"}
SUBJECT_SPELLING = {
    "গনিত": "গণিত", "উচ্চতর গনিত": "উচ্চতর গণিত", "সাধারন বিজ্ঞান": "সাধারণ বিজ্ঞান",
    "পদার্থ বিজ্ঞান": "পদার্থবিজ্ঞান", "হিসাব বিজ্ঞান": "হিসাববিজ্ঞান",
}
ORDER = [
    "প্রথম", "দ্বিতীয়", "তৃতীয়", "চতুর্থ", "পঞ্চম", "ষষ্ঠ", "সপ্তম", "অষ্টম", "নবম", "দশম", "একাদশ", "দ্বাদশ",
]
ORDER = [nfc(name) for name in ORDER]
SPELLING = {nfc(k): nfc(v) for k, v in SPELLING.items()}
SUBJECT_SPELLING = {nfc(k): nfc(v) for k, v in SUBJECT_SPELLING.items()}


def unique(name, taken, pk):
    """New tables have unique names; the old ones did not."""
    if name in taken:
        name = f"{name} #{pk}"
    taken.add(name)
    return name


def split_class(text):
    """'নবম(বিজ্ঞান)' -> ('নবম', 'science')"""
    name, _, group = (text or "অজানা").partition("(")
    name = nfc(name.strip())
    name = SPELLING.get(name, name)
    for word, code in (("বিজ্ঞান", "science"), ("ব্যাবসা", "commerce"), ("ব্যবসা", "commerce"), ("মানবিক", "arts")):
        if word in group:
            return name, code
    return name, "general"


def reset_sequences(schema_editor, *models):
    """PostgreSQL does not notice explicit ids; SQLite and MySQL need nothing."""
    connection = schema_editor.connection
    with connection.cursor() as cursor:
        for sql in connection.ops.sequence_reset_sql(no_style(), models):
            cursor.execute(sql)


def forwards(apps, schema_editor):
    old = lambda name: apps.get_model("users", name)  # noqa: E731
    new = lambda name: apps.get_model("academics", name)  # noqa: E731

    for old_name, new_name, field in (("Subjects", "Subject", "name"), ("Shift", "Shift", "shift_name")):
        taken = set()
        for row in old(old_name).objects.order_by("pk"):
            name = nfc(getattr(row, field).strip())
            name = SUBJECT_SPELLING.get(name, name)
            new(new_name).objects.create(pk=row.pk, name=unique(name, taken, row.pk))

    taken = set()
    for row in old("ClassWithSubject").objects.order_by("pk"):
        name, group = split_class(row.s_class)
        if (name, group) in taken:
            name = f"{name} #{row.pk}"
        taken.add((name, group))
        level = new("ClassLevel").objects.create(
            pk=row.pk, name=name, group=group, order=ORDER.index(name) + 1 if name in ORDER else 99
        )
        level.subjects.set(row.subjects.values_list("pk", flat=True))

    for row in old("Batch").objects.order_by("pk"):
        new("Batch").objects.create(
            pk=row.pk, name=row.batch_name, shift_id=row.shift_id, capacity=max(row.max_seat, 0),
            start_time=row.class_start, end_time=row.class_end,
        )
    for row in old("MakeBatch").objects.exclude(subject=None).order_by("pk"):
        new("RoutineSlot").objects.create(
            pk=row.pk, batch_id=row.batch_id, class_level_id=row.class_name_id, subject_id=row.subject_id,
            teacher_id=row.teacher_id, start_time=row.start_class, end_time=row.end_class, days=[],
        )
    reset_sequences(schema_editor, *(new(n) for n in ("Subject", "Shift", "ClassLevel", "Batch", "RoutineSlot")))


class Migration(migrations.Migration):
    dependencies = [("users", "0022_clean_profiles"), ("academics", "0001_initial")]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
