"""Copy notes, homework, marks, quizzes, messages, notices, leave and feedback to their new apps."""
from datetime import timedelta
from html import unescape

from django.db import migrations
from django.utils.html import strip_tags


def plain(html):
    """The rich text editor is gone; keep the words and the line breaks."""
    text = (html or "").replace("</p>", "\n").replace("<br>", "\n").replace("<br />", "\n")
    return unescape(strip_tags(text)).strip()


def forwards(apps, schema_editor):
    old = lambda name: apps.get_model("users", name).objects.all()  # noqa: E731
    Subject = apps.get_model("academics", "Subject")
    # Look names up in the old table (spelling was corrected on the way); ids are the same in both
    new_subjects = Subject.objects.in_bulk()
    subject_by_name = {s.name.strip().lower(): new_subjects[s.pk] for s in old("Subjects").order_by("-pk")}

    def keep_dates(row, created, updated=None):
        type(row).objects.filter(pk=row.pk).update(created_at=created, updated_at=updated or created)

    # Chosen subjects were stored as "math,english"
    for student in old("Student"):
        names = [n.strip().lower() for n in str(student.your_subjects or "").split(",") if n.strip()]
        student.subjects.set([subject_by_name[n] for n in names if n in subject_by_name])
        student.joined_on = student.created_at.date()
        student.save(update_fields=["joined_on"])

    # Teaching material
    StudyNote, Homework = apps.get_model("academics", "StudyNote"), apps.get_model("academics", "Homework")
    for row in old("NoteAndSheet"):
        StudyNote.objects.create(
            title=row.title, teacher_id=row.teacher_id, class_level_id=row.for_class_id, batch_id=row.batch_id,
            subject_id=row.subject_id, file=row.upload_note.name if row.upload_note else "",
        )
    for row in old("HomeWork"):
        Homework.objects.create(
            title=row.title, teacher_id=row.teacher_id, class_level_id=row.for_class_id, batch_id=row.batch_id,
            subject_id=row.subject_id, details=plain(row.hw_detail), due_date=row.last_day_of_submit,
        )

    # Exams were visible to students at once, so they arrive as published
    Exam, Mark = apps.get_model("exams", "Exam"), apps.get_model("exams", "Mark")
    exams = {
        row.pk: Exam.objects.create(name=row.exam_name, out_of=max(row.out_of, 1), is_published=True)
        for row in old("CreateExam").order_by("pk")
    }
    for row in old("MarksOfStudent").exclude(exam_type=None).order_by("pk"):
        key = row.subject.strip().lower()
        if key not in subject_by_name:
            subject_by_name[key] = Subject.objects.create(name=row.subject.strip()[:100])
        Mark.objects.update_or_create(
            exam=exams[row.exam_type_id], student_id=row.std_id, subject=subject_by_name[key],
            defaults={"score": max(row.mark, 0)},
        )
    ExamSchedule = apps.get_model("exams", "ExamSchedule")
    for row in old("ExamSchedule"):
        ExamSchedule.objects.create(title=row.name, file=row.file.name, batch_id=row.batch_id)

    # Quizzes could never be taken before; they arrive as drafts for the teacher to check
    Quiz, Question, Choice = (apps.get_model("quizzes", n) for n in ("Quiz", "Question", "Choice"))
    for row in old("QuizCategory").exclude(class_name=None).exclude(subject=None):
        start = row.start_from or row.created_at
        quiz = Quiz.objects.create(
            title=row.name, teacher_id=row.teacher_id, class_level_id=row.class_name_id, subject_id=row.subject_id,
            duration_minutes=max(row.duration, 1), starts_at=start,
            ends_at=start + timedelta(minutes=max(row.duration, 1)),
        )
        keep_dates(quiz, row.created_at, row.updated_at)
        for q in old("Question").filter(category=row.pk).order_by("created_at"):
            question = Question.objects.create(quiz=quiz, text=q.ques_name, marks=max(q.mark, 1))
            for a in old("Answer").filter(qustion=q.pk).order_by("created_at"):
                Choice.objects.create(question=question, text=a.answer, is_correct=a.is_correct)

    # Messages and notices
    Message, Notice, LeaveApplication, Feedback = (
        apps.get_model("communication", n) for n in ("Message", "Notice", "LeaveApplication", "Feedback")
    )
    for name in ("MessageForTeacher", "MessageForStudent"):
        for row in old(name).select_related("message_for"):
            message = Message.objects.create(
                recipient_id=row.message_for.user_id, subject=row.headline, body=plain(row.description),
                read_at=row.upload_at if row.visited else None,
            )
            keep_dates(message, row.upload_at)
    for row in old("NoticeForStudent").select_related("teacher"):
        notice = Notice.objects.create(
            title=row.notice, audience="student", student_id=row.student_id, expires_on=row.notice_last_for,
            created_by_id=row.teacher.user_id,
        )
        keep_dates(notice, row.created_at, row.updated_at)
    for row in old("ApplyForLeave"):
        leave = LeaveApplication.objects.create(
            teacher_id=row.teacher_id, reason=row.reason_for_apply, details=row.description,
            attachment=row.attachment.name,
        )
        keep_dates(leave, row.created_at, row.updated_at)
    for row in old("StudetFeedback").filter(already_rated=True):
        Feedback.objects.update_or_create(
            student_id=row.student_id,
            defaults={"rating": min(max(row.rate_us or 5, 1), 5), "comment": row.report or ""},
        )


class Migration(migrations.Migration):
    dependencies = [
        ("users", "0024_profile_fields"),
        ("exams", "0001_initial"),
        ("quizzes", "0001_initial"),
        ("communication", "0001_initial"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
