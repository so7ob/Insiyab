"""Bounded one-shot renderer. No network inputs, paths, scripts or pixels from the voter."""
import io
import json
import subprocess

from django.conf import settings
from PIL import Image


def worker(raw, recipe):
    descriptor = json.dumps(recipe, allow_nan=False, separators=(",", ":")).encode()
    if len(raw) > 16 * 1024**2 or len(descriptor) > 1024**2:
        raise ValueError("حجم المشهد")
    try:
        result = subprocess.run(
            ["prlimit", "--cpu=6", "--as=2147483648", "--nofile=64", "--", "node",
             "--max-old-space-size=192", "--jitless", "scripts/scene.cjs"],
            cwd=settings.BASE_DIR, env={"PATH": "/usr/local/bin:/usr/bin:/bin"},
            input=descriptor+b"\n"+raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=15, check=True,
        )
    except subprocess.SubprocessError as exc:
        raise RuntimeError("تعذّر التصيير") from exc
    return result.stdout


def render(raw, origin, view, *, colors=None, dark=False, model=None):
    recipe = dict(origin=origin, colors=colors, dark=dark, model=model,
                  camera=dict(az=view["azimuthDeg"], el=view["elevationDeg"], zoom=1))
    pixels = worker(raw, recipe)
    image = Image.frombytes("RGBA", (320, 320), pixels)
    if not image.getbbox():
        raise ValueError("لا توجد أجزاء ظاهرة")
    result = io.BytesIO()
    image.save(result, format="PNG")
    return result.getvalue()
