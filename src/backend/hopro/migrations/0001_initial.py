"""Initial additive migration for HopRo (BSR05) 19 domain tables."""

import uuid

import django.db.models.deletion
import django.db.models.functions.text
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    """Create all 19 hopro_* tables without altering core_* tables."""

    initial = True

    dependencies = [
        ("core", "0033_room_encryption_mode"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AudioDeletionAudit",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("meeting_id", models.UUIDField()),
                ("audio_id", models.UUIDField()),
                ("file_key", models.CharField(max_length=512)),
                ("scheduled_delete_at", models.DateTimeField()),
                (
                    "executed_at",
                    models.DateTimeField(default=django.utils.timezone.now),
                ),
                (
                    "outcome",
                    models.CharField(
                        choices=[("deleted", "Deleted"), ("failed", "Failed")],
                        max_length=16,
                    ),
                ),
                (
                    "error_code",
                    models.CharField(blank=True, default="", max_length=128),
                ),
            ],
            options={
                "db_table": "hopro_nhat_ky_xoa_am_thanh",
                "ordering": ("-executed_at",),
            },
        ),
        migrations.CreateModel(
            name="MeasurementUnit",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("symbol", models.CharField(max_length=64, unique=True)),
                ("spoken_forms", models.JSONField(blank=True, default=list)),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={
                "db_table": "hopro_don_vi_do",
                "ordering": ("symbol",),
            },
        ),
        migrations.CreateModel(
            name="HoproUserProfile",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "employee_id",
                    models.CharField(blank=True, max_length=64, null=True, unique=True),
                ),
                (
                    "department",
                    models.CharField(blank=True, default="", max_length=128),
                ),
                (
                    "role",
                    models.CharField(
                        choices=[
                            ("participant", "Participant"),
                            ("secretary", "Secretary"),
                            ("chair", "Chair"),
                            ("admin", "Admin"),
                        ],
                        default="participant",
                        max_length=20,
                    ),
                ),
                (
                    "font_scale",
                    models.CharField(
                        choices=[("1.0", "1.0x"), ("1.2", "1.2x"), ("1.35", "1.35x")],
                        default="1.0",
                        max_length=8,
                    ),
                ),
                ("must_change_password", models.BooleanField(default=False)),
                ("failed_login_count", models.PositiveSmallIntegerField(default=0)),
                ("locked_until", models.DateTimeField(blank=True, null=True)),
                ("is_locked_by_admin", models.BooleanField(default=False)),
                (
                    "auth_source",
                    models.CharField(
                        choices=[("oidc", "Keycloak OIDC"), ("employee_id", "Employee ID")],
                        default="employee_id",
                        max_length=20,
                    ),
                ),
                ("enrollment_state", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="hopro_profile",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_nguoi_dung",
                "ordering": ("-created_at",),
            },
        ),
        migrations.CreateModel(
            name="HoproMeeting",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("title", models.CharField(max_length=255)),
                (
                    "mode",
                    models.CharField(
                        choices=[
                            ("in_room", "In-Room"),
                            ("online", "Online"),
                            ("hybrid", "Hybrid"),
                        ],
                        default="in_room",
                        max_length=16,
                    ),
                ),
                ("scheduled_at", models.DateTimeField()),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("scheduled", "Scheduled"),
                            ("live", "Live"),
                            ("paused", "Paused"),
                            ("processing", "Processing"),
                            ("processing_failed", "Processing Failed"),
                            ("draft", "Draft"),
                            ("waiting_sign", "Waiting Sign"),
                            ("returned", "Returned"),
                            ("signed", "Signed"),
                            ("cancelled", "Cancelled"),
                        ],
                        default="scheduled",
                        max_length=24,
                    ),
                ),
                ("retention_days", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("audio_delete_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "chair",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="chaired_hopro_meetings",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="created_hopro_meetings",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "room",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="hopro_meeting",
                        to="core.room",
                    ),
                ),
                (
                    "secretary",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="secretary_hopro_meetings",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_cuoc_hop",
                "ordering": ("-scheduled_at",),
            },
        ),
        migrations.CreateModel(
            name="MeetingAudio",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("file_key", models.CharField(max_length=512)),
                ("duration_ms", models.PositiveIntegerField(default=0)),
                ("size_bytes", models.PositiveBigIntegerField(default=0)),
                ("delete_at", models.DateTimeField()),
                ("deleted_at", models.DateTimeField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("active", "Active"),
                            ("deleted", "Deleted"),
                            ("delete_failed", "Delete Failed"),
                        ],
                        default="active",
                        max_length=20,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "meeting",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="audio_files",
                        to="hopro.hopromeeting",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="hopro_audio_files",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_am_thanh",
            },
        ),
        migrations.CreateModel(
            name="MeetingConclusion",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("content", models.TextField()),
                ("due_date", models.DateField(blank=True, null=True)),
                ("source_segment_ids", models.JSONField(default=list)),
                ("order_index", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "assignee",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="assigned_conclusions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="created_conclusions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "meeting",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="conclusions",
                        to="hopro.hopromeeting",
                    ),
                ),
            ],
            options={
                "db_table": "hopro_ket_luan",
                "ordering": ("order_index", "created_at"),
            },
        ),
        migrations.CreateModel(
            name="MeetingDocument",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("file_key", models.CharField(max_length=512)),
                ("original_name", models.CharField(max_length=255)),
                ("mime_type", models.CharField(max_length=128)),
                ("size_bytes", models.PositiveBigIntegerField()),
                ("extracted_terms", models.JSONField(blank=True, default=list)),
                ("extracted_text", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "meeting",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="documents",
                        to="hopro.hopromeeting",
                    ),
                ),
                (
                    "uploaded_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="uploaded_hopro_documents",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_tai_lieu",
                "ordering": ("-created_at",),
            },
        ),
        migrations.CreateModel(
            name="MeetingTermOverride",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("canonical_text", models.CharField(max_length=255)),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("letter_acronym", "Letter Acronym"),
                            ("vi_acronym", "Vietnamese Acronym"),
                            ("english", "English Term"),
                            ("proper_noun", "Proper Noun"),
                        ],
                        default="letter_acronym",
                        max_length=32,
                    ),
                ),
                ("readings", models.JSONField(blank=True, default=list)),
                (
                    "source",
                    models.CharField(
                        choices=[
                            ("global", "Global"),
                            ("extracted", "Extracted"),
                            ("manual", "Manual"),
                        ],
                        default="manual",
                        max_length=16,
                    ),
                ),
                (
                    "meeting",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="term_overrides",
                        to="hopro.hopromeeting",
                    ),
                ),
            ],
            options={
                "db_table": "hopro_thu_muc_thu_tu_hop",
            },
        ),
        migrations.CreateModel(
            name="MinutesTemplate",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                ("file_key", models.CharField(max_length=512)),
                ("placeholders_valid", models.BooleanField(default=False)),
                ("validation_report", models.JSONField(blank=True, default=dict)),
                ("is_active", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "uploaded_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="uploaded_minutes_templates",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_mau_bien_ban",
                "ordering": ("-created_at",),
            },
        ),
        migrations.CreateModel(
            name="MeetingMinutes",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("version", models.PositiveIntegerField(default=1)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("draft", "Draft"),
                            ("reviewed", "Reviewed"),
                            ("waiting_sign", "Waiting Sign"),
                            ("returned", "Returned"),
                            ("signed", "Signed"),
                        ],
                        default="draft",
                        max_length=20,
                    ),
                ),
                ("content_json", models.JSONField(default=dict)),
                ("has_watermark", models.BooleanField(default=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("signed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "content_sha256",
                    models.CharField(blank=True, default="", max_length=64),
                ),
                ("return_reason", models.TextField(blank=True, default="")),
                ("docx_key", models.CharField(blank=True, default="", max_length=512)),
                ("pdf_key", models.CharField(blank=True, default="", max_length=512)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "approved_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="approved_minutes",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "meeting",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="minutes",
                        to="hopro.hopromeeting",
                    ),
                ),
                (
                    "signed_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="signed_minutes",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "template",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="minutes_instances",
                        to="hopro.minutestemplate",
                    ),
                ),
            ],
            options={
                "db_table": "hopro_bien_ban",
                "ordering": ("-updated_at",),
            },
        ),
        migrations.CreateModel(
            name="RetentionPolicy",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "default_retention_days",
                    models.PositiveSmallIntegerField(
                        choices=[(3, "3 days"), (7, "7 days"), (14, "14 days")],
                        default=7,
                    ),
                ),
                ("allow_secretary_override", models.BooleanField(default=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "updated_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="updated_retention_policies",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_cau_hinh_luu_tru",
            },
        ),
        migrations.CreateModel(
            name="TerminologyEntry",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("letter_acronym", "Letter Acronym"),
                            ("vi_acronym", "Vietnamese Acronym"),
                            ("english", "English Term"),
                            ("proper_noun", "Proper Noun"),
                        ],
                        default="letter_acronym",
                        max_length=32,
                    ),
                ),
                ("canonical_text", models.CharField(max_length=255)),
                ("vi_readings", models.JSONField(blank=True, default=list)),
                ("en_readings", models.JSONField(blank=True, default=list)),
                ("full_phrase", models.CharField(blank=True, default="", max_length=255)),
                ("learned_readings", models.JSONField(blank=True, default=list)),
                ("source", models.CharField(blank=True, default="", max_length=128)),
                ("deleted_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="created_terminology_entries",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_thuat_ngu",
                "ordering": ("canonical_text",),
            },
        ),
        migrations.CreateModel(
            name="PendingLearnedReading",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("heard_syllables", models.CharField(max_length=255)),
                ("hit_count", models.PositiveIntegerField(default=1)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("approved", "Approved"),
                            ("rejected", "Rejected"),
                        ],
                        default="pending",
                        max_length=16,
                    ),
                ),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "reviewed_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="reviewed_learned_readings",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "term",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="pending_readings",
                        to="hopro.terminologyentry",
                    ),
                ),
            ],
            options={
                "db_table": "hopro_cach_doc_hoc_duoc",
                "ordering": ("-hit_count", "-updated_at"),
            },
        ),
        migrations.CreateModel(
            name="TranscriptSegment",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("start_ms", models.PositiveIntegerField(default=0)),
                ("end_ms", models.PositiveIntegerField(default=0)),
                ("snr_db", models.FloatField(default=20.0)),
                ("is_overlap", models.BooleanField(default=False)),
                ("nbest_hypotheses", models.JSONField(blank=True, default=list)),
                ("raw_text", models.TextField()),
                ("final_text", models.TextField()),
                ("asr_error", models.BooleanField(default=False)),
                ("sequence", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "audio_ref",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="segments",
                        to="hopro.meetingaudio",
                    ),
                ),
                (
                    "meeting",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="segments",
                        to="hopro.hopromeeting",
                    ),
                ),
                (
                    "speaker",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="hopro_segments",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_doan",
                "ordering": ("start_ms", "sequence", "created_at"),
            },
        ),
        migrations.CreateModel(
            name="SpecialSpan",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("char_start", models.PositiveIntegerField(default=0)),
                ("char_end", models.PositiveIntegerField(default=0)),
                ("span_types", models.JSONField(blank=True, default=list)),
                ("signals", models.JSONField(blank=True, default=dict)),
                ("score", models.FloatField(default=0.0)),
                (
                    "resolution_text",
                    models.CharField(blank=True, default="", max_length=255),
                ),
                (
                    "resolved_by",
                    models.CharField(blank=True, default="", max_length=32),
                ),
                (
                    "segment",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="special_spans",
                        to="hopro.transcriptsegment",
                    ),
                ),
            ],
            options={
                "db_table": "hopro_doan_dac_biet",
            },
        ),
        migrations.CreateModel(
            name="MarkedWord",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("char_start", models.PositiveIntegerField(default=0)),
                ("char_end", models.PositiveIntegerField(default=0)),
                ("original_word", models.CharField(max_length=255)),
                (
                    "replacement_word",
                    models.CharField(blank=True, default="", max_length=255),
                ),
                ("candidates", models.JSONField(blank=True, default=list)),
                (
                    "phonetic_group_id",
                    models.PositiveSmallIntegerField(blank=True, null=True),
                ),
                ("delta_score", models.FloatField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("changed", "Changed"),
                            ("uncertain", "Uncertain"),
                            ("llm_guess", "LLM Guess"),
                            ("confirmed", "Confirmed"),
                            ("rejected", "Rejected"),
                        ],
                        default="uncertain",
                        max_length=20,
                    ),
                ),
                (
                    "changed_by",
                    models.CharField(
                        choices=[
                            ("machine", "Machine"),
                            ("rule", "Deterministic Rule"),
                            ("llm", "Constrained LLM"),
                            ("speaker", "Speaker"),
                            ("secretary", "Secretary"),
                        ],
                        default="machine",
                        max_length=20,
                    ),
                ),
                ("assigned_to_speaker", models.BooleanField(default=False)),
                ("expires_at", models.DateTimeField(blank=True, null=True)),
                ("rationale", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "segment",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="marked_words",
                        to="hopro.transcriptsegment",
                    ),
                ),
            ],
            options={
                "db_table": "hopro_tu_danh_dau",
                "ordering": ("created_at", "char_start"),
            },
        ),
        migrations.CreateModel(
            name="ConsentRecord",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "purpose",
                    models.CharField(
                        choices=[
                            ("voice_profile", "Voice Profile Storage"),
                            ("model_improvement", "Anonymized Model Improvement"),
                            ("meeting_recording", "Meeting Recording & Transcription"),
                        ],
                        max_length=32,
                    ),
                ),
                ("consent_version", models.CharField(default="v1.0", max_length=64)),
                (
                    "consent_text_hash",
                    models.CharField(blank=True, default="", max_length=64),
                ),
                (
                    "granted_at",
                    models.DateTimeField(default=django.utils.timezone.now),
                ),
                ("withdrawn_at", models.DateTimeField(blank=True, null=True)),
                ("client_meta", models.JSONField(blank=True, default=dict)),
                (
                    "meeting",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="consents",
                        to="hopro.hopromeeting",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="hopro_consents",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_dong_y",
                "ordering": ("-granted_at",),
                "indexes": [
                    models.Index(
                        fields=["user", "purpose", "withdrawn_at"],
                        name="hopro_dong__user_id_87bbda_idx",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="MeetingParticipant",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "meeting_role",
                    models.CharField(
                        choices=[
                            ("participant", "Participant"),
                            ("secretary", "Secretary"),
                            ("chair", "Chair"),
                        ],
                        default="participant",
                        max_length=20,
                    ),
                ),
                ("has_consented", models.BooleanField(default=False)),
                ("consented_at", models.DateTimeField(blank=True, null=True)),
                ("is_remote_playback_device", models.BooleanField(default=False)),
                (
                    "meeting",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="participants",
                        to="hopro.hopromeeting",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="hopro_participations",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_nguoi_tham_du",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("meeting", "user"),
                        name="hopro_participant_meeting_user_uniq",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="VoiceProfileGroup",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("group_id", models.PositiveSmallIntegerField()),
                ("merged_count", models.PositiveIntegerField(default=0)),
                ("measured_count", models.PositiveIntegerField(default=0)),
                ("probability", models.FloatField(default=0.5)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="voice_profile_groups",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "hopro_ho_so_giong",
                "ordering": ("group_id",),
                "constraints": [
                    models.UniqueConstraint(
                        fields=("user", "group_id"),
                        name="hopro_voice_profile_user_group_uniq",
                    )
                ],
            },
        ),
        migrations.AddIndex(
            model_name="meetingaudio",
            index=models.Index(
                fields=["status", "delete_at"],
                name="hopro_am_th_status_1f5a08_idx",
            ),
        ),
        migrations.AddConstraint(
            model_name="terminologyentry",
            constraint=models.UniqueConstraint(
                django.db.models.functions.text.Lower("canonical_text"),
                condition=models.Q(("deleted_at__isnull", True)),
                name="hopro_term_canonical_ci_uniq",
            ),
        ),
        migrations.AddConstraint(
            model_name="pendinglearnedreading",
            constraint=models.UniqueConstraint(
                fields=("term", "heard_syllables"),
                condition=models.Q(("status", "pending")),
                name="hopro_pending_reading_term_syllables_uniq",
            ),
        ),
    ]
