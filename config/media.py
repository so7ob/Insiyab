"""Keep all uploaded artwork behind the Django session, including in DEBUG."""

import re
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse, HttpResponseNotFound
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

# ballots.studio._save always writes uuid4().hex after normalizing the image.
ART_FILE = re.compile(r"[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}\.(png|svg)")
TYPES = {"png": "image/png", "svg": "image/svg+xml"}


def library_access(user, url):
    from ballots.design import published
    from ballots.models import CollectionIcon
    from ballots.views import rounds, visible_catalog
    from ballots.preview import preview_sources
    import json

    def permitted(record):
        return (url in json.dumps(preview_sources(record)) or
                url in json.dumps(visible_catalog(record.catalog)))

    if CollectionIcon.objects.filter(group__user=user, art__icontains=url).exists() or permitted(published()):
        return True
    return any(permitted(r) for r in rounds(user).filter(catalog__icontains=url))


@never_cache
@require_safe
def studio_media(request, bucket, file):
    # A cloned round may still reference its source round's artwork.
    match = ART_FILE.fullmatch(file)
    if (
        not request.user.is_authenticated
        or not request.user.is_active
        or not match
        or not 0 < bucket < 2**63
    ):
        return HttpResponseNotFound()
    if bucket == 9223372036854775807 and not request.user.is_superuser:
        if not library_access(request.user, request.path):
            return HttpResponseNotFound()
    try:
        root = Path(settings.MEDIA_ROOT).resolve(strict=True)
        image = root / "studio" / str(bucket) / file
        if image.resolve(strict=True) != image or not image.is_file():
            return HttpResponseNotFound()
        mime = TYPES[match[1]]
        if settings.INS_ACCEL_MEDIA:
            response = HttpResponse(content_type=mime)
            response["X-Accel-Redirect"] = f"/_studio/{bucket}/{file}"
        else:
            response = FileResponse(image.open("rb"), content_type=mime)
    except (OSError, RuntimeError):
        return HttpResponseNotFound()
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = (
        "sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src data:"
    )
    return response
