from .editor import api as editor
from .naht import views_api
from django.urls import path
from . import views, offline, collections

urlpatterns = [
    path("editor/", editor.page, name="editor"),
    path("editor/review/", editor.review.review, name="editor_review"),
    path("editor/review/<int:rid>/<str:role>/", editor.review_media, name="review_media"),
    path("editor/api/", editor.api, name="editor_api"),
    path("editor/draft/<int:pk>/", editor.draft_preview, name="draft_preview"),
    path("editor/media/<int:rid>/<str:role>/", editor.media, name="editor_media"),
    path("views/", views_api, name="saved_views"),
    path("collections/", collections.listing, name="collections"),
    path("collections/<int:pk>/", collections.detail, name="collection"),
    path("collections/save/", collections.save, name="save_collection"),
    path("offline/", offline.offline, name="offline"),
    path("", views.launcher, name="home"),
    path("design/<int:rid>/", views.design_from, name="design_from"),
    path("manage/", views.manage, name="manage"),
    path("rounds/<int:rid>/vote/<int:app>/", views.save, name="vote"),
    path("rounds/<int:rid>/results/", views.results, name="results"),
    path("rounds/<int:rid>/export/<str:scope>/<str:fmt>/", views.export, name="export"),
    path("rounds/<int:rid>/direction/<int:app>/", views.approve_direction, name="approve_direction"),
    path("rounds/<int:rid>/approve/<int:app>/", views.approve, name="approve"),
    path("rounds/<int:rid>/import/", views.load_files, name="import"),
]
