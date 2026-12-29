"""Additive Django models for HopRo (BSR05) extending core.User and core.Room."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class HoproRole(models.TextChoices):
    """Four least-privilege system roles in HopRo."""

    PARTICIPANT = "participant", "Participant"
    SECRETARY = "secretary", "Secretary"
    CHAIR = "chair", "Chair"
    ADMIN = "admin", "Admin"


class FontScale(models.TextChoices):
    """Supported root accessibility font scale presets."""

    STANDARD = "1.0", "1.0x"
    LARGE = "1.2", "1.2x"
    EXTRA_LARGE = "1.35", "1.35x"


class AuthSource(models.TextChoices):
    """Authentication origin for a HopRo user profile."""

    OIDC = "oidc", "Keycloak OIDC"
    EMPLOYEE_ID = "employee_id", "Employee ID"


class ConsentPurpose(models.TextChoices):
    """Legally separated consent purposes (Luat 91/2025 & ND 356/2025)."""

    VOICE_PROFILE = "voice_profile", "Voice Profile Storage"
    MODEL_IMPROVEMENT = "model_improvement", "Anonymized Model Improvement"
    MEETING_RECORDING = "meeting_recording", "Meeting Recording & Transcription"


class MeetingMode(models.TextChoices):
    """Physical/remote configuration for a HopRo meeting."""

    IN_ROOM = "in_room", "In-Room"
    ONLINE = "online", "Online"
    HYBRID = "hybrid", "Hybrid"


class MeetingStatus(models.TextChoices):
    """Lifecycle states of a HopRo meeting."""

    SCHEDULED = "scheduled", "Scheduled"
    LIVE = "live", "Live"
    PAUSED = "paused", "Paused"
    PROCESSING = "processing", "Processing"
    PROCESSING_FAILED = "processing_failed", "Processing Failed"
    DRAFT = "draft", "Draft"
    WAITING_SIGN = "waiting_sign", "Waiting Sign"
    RETURNED = "returned", "Returned"
    SIGNED = "signed", "Signed"
    CANCELLED = "cancelled", "Cancelled"


class AudioStatus(models.TextChoices):
    """Storage lifecycle states for encrypted meeting audio."""

    ACTIVE = "active", "Active"
    DELETED = "deleted", "Deleted"
    DELETE_FAILED = "delete_failed", "Delete Failed"


class MarkedWordStatus(models.TextChoices):
    """Review and provenance states for marked transcript words."""

    CHANGED = "changed", "Changed"
    UNCERTAIN = "uncertain", "Uncertain"
    LLM_GUESS = "llm_guess", "LLM Guess"
    CONFIRMED = "confirmed", "Confirmed"
    REJECTED = "rejected", "Rejected"


class ChangeActor(models.TextChoices):
    """Actor responsible for a transcript word transformation."""

    MACHINE = "machine", "Machine"
    RULE = "rule", "Deterministic Rule"
    LLM = "llm", "Constrained LLM"
    SPEAKER = "speaker", "Speaker"
    SECRETARY = "secretary", "Secretary"


class MinutesStatus(models.TextChoices):
    """Workflow states for meeting minutes (bien_ban)."""

    DRAFT = "draft", "Draft"
    REVIEWED = "reviewed", "Reviewed"
    WAITING_SIGN = "waiting_sign", "Waiting Sign"
    RETURNED = "returned", "Returned"
    SIGNED = "signed", "Signed"


class TermCategory(models.TextChoices):
    """Classification categories for BSR terminology entries."""

    LETTER_ACRONYM = "letter_acronym", "Letter Acronym"
    VI_ACRONYM = "vi_acronym", "Vietnamese Acronym"
    ENGLISH = "english", "English Term"
    PROPER_NOUN = "proper_noun", "Proper Noun"


class LearnedReadingStatus(models.TextChoices):
    """Review status for text-only self-learned reading candidates."""

    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


class DeletionOutcome(models.TextChoices):
    """Execution outcome for immutable audio deletion audit logs."""

    DELETED = "deleted", "Deleted"
    FAILED = "failed", "Failed"


class HoproUUIDModel(models.Model):
    """Abstract base providing UUID primary key for HopRo models."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class HoproUserProfile(HoproUUIDModel):
    """1:1 extension of core.User storing HopRo role, employee ID, and lockout state."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hopro_profile",
    )
    employee_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    department = models.CharField(max_length=128, blank=True, default="")
    role = models.CharField(
        max_length=20,
        choices=HoproRole.choices,
        default=HoproRole.PARTICIPANT,
    )
    font_scale = models.CharField(
        max_length=8,
        choices=FontScale.choices,
        default=FontScale.STANDARD,
    )
    must_change_password = models.BooleanField(default=False)
    failed_login_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    is_locked_by_admin = models.BooleanField(default=False)
    auth_source = models.CharField(
        max_length=20,
        choices=AuthSource.choices,
        default=AuthSource.EMPLOYEE_ID,
    )
    avatar_data = models.TextField(blank=True, default="")
    enrollment_state = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hopro_nguoi_dung"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.employee_id or self.user_id} ({self.role})"


class ConsentRecord(HoproUUIDModel):
    """Immutable-history consent ledger (dong_y) per Luat 91/2025 & ND 356/2025."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hopro_consents",
    )
    meeting = models.ForeignKey(
        "hopro.HoproMeeting",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="consents",
    )
    purpose = models.CharField(max_length=32, choices=ConsentPurpose.choices)
    consent_version = models.CharField(max_length=64, default="v1.0")
    consent_text_hash = models.CharField(max_length=64, blank=True, default="")
    granted_at = models.DateTimeField(default=timezone.now)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    client_meta = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "hopro_dong_y"
        ordering = ("-granted_at",)
        indexes = [
            models.Index(fields=["user", "purpose", "withdrawn_at"]),
        ]

    def __str__(self):
        return f"Consent({self.user_id}, {self.purpose})"


class VoiceProfileGroup(HoproUUIDModel):
    """Per-user Bayesian probability for one of the 13 phonetic merger groups."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="voice_profile_groups",
    )
    group_id = models.PositiveSmallIntegerField()
    merged_count = models.PositiveIntegerField(default=0)
    measured_count = models.PositiveIntegerField(default=0)
    probability = models.FloatField(default=0.5)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hopro_ho_so_giong"
        ordering = ("group_id",)
        constraints = [
            models.UniqueConstraint(
                fields=["user", "group_id"],
                name="hopro_voice_profile_user_group_uniq",
            ),
        ]

    def recompute_probability(self) -> float:
        """Compute p = (merged_count + 0.5) / (measured_count + 1)."""
        self.probability = (self.merged_count + 0.5) / (self.measured_count + 1)
        return self.probability

    def save(self, *args, **kwargs):
        self.recompute_probability()
        super().save(*args, **kwargs)


class HoproMeeting(HoproUUIDModel):
    """HopRo meeting wrapper (cuoc_hop) linked 1:1 with core.Room."""

    room = models.OneToOneField(
        "core.Room",
        on_delete=models.CASCADE,
        related_name="hopro_meeting",
    )
    title = models.CharField(max_length=255)
    mode = models.CharField(
        max_length=16,
        choices=MeetingMode.choices,
        default=MeetingMode.IN_ROOM,
    )
    scheduled_at = models.DateTimeField()
    chair = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="chaired_hopro_meetings",
    )
    secretary = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="secretary_hopro_meetings",
    )
    status = models.CharField(
        max_length=24,
        choices=MeetingStatus.choices,
        default=MeetingStatus.SCHEDULED,
    )
    retention_days = models.PositiveSmallIntegerField(null=True, blank=True)
    audio_delete_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_hopro_meetings",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hopro_cuoc_hop"
        ordering = ("-scheduled_at",)

    def __str__(self):
        return f"{self.title} ({self.status})"


class MeetingParticipant(HoproUUIDModel):
    """Explicit meeting membership, role, and recording consent state (nguoi_tham_du)."""

    meeting = models.ForeignKey(
        HoproMeeting,
        on_delete=models.CASCADE,
        related_name="participants",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hopro_participations",
    )
    meeting_role = models.CharField(
        max_length=20,
        choices=[
            (HoproRole.PARTICIPANT, "Participant"),
            (HoproRole.SECRETARY, "Secretary"),
            (HoproRole.CHAIR, "Chair"),
        ],
        default=HoproRole.PARTICIPANT,
    )
    has_consented = models.BooleanField(default=False)
    consented_at = models.DateTimeField(null=True, blank=True)
    is_remote_playback_device = models.BooleanField(default=False)

    class Meta:
        db_table = "hopro_nguoi_tham_du"
        constraints = [
            models.UniqueConstraint(
                fields=["meeting", "user"],
                name="hopro_participant_meeting_user_uniq",
            ),
        ]


class MeetingDocument(HoproUUIDModel):
    """Uploaded meeting document (tai_lieu) with extracted terminology."""

    meeting = models.ForeignKey(
        HoproMeeting,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    file_key = models.CharField(max_length=512)
    original_name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=128)
    size_bytes = models.PositiveBigIntegerField()
    extracted_terms = models.JSONField(default=list, blank=True)
    extracted_text = models.TextField(blank=True, default="")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="uploaded_hopro_documents",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hopro_tai_lieu"
        ordering = ("-created_at",)


class MeetingTermOverride(HoproUUIDModel):
    """Per-meeting terminology entries and readings (thu_muc_thu_tu_hop)."""

    class Source(models.TextChoices):
        GLOBAL = "global", "Global"
        EXTRACTED = "extracted", "Extracted"
        MANUAL = "manual", "Manual"

    meeting = models.ForeignKey(
        HoproMeeting,
        on_delete=models.CASCADE,
        related_name="term_overrides",
    )
    canonical_text = models.CharField(max_length=255)
    category = models.CharField(
        max_length=32,
        choices=TermCategory.choices,
        default=TermCategory.LETTER_ACRONYM,
    )
    readings = models.JSONField(default=list, blank=True)
    source = models.CharField(
        max_length=16,
        choices=Source.choices,
        default=Source.MANUAL,
    )

    class Meta:
        db_table = "hopro_thu_muc_thu_tu_hop"


class MeetingAudio(HoproUUIDModel):
    """Encrypted meeting audio object metadata (am_thanh) with strict deletion deadline."""

    meeting = models.ForeignKey(
        HoproMeeting,
        on_delete=models.CASCADE,
        related_name="audio_files",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hopro_audio_files",
    )
    file_key = models.CharField(max_length=512)
    duration_ms = models.PositiveIntegerField(default=0)
    size_bytes = models.PositiveBigIntegerField(default=0)
    delete_at = models.DateTimeField()
    deleted_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=AudioStatus.choices,
        default=AudioStatus.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hopro_am_thanh"
        indexes = [
            models.Index(fields=["status", "delete_at"]),
        ]


class TranscriptSegment(HoproUUIDModel):
    """Speech segment (doan) with N-best ASR hypotheses and audio reference."""

    meeting = models.ForeignKey(
        HoproMeeting,
        on_delete=models.CASCADE,
        related_name="segments",
    )
    speaker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hopro_segments",
    )
    start_ms = models.PositiveIntegerField(default=0)
    end_ms = models.PositiveIntegerField(default=0)
    snr_db = models.FloatField(default=20.0)
    is_overlap = models.BooleanField(default=False)
    nbest_hypotheses = models.JSONField(default=list, blank=True)
    raw_text = models.TextField()
    final_text = models.TextField()
    audio_ref = models.ForeignKey(
        MeetingAudio,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="segments",
    )
    asr_error = models.BooleanField(default=False)
    sequence = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hopro_doan"
        ordering = ("start_ms", "sequence", "created_at")


class SpecialSpan(HoproUUIDModel):
    """Merged post-ASR detector hits on a segment (doan_dac_biet)."""

    segment = models.ForeignKey(
        TranscriptSegment,
        on_delete=models.CASCADE,
        related_name="special_spans",
    )
    char_start = models.PositiveIntegerField(default=0)
    char_end = models.PositiveIntegerField(default=0)
    span_types = models.JSONField(default=list, blank=True)
    signals = models.JSONField(default=dict, blank=True)
    score = models.FloatField(default=0.0)
    resolution_text = models.CharField(max_length=255, blank=True, default="")
    resolved_by = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        db_table = "hopro_doan_dac_biet"


class MarkedWord(HoproUUIDModel):
    """Tracked phonetic, rule, LLM, or human word change (tu_danh_dau)."""

    segment = models.ForeignKey(
        TranscriptSegment,
        on_delete=models.CASCADE,
        related_name="marked_words",
    )
    char_start = models.PositiveIntegerField(default=0)
    char_end = models.PositiveIntegerField(default=0)
    original_word = models.CharField(max_length=255)
    replacement_word = models.CharField(max_length=255, blank=True, default="")
    candidates = models.JSONField(default=list, blank=True)
    phonetic_group_id = models.PositiveSmallIntegerField(null=True, blank=True)
    delta_score = models.FloatField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=MarkedWordStatus.choices,
        default=MarkedWordStatus.UNCERTAIN,
    )
    changed_by = models.CharField(
        max_length=20,
        choices=ChangeActor.choices,
        default=ChangeActor.MACHINE,
    )
    assigned_to_speaker = models.BooleanField(default=False)
    expires_at = models.DateTimeField(null=True, blank=True)
    rationale = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hopro_tu_danh_dau"
        ordering = ("created_at", "char_start")


class MeetingConclusion(HoproUUIDModel):
    """Structured meeting conclusion (ket_luan) linked to >= 1 transcript segment."""

    meeting = models.ForeignKey(
        HoproMeeting,
        on_delete=models.CASCADE,
        related_name="conclusions",
    )
    content = models.TextField()
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_conclusions",
    )
    due_date = models.DateField(null=True, blank=True)
    source_segment_ids = models.JSONField(default=list)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_conclusions",
    )
    order_index = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hopro_ket_luan"
        ordering = ("order_index", "created_at")


class MinutesTemplate(HoproUUIDModel):
    """Admin-managed Word .docx minutes template (mau_bien_ban)."""

    name = models.CharField(max_length=255)
    file_key = models.CharField(max_length=512)
    placeholders_valid = models.BooleanField(default=False)
    validation_report = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_minutes_templates",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hopro_mau_bien_ban"
        ordering = ("-created_at",)


class MeetingMinutes(HoproUUIDModel):
    """Meeting minutes (bien_ban) with optimistic locking and AI watermark."""

    meeting = models.OneToOneField(
        HoproMeeting,
        on_delete=models.CASCADE,
        related_name="minutes",
    )
    version = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=MinutesStatus.choices,
        default=MinutesStatus.DRAFT,
    )
    content_json = models.JSONField(default=dict)
    has_watermark = models.BooleanField(default=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_minutes",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    signed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="signed_minutes",
    )
    signed_at = models.DateTimeField(null=True, blank=True)
    content_sha256 = models.CharField(max_length=64, blank=True, default="")
    return_reason = models.TextField(blank=True, default="")
    template = models.ForeignKey(
        MinutesTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="minutes_instances",
    )
    docx_key = models.CharField(max_length=512, blank=True, default="")
    pdf_key = models.CharField(max_length=512, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hopro_bien_ban"
        ordering = ("-updated_at",)


class TerminologyEntry(HoproUUIDModel):
    """Global BSR terminology dictionary entry (thuat_ngu)."""

    category = models.CharField(
        max_length=32,
        choices=TermCategory.choices,
        default=TermCategory.LETTER_ACRONYM,
    )
    canonical_text = models.CharField(max_length=255)
    vi_readings = models.JSONField(default=list, blank=True)
    en_readings = models.JSONField(default=list, blank=True)
    full_phrase = models.CharField(max_length=255, blank=True, default="")
    learned_readings = models.JSONField(default=list, blank=True)
    source = models.CharField(max_length=128, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_terminology_entries",
    )
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hopro_thuat_ngu"
        ordering = ("canonical_text",)
        constraints = [
            models.UniqueConstraint(
                Lower("canonical_text"),
                condition=models.Q(deleted_at__isnull=True),
                name="hopro_term_canonical_ci_uniq",
            ),
        ]

    def __str__(self):
        return self.canonical_text


class PendingLearnedReading(HoproUUIDModel):
    """Text-only self-learning queue (cach_doc_hoc_duoc) awaiting Admin review."""

    term = models.ForeignKey(
        TerminologyEntry,
        on_delete=models.CASCADE,
        related_name="pending_readings",
    )
    heard_syllables = models.CharField(max_length=255)
    hit_count = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=16,
        choices=LearnedReadingStatus.choices,
        default=LearnedReadingStatus.PENDING,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_learned_readings",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hopro_cach_doc_hoc_duoc"
        ordering = ("-hit_count", "-updated_at")
        constraints = [
            models.UniqueConstraint(
                fields=["term", "heard_syllables"],
                condition=models.Q(status=LearnedReadingStatus.PENDING),
                name="hopro_pending_reading_term_syllables_uniq",
            ),
        ]


class MeasurementUnit(HoproUUIDModel):
    """Admin-managed measurement units (don_vi_do) for D5 & luat so."""

    symbol = models.CharField(max_length=64, unique=True)
    spoken_forms = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "hopro_don_vi_do"
        ordering = ("symbol",)

    def __str__(self):
        return self.symbol


class RetentionPolicy(HoproUUIDModel):
    """Singleton audio retention configuration (cau_hinh_luu_tru)."""

    class RetentionDays(models.IntegerChoices):
        THREE = 3, "3 days"
        SEVEN = 7, "7 days"
        FOURTEEN = 14, "14 days"

    default_retention_days = models.PositiveSmallIntegerField(
        choices=RetentionDays.choices,
        default=RetentionDays.SEVEN,
    )
    allow_secretary_override = models.BooleanField(default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_retention_policies",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hopro_cau_hinh_luu_tru"

    @classmethod
    def get_solo(cls):
        """Return the singleton retention policy, creating defaults if absent."""
        policy = cls.objects.order_by("id").first()
        if policy is None:
            policy = cls.objects.create()
        return policy


class AudioDeletionAudit(HoproUUIDModel):
    """Immutable content-free audit log for expired audio deletions."""

    meeting_id = models.UUIDField()
    audio_id = models.UUIDField()
    file_key = models.CharField(max_length=512)
    scheduled_delete_at = models.DateTimeField()
    executed_at = models.DateTimeField(default=timezone.now)
    outcome = models.CharField(max_length=16, choices=DeletionOutcome.choices)
    error_code = models.CharField(max_length=128, blank=True, default="")

    class Meta:
        db_table = "hopro_nhat_ky_xoa_am_thanh"
        ordering = ("-executed_at",)
