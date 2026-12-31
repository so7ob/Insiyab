"""Assemble the preserved V3 blank sheet from local originals, without account data."""

import re
from base64 import b64encode
from django.http import StreamingHttpResponse
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET

PLACEHOLDER = re.compile(rb"@@INSIYAB\((static/art/[A-Za-z0-9_./-]+)\)@@")


def blank_parts():
    root = settings.BASE_DIR
    template = (root / "catalog/offline-v3.tpl").read_bytes()
    cursor = 0
    for slot in PLACEHOLDER.finditer(template):
        path = (root / slot[1].decode("ascii")).resolve()
        if not path.is_relative_to((root / "static/art").resolve()):
            raise ValueError("Invalid offline slot")
        yield template[cursor : slot.start()]
        yield b64encode(path.read_bytes())
        cursor = slot.end()
    yield template[cursor:]


@login_required
@require_GET
def offline(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    result = StreamingHttpResponse(blank_parts(), content_type="application/octet-stream")
    result["Content-Disposition"] = 'attachment; filename="Odoo-74-Blank-v3.0.html"'
    return result
