from django.urls import path

from . import app_create, batch, removal, studio

def routes(base):
    app = base + "style/<slug:key>/app/<int:aid>/"
    idea = app + "idea/<int:idx>/"

    return [
        path(base + "styles/", studio.participation, name="studio_participation"),
        path(base + "applications/new/", app_create.application_new, name="studio_application_new"),
        path(app + "batch/", batch.batch, name="studio_batch"),
        path(app + "icon/<slug:token>/reset/", removal.variant_reset, name="studio_variant_reset"),
        path(
            idea + "icon/<int:pos>/version/",
            studio.proposal,
            {"specific": True},
            name="studio_icon_version",
        ),
        path(
            base + "style/<slug:key>/delete/",
            removal.style_delete,
            name="studio_style_delete",
        ),
        path(
            base + "palettes/<slug:code>/delete/",
            removal.palette_delete,
            name="studio_palette_delete",
        ),
        path(app + "reset/", removal.native_reset, name="studio_native_reset"),
        path(
            app + "icon/<slug:token>/delete/",
            removal.icon_delete,
            name="studio_icon_delete",
        ),
        path(base, studio.studio, name="studio"),
        path(base + "new/", studio.style_form, name="studio_style_new"),
        path(base + "palettes/", studio.palettes, name="studio_palettes"),
        path(base + "palettes/<slug:code>/", studio.palettes, name="studio_palette"),
        path(base + "style/<slug:key>/", studio.studio, name="studio_style"),
        path(base + "style/<slug:key>/edit/", studio.style_form, name="studio_style_edit"),
        path(app, studio.app_editor, name="studio_app"),
        path(app + "idea/new/", studio.proposal, name="studio_idea_new"),
        path(idea, studio.proposal, name="studio_idea_edit"),
        path(idea + "new/", studio.proposal, {"pos": -1}, name="studio_icon_new"),
        path(idea + "icon/<int:pos>/", studio.proposal, name="studio_icon_edit"),
    ]


urlpatterns = routes("<int:rid>/")
