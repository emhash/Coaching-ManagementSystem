from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("account/", include("apps.users.urls")),
    path("panel/", include("apps.dashboard.urls")),
    path("panel/", include("apps.academics.urls")),
    path("panel/", include("apps.attendance.urls")),
    path("panel/", include("apps.exams.urls")),
    path("panel/", include("apps.quizzes.urls")),
    path("panel/", include("apps.finance.urls")),
    path("panel/", include("apps.communication.urls")),
    path("", include("apps.website.urls")),
    # DEBUG only; in production the web server maps /media/ to MEDIA_ROOT
    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),
]

handler403 = "apps.core.views.permission_denied"
