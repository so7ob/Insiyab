"""Keep all uploaded artwork behind the Django session, including in DEBUG."""

import re
from io import BytesIO
from pathlib import Path

from PIL import Image
from django.conf import settings
from django.core.cache import cache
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


def _tile(data, sha):
    """A fixed-size derivative of the verified preview, never the original asset."""
    key = f"insiyab:tile:144:v1:{sha}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    with Image.open(BytesIO(data), formats=["PNG"]) as image:
        image.thumbnail((144, 144), Image.Resampling.LANCZOS)
        buf = BytesIO()
        image.save(buf, "WEBP", lossless=True, method=2)
    result = buf.getvalue()
    cache.set(key, result, timeout=3600)
    return result


@require_safe
def artwork_media(request, sha, style, slot, role):
    """Reauthorize even cached responses. Neither a URL nor a hash grants access."""
    from django.utils.cache import patch_cache_control, patch_vary_headers
    from django.utils.http import quote_etag
    from django.utils.cache import get_conditional_response
    from ballots.artwork.archive import ROLES, STYLES, digest
    from ballots.artwork.library import path_for
    from ballots.models import ArtworkPack, CollectionIcon, DesignVersion
    from ballots.views import rounds

    user = request.user
    if (not user.is_authenticated or not user.is_active or not re.fullmatch("[0-9a-f]{64}", sha)
            or style not in STYLES or role not in ROLES or not re.fullmatch("native|[1-5]-[0-3]", slot)):
        return HttpResponseNotFound()
    if not user.is_superuser:
        scope = {"catalog__apps__contains": [{"artwork": {style: sha}}],
                 f"catalog__styles__{style}__enabled": True}
        latest = DesignVersion.objects.filter(published=True).values("pk")[:1]
        if not (rounds(user).filter(**scope).exists()
                or DesignVersion.objects.filter(pk__in=latest, **scope).exists()
                or CollectionIcon.objects.filter(group__user=user, art__pack=sha,
                                                  art__slot=slot, art__choice__style=style).exists()):
            return HttpResponseNotFound()
    field = f"records__{style}__{slot}__{role}"
    ref = ArtworkPack.objects.filter(pk=sha).values_list(field, flat=True).first()
    if not ref:
        return HttpResponseNotFound()
    try:
        path = path_for(ref)
        data = path.read_bytes()
        if digest(data) != ref["sha256"]:
            return HttpResponseNotFound()
    except (OSError, RuntimeError, ValueError):
        return HttpResponseNotFound()
    # Recheck scope and source integrity above even for a cached tile or 304.
    mime, checksum = ref["mime"], ref["sha256"]
    if role == "preview" and mime == "image/png" and request.GET.get("size") == "144":
        try:
            data = _tile(data, checksum)
        except (OSError, ValueError, KeyError):
            # Keep the original verified PNG on hosts without a WebP encoder.
            pass
        else:
            mime, checksum = "image/webp", digest(data)
    etag = quote_etag(checksum)
    response = HttpResponse(data, content_type=mime)
    response["ETag"] = etag
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    response["X-Content-Type-Options"] = "nosniff"
    patch_cache_control(response, private=True, no_cache=True, must_revalidate=True)
    patch_vary_headers(response, ("Cookie",))
    return get_conditional_response(request, etag=etag, response=response)
