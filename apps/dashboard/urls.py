from django.urls import path, re_path

from apps.users.models import Guardian, Student, Teacher

from . import cruds, views

app_name = "dashboard"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("student/<int:pk>/", views.StudentOverviewView.as_view(), name="student_overview"),
    path("student/<int:pk>/card/", views.IdCardView.as_view(), name="id_card"),
    path("approvals/", views.ApprovalsView.as_view(), name="approvals"),
    re_path(
        r"^approvals/(?P<kind>student|teacher|guardian)/(?P<pk>\d+)/$", views.ApproveView.as_view(), name="approve"
    ),
    path("admit/", views.AdmitView.as_view(), name="admit"),
    path("admit/<int:pk>/", views.AdmitView.as_view(), name="admit_enquiry"),
    path("students/<int:pk>/password/", views.ResetPasswordView.as_view(model=Student), name="student_password"),
    path("teachers/<int:pk>/password/", views.ResetPasswordView.as_view(model=Teacher), name="teacher_password"),
    path("guardians/<int:pk>/password/", views.ResetPasswordView.as_view(model=Guardian), name="guardian_password"),
    path("leaves/", views.LeavesView.as_view(), name="leaves"),
    path("feedback/moderate/", views.FeedbackModerationView.as_view(), name="feedback"),
    path("site/", views.SiteSettingsView.as_view(), name="site_settings"),
    *[pattern for crud in cruds.ALL for pattern in crud.urls()],
]
