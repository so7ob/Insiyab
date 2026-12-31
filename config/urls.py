from .media import studio_media, artwork_media
from django.urls import path, include
from django.http import JsonResponse
from django.db import connection


def health(request):
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health/", health),
    path("accounts/", include("accounts.urls")),
    path("media/artwork/<str:sha>/<str:style>/<str:slot>/<str:role>", artwork_media),
    path("media/studio/<int:bucket>/<str:file>", studio_media, name="studio_media"),
    path("studio/", include("ballots.studio_urls")),
    path("design-system/", include("ballots.design_urls")),
    path("", include("ballots.urls")),
]
