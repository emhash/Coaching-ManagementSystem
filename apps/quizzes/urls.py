from django.urls import path

from . import views

app_name = "quizzes"

urlpatterns = [
    *views.QuizCrud.urls(),
    path("my-quizzes/<int:pk>/questions/", views.QuestionsView.as_view(), name="questions"),
    path("my-quizzes/<int:pk>/publish/", views.QuizPublishView.as_view(), name="publish"),
    path("my-quizzes/<int:pk>/results/", views.QuizAttemptsView.as_view(), name="attempts"),
    path("questions/<int:pk>/delete/", views.QuestionDeleteView.as_view(), name="question_delete"),
    path("student/<int:pk>/quizzes/", views.StudentQuizListView.as_view(), name="student_list"),
    path("quiz/<int:pk>/", views.TakeQuizView.as_view(), name="take"),
    path("quiz/<int:pk>/result/", views.QuizResultView.as_view(), name="result"),
]
