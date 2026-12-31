from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('home.urls')),
]

handler403 = 'home.views.page_403'
handler404 = 'home.views.page_404'
