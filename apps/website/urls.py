from django.urls import path, re_path

from . import views

app_name = "website"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("news/", views.PostListView.as_view(), name="posts"),
    re_path(r"^news/(?P<slug>[-\w\u0980-\u09FF]+)/$", views.PostDetailView.as_view(), name="post"),
]
