from django.conf import settings
from django.db import models
from django.db.models import Q
from django.core.validators import MinValueValidator


class Round(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "مسودة"
        OPEN = "open", "مفتوحة"
        CLOSED = "closed", "مغلقة"

    class Visibility(models.TextChoices):
        LIVE = "live", "أثناء التصويت"
        AFTER = "after", "بعد الإغلاق"
        STAFF = "staff", "المشرفون فقط"

    title = models.CharField(max_length=120)
    status = models.CharField(max_length=12, choices=Status.choices, default="draft")
    visibility = models.CharField(max_length=12, choices=Visibility.choices, default="after")
    show_when_closed = models.BooleanField(default=True, db_default=True)
    minimum = models.PositiveIntegerField(default=3, validators=[MinValueValidator(1)])
    catalog = models.JSONField(default=dict)
    design_source = models.CharField(max_length=100, null=True, blank=True)
    style_versions = models.JSONField(null=True, blank=True)
    angle_policy = models.JSONField(null=True, blank=True)
    shortlist = models.JSONField(default=dict, blank=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    opened_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["status"], condition=Q(status="open"), name="one_open_round"
            ),
            models.CheckConstraint(condition=Q(minimum__gte=1), name="positive_threshold"),
        ]

    def __str__(self):
        return self.title

    def can_see(self, user):
        return (
            user.is_staff
            or self.visibility == "live"
            or self.visibility == "after"
            and self.status == "closed"
        )


class Ballot(models.Model):
    election = models.ForeignKey(Round, on_delete=models.PROTECT, related_name="votes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ballots"
    )
    app = models.PositiveIntegerField()
    draft = models.JSONField(null=True)
    submitted = models.JSONField(null=True)
    revision = models.PositiveBigIntegerField(default=0)
    modified = models.DateTimeField(auto_now=True)
    submitted_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["election", "user", "app"], name="one_vote_per_account"
            ),
            models.CheckConstraint(condition=Q(app__gte=1), name="positive_app"),
        ]
        indexes = [models.Index(fields=["election", "app"])]


class ImportedVote(models.Model):
    election = models.ForeignKey(Round, on_delete=models.PROTECT, related_name="imports")
    external_id = models.CharField(max_length=90)
    app = models.PositiveIntegerField()
    name = models.CharField(max_length=120)
    submitted = models.JSONField()
    submitted_at = models.DateTimeField()
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["election", "external_id", "app"], name="one_import_per_identity"
            )
        ]


class Approval(models.Model):
    election = models.ForeignKey(Round, on_delete=models.PROTECT, related_name="approvals")
    app = models.PositiveIntegerField()
    choice = models.JSONField()
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["election", "app"], name="one_approved_per_app")
        ]


class Event(models.Model):
    election = models.ForeignKey(Round, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=240)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]


class DesignWorkspace(models.Model):
    """The single editable library. Never participates in a vote."""
    id = models.CharField(primary_key=True, max_length=8, default="work")
    catalog = models.JSONField()
    updated_at = models.DateTimeField(auto_now=True)
    title = "نسخة العمل"
    status = "draft"
    shortlist = None
    design_source = None
    library = True


class DesignVersion(models.Model):
    style_versions = models.JSONField(null=True, blank=True)
    shortlist = None
    catalog = models.JSONField()
    published = models.BooleanField(default=False)
    description = models.CharField(max_length=160)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]


class DesignEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=240)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]


class StyleEdition(models.Model):
    class State(models.TextChoices):
        DRAFT = "draft", "قيد التطوير"
        APPROVED = "approved", "معتمد"
        PUBLISHED = "published", "منشور"

    key = models.SlugField(max_length=64)
    number = models.PositiveIntegerField()
    state = models.CharField(max_length=12, choices=State.choices, default=State.DRAFT)
    catalog = models.JSONField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                               related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(null=True)
    published_at = models.DateTimeField(null=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                    related_name="+")
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                     related_name="+")

    class Meta:
        ordering = ["key", "-number"]
        constraints = [
            models.UniqueConstraint(fields=["key", "number"], name="unique_style_edition"),
            models.UniqueConstraint(fields=["key"], condition=~Q(state="published"),
                                    name="one_unpublished_edition"),
        ]


class Collection(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="icon_collections")
    name = models.CharField(max_length=70)
    revision = models.PositiveBigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="unique_collection_name")
        ]


class CollectionIcon(models.Model):
    group = models.ForeignKey(Collection, on_delete=models.CASCADE, related_name="icons")
    slug = models.CharField(max_length=160)
    art = models.JSONField()

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["group", "slug"], name="one_icon_per_application")
        ]


class ArtworkPack(models.Model):
    """Immutable, verified manifest. Catalogs pin the SHA separately for every style."""
    sha = models.CharField(primary_key=True, max_length=64)
    slug = models.SlugField(max_length=160)
    revision = models.CharField(max_length=16)
    metadata = models.JSONField()
    records = models.JSONField()
    licenses = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["slug", "revision"], name="one_artwork_manifest")
        ]


class ArtworkImport(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    report = models.JSONField()

    class Meta:
        ordering = ["-pk"]


class SavedView(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    fingerprint = models.CharField(max_length=64)
    source = models.JSONField()
    name = models.CharField(max_length=70)
    favorite = models.BooleanField(default=False)
    view = models.JSONField()
    modified = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "fingerprint", "name"], name="named_scene_view"),
            models.UniqueConstraint(fields=["owner", "fingerprint"], condition=Q(favorite=True),
                                    name="one_favorite_scene_view"),
        ]


class DirectionDecision(models.Model):
    election = models.ForeignKey(Round, related_name="decisions", on_delete=models.PROTECT)
    app = models.PositiveIntegerField()
    source = models.JSONField()
    view = models.JSONField(null=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["election", "app", "-id"])]


class IconProject(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=70, null=True)
    source = models.JSONField()
    fingerprint = models.CharField(max_length=64)
    revision = models.PositiveIntegerField(default=0)
    draft = models.JSONField(null=True)
    archived = models.BooleanField(default=False)
    modified = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="owner_project_name"),
            models.UniqueConstraint(fields=["owner", "fingerprint"], condition=Q(name=None),
                                    name="single_working_copy"),
        ]


class IconRevision(models.Model):
    project = models.ForeignKey(IconProject, related_name="versions", on_delete=models.PROTECT)
    number = models.PositiveIntegerField()
    document = models.JSONField()
    digest = models.CharField(max_length=64)
    note = models.CharField(max_length=600, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    preview = models.BinaryField(null=True)
    model = models.BinaryField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "number"], name="unique_icon_revision"),
        ]


class EditorReceipt(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    token = models.CharField(max_length=64)
    fingerprint = models.CharField(max_length=64)
    response = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "token"], name="editor_retry"),
        ]


class DesignSubmission(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "بانتظار المراجعة"
        ACCEPT = "accept", "قُبلت في مسودة النمط"
        CHANGE = "change", "مطلوب تعديل"
        REJECT = "reject", "مرفوضة"

    version = models.OneToOneField(IconRevision, on_delete=models.PROTECT)
    title = models.CharField(max_length=70)
    app = models.SlugField(max_length=120)
    style = models.SlugField(max_length=64)
    idea = models.PositiveIntegerField()
    anchor = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    reason = models.CharField(max_length=600,blank=True)
    decided_at = models.DateTimeField(null=True)
    edition = models.ForeignKey(StyleEdition, null=True, on_delete=models.PROTECT)
