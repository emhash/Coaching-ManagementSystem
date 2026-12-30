from django.urls import path

from . import views

app_name = "academics"

urlpatterns = [
    *views.StudyNoteCrud.urls(),
    *views.HomeworkCrud.urls(),
    path("my-routine/", views.TeacherRoutineView.as_view(), name="teacher_routine"),
    path("my-students/", views.TeacherStudentsView.as_view(), name="teacher_students"),
    path("my-homework/<int:pk>/submissions/", views.HomeworkSubmissionsView.as_view(), name="homework_submissions"),
    path("submissions/<int:pk>/review/", views.SubmissionReviewView.as_view(), name="submission_review"),
    path("student/<int:pk>/routine/", views.StudentRoutineView.as_view(), name="student_routine"),
    path("student/<int:pk>/notes/", views.StudentNotesView.as_view(), name="student_notes"),
    path("student/<int:pk>/homework/", views.StudentHomeworkView.as_view(), name="student_homework"),
    path(
        "student/<int:pk>/homework/<int:homework_pk>/", views.HomeworkDetailView.as_view(), name="homework_detail"
    ),
    path("files/note/<int:pk>/", views.NoteDownloadView.as_view(), name="note_download"),
    path("files/submission/<int:pk>/", views.SubmissionDownloadView.as_view(), name="submission_download"),
]
