from django.conf import settings
from django.db import models
from django.utils import timezone


class Invitation(models.Model):
    """Single-use registration grant. Only a digest of the bearer code is stored."""

    digest = models.CharField(max_length=64, unique=True)
    email = models.EmailField(db_index=True)
    supervisor = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="issued_invitations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="accepted_invitations",
    )

    @classmethod
    def pending(cls):
        # A link is only usable while its issuer can still grant its role.
        return cls.objects.filter(
            created_by__is_active=True,
            created_by__is_superuser=True,
            accepted_at__isnull=True,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        )

    @property
    def status(self):
        if self.accepted_at:
            return "used"
        if self.revoked_at:
            return "revoked"
        return "expired" if self.expires_at <= timezone.now() else "pending"

    class Meta:
        ordering = ["-created_at"]


class AttemptWindow(models.Model):
    """Short-lived throttle state, shared by all web workers."""

    key = models.CharField(max_length=64, primary_key=True)
    expires_at = models.DateTimeField(db_index=True)
    count = models.PositiveIntegerField(default=0)


class Portrait(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    png = models.BinaryField()
