from django.urls import path

from . import views

app_name = "exams"

urlpatterns = [
    path("marks/", views.MarkSheetView.as_view(), name="mark_sheet"),
    path("merit-list/", views.MeritListView.as_view(), name="merit_list"),
    path("exams/<int:pk>/publish/", views.ExamPublishView.as_view(), name="publish"),
    path("student/<int:pk>/results/", views.StudentResultsView.as_view(), name="student_results"),
    path("student/<int:pk>/results/<int:exam_pk>/", views.ReportCardView.as_view(), name="report_card"),
    path("files/schedule/<int:pk>/", views.ScheduleDownloadView.as_view(), name="schedule_download"),
]
