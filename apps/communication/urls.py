from django.urls import path

from . import views

app_name = "communication"

urlpatterns = [
    *views.NoticeCrud.urls(),
    *views.LeaveCrud.urls(),
    path("notices/", views.NoticeListView.as_view(), name="notices"),
    path("messages/", views.InboxView.as_view(), name="inbox"),
    path("messages/new/", views.MessageCreateView.as_view(), name="message_create"),
    path("messages/<int:pk>/", views.MessageDetailView.as_view(), name="message"),
    path("leave/<int:pk>/decide/", views.LeaveDecisionView.as_view(), name="leave_decide"),
    path("files/leave/<int:pk>/", views.LeaveFileView.as_view(), name="leave_file"),
    path("feedback/", views.FeedbackView.as_view(), name="feedback"),
]
