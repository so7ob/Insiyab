import secrets
from datetime import timedelta
from functools import wraps
from ipaddress import ip_address

from django.conf import settings
from django.contrib.auth import SESSION_KEY
from django.contrib.auth.decorators import login_required
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import AttemptWindow


def managers_only(fn):
    @wraps(fn)
    @login_required
    def guarded(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return fn(request, *args, **kwargs)

    return guarded


def _client(request):
    # The bundled TLS proxy overwrites X-Real-IP on the private upstream.
    peer = request.META.get("REMOTE_ADDR", "")
    if settings.INS_HTTPS and peer in ("", "127.0.0.1", "::1"):
        peer = request.META.get("HTTP_X_REAL_IP", peer)
    try:
        return str(ip_address(peer))
    except ValueError:
        return "unknown"


def _hash(token):
    return salted_hmac("insiyab.accounts.window", token, algorithm="sha256").hexdigest()


def reserve(request, purpose, subject="", *, limit=8, max_per_origin=120):
    """Reserve before password verification. Return empty tuple when blocked."""
    now = timezone.now()
    deadline = now + timedelta(minutes=15)
    if secrets.randbelow(32) == 0:
        AttemptWindow.objects.filter(expires_at__lte=now).delete()
    client = _client(request)
    key = _hash(f"{purpose}/{client}")
    counters = [(key, max_per_origin)]
    if subject:
        # Restrict a client/login pair, without allowing arbitrary remote
        # attempts to block an account on another device.
        counters.append((_hash(key + "/" + subject[:400].strip().casefold()), limit))
    with transaction.atomic():
        keys = []
        for digest, threshold in counters:
            row, _ = AttemptWindow.objects.select_for_update().get_or_create(
                key=digest, defaults={"expires_at": deadline}
            )
            if row.expires_at <= now:
                row.expires_at = deadline
                row.count = 0
            if row.count >= threshold:
                return ()
            row.count += 1
            row.save(update_fields=("count", "expires_at"))
            keys.append(row.pk)
        return tuple(keys)


def release_login(keys):
    # Successful logins should not exhaust a shared office/public IP quota.
    with transaction.atomic():
        AttemptWindow.objects.filter(pk=keys[0], count__gt=0).update(count=F("count") - 1)
        if len(keys) > 1:
            AttemptWindow.objects.filter(pk=keys[1]).delete()


def revoke_sessions(user_id):
    """Revoke remembered logins when suspending a user or changing privileges.

    Django's DB session table has no account column. Decode only unexpired
    records, in chunks, on the rare administrative change (never on page load).
    """
    live = Session.objects.filter(expire_date__gt=timezone.now())
    keys = []
    for session in live.iterator(chunk_size=200):
        if session.get_decoded().get(SESSION_KEY) == str(user_id):
            keys.append(session.session_key)
            if len(keys) == 200:
                Session.objects.filter(pk__in=keys).delete()
                keys.clear()
    if keys:
        Session.objects.filter(pk__in=keys).delete()
