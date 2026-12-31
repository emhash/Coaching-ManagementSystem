from django.urls import path, re_path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    path('', views.home, name="home"),
    path('blog/<int:pk>/', views.blog_detail, name="blog_detail"),
    path('registration/', views.registration, name="registration"),
    path('register/', views.register_role, name='register_role'),
    path('authentication/', views.authentication, name='authentication'),
    path('logout/', views.logout_view, name="logout"),
    path('userlogin/', views.userlogin, name="userlogin"),
    path('profile/change_password/', views.change_password, name='change_password'),
    path('profile/settings/', views.edit_profile, name='edit_profile'),
    path('message/<int:msg_id>/', views.seen_message, name='seen_message'),
    path('downloadfile/<str:the_model>/<int:id>', views.downloadfile, name='downloadfile'),
    path('receipt/<int:pk>/', views.receipt, name='receipt'),

    # Student
    path('student_dashboard/', RedirectView.as_view(url='/student_dashboard/home')),
    path('student_dashboard/<str:page>', views.student_dashb, name="student_dashb"),
    path('view_hw/<int:hw_id>', views.view_hw, name="view_hw"),
    path('quiz/<uuid:q_id>/', views.take_quiz, name="take_quiz"),
    path('quiz/<uuid:q_id>/result/', views.quiz_result, name="quiz_result"),

    #   TEACHER ALL DASHBOARD LINK --->
    path('teacher_dashboard/', RedirectView.as_view(url='/teacher_dashboard/home')),
    path('teacher_dashboard/<str:page>', views.teacher_dashb, name="teacher_dashb"),
    path('teacher_dashboard/add_mark/<int:shift>/', views.add_mark1, name='add_mark1'),
    path('teacher_dashboard/add_mark/<int:shift>/<int:cls>/', views.add_mark2, name='add_mark2'),
    path('teacher_dashboard/add_mark/<int:shift>/<int:cls>/<int:subject>/', views.add_mark3, name='add_mark3'),
    path(
        'teacher_dashboard/add_mark/<int:shift>/<int:cls>/<int:subject>/<int:exam>/', views.add_mark4, name='add_mark4'
    ),
    path('check_hw/<int:hw_id>/', views.check_hw, name='check_hw'),
    path('delete_note/<int:pk>/', views.delete_note, name='delete_note'),
    path('delete_hw/<int:pk>/', views.delete_hw, name='delete_hw'),
    path('delete_notice/<uuid:pk>', views.delete_notice, name="delete_notice"),
    path('make_question/<uuid:q_id>/', views.question_and_answer_make_by_teacher, name='make_question'),
    path('delete_question/<uuid:q_id>/', views.delete_question, name='delete_question'),

    #   GUARDIAN ALL DASHBOARD LINK --->
    path('guardian_dashboard/', RedirectView.as_view(url='/guardian_dashboard/home')),
    path('guardian_dashboard/<str:page>', views.guardian_dashb, name="guardian_dashb"),
    path('guardian_dashboard/child/<int:child_id>/<str:page>', views.guardian_child, name="guardian_child"),

    re_path(r'^media/(?P<path>.*)$', views.media, name='media'),
]
