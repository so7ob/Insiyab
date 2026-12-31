from django.urls import path, register_converter

from . import app_create, design, studio_urls, editions, ideas
from .artwork.management import management


class WorkspaceConverter:
    regex = "work"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return str(value)


register_converter(WorkspaceConverter, "workspace")
urlpatterns = [
    path("", design.overview, name="design"),
    path("packs/", management, name="design_packs"),
    path("ideas/", ideas.directory, name="design_ideas"),
    path("styles/", design.overview, {"section": "styles"}, name="design_styles"),
    path("styles/<slug:key>/versions/", editions.history, name="edition_history"),
    path("versions/", design.versions, name="design_versions"),
    path("<workspace:rid>/applications/<int:aid>/", app_create.application_edit,
         name="design_application"),
    path("<workspace:rid>/style/<slug:key>/copy/", design.duplicate, name="design_copy"),
    *studio_urls.routes("<workspace:rid>/"),
]
