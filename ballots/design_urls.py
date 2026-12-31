from django.urls import path, register_converter

from . import app_create, design, studio_urls


class WorkspaceConverter:
    regex = "work"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return str(value)


register_converter(WorkspaceConverter, "workspace")
urlpatterns = [
    path("", design.overview, name="design"),
    path("styles/", design.overview, {"section": "styles"}, name="design_styles"),
    path("versions/", design.versions, name="design_versions"),
    path("<workspace:rid>/applications/<int:aid>/", app_create.application_edit,
         name="design_application"),
    path("<workspace:rid>/style/<slug:key>/copy/", design.duplicate, name="design_copy"),
    *studio_urls.routes("<workspace:rid>/"),
]
