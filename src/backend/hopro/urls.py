"""URL routing for all HopRo additive endpoints under /api/v1.0/hopro/."""

from django.conf import settings
from django.urls import include, path

from hopro.views.admin_accounts import (
    AdminAccountDetailView,
    AdminAccountListCreateView,
    ParticipantDirectoryView,
)
from hopro.views.admin_governance import (
    AudioDeletionAuditListView,
    MeasurementUnitDetailView,
    MeasurementUnitListCreateView,
    MinutesTemplateActivateView,
    MinutesTemplateDetailView,
    MinutesTemplateListCreateView,
    PendingLearnedReadingApproveView,
    PendingLearnedReadingListView,
    PendingLearnedReadingRejectView,
    RetentionPolicyView,
    TerminologyDetailView,
    TerminologyImportExcelView,
    TerminologyListCreateView,
    TerminologyRestoreView,
)
from hopro.views.auth import (
    ChangePasswordView,
    EmployeeLoginView,
    HoproLogoutView,
    HoproMeView,
    UserAvatarView,
    UserPreferencesView,
)
from hopro.views.live_room import (
    MeetingEndRecordingView,
    MeetingJoinView,
    MeetingPauseRecordingView,
    MeetingRecordingConsentView,
    MeetingResumeRecordingView,
    MeetingStartRecordingView,
    SegmentConclusionCreateView,
)
from hopro.views.live_transcript import (
    InternalSegmentIngestView,
    MeetingTranscriptView,
)
from hopro.views.meetings import (
    MeetingDetailView,
    MeetingDocumentUploadView,
    MeetingListCreateView,
    MeetingTermsView,
)
from hopro.views.minutes import (
    AudioSnippetView,
    MeetingMinutesCreateView,
    MinutesApproveView,
    MinutesDetailUpdateView,
    MinutesExportView,
    MinutesListView,
    MinutesReturnView,
    MinutesSignView,
)
from hopro.views.post_meeting import (
    MeetingNormalizeView,
    MeetingReviewMarkedView,
    PendingWordsListView,
    ResolveMarkedWordView,
)
from hopro.views.voice import (
    EnrollmentNextSentenceView,
    EnrollmentSentenceSubmitView,
    UserConsentView,
    VoiceProfileView,
)

hopro_patterns = [
    # E01: Dual auth, preferences, and Admin account governance
    path("auth/login/", EmployeeLoginView.as_view(), name="hopro-auth-login"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="hopro-auth-change-password"),
    path("auth/logout/", HoproLogoutView.as_view(), name="hopro-auth-logout"),
    path("auth/me/", HoproMeView.as_view(), name="hopro-auth-me"),
    path("me/preferences/", UserPreferencesView.as_view(), name="hopro-me-preferences"),
    path("me/avatar/", UserAvatarView.as_view(), name="hopro-me-avatar"),
    path("admin/accounts/", AdminAccountListCreateView.as_view(), name="hopro-admin-accounts"),
    path("admin/accounts/<uuid:account_id>/", AdminAccountDetailView.as_view(), name="hopro-admin-account-detail"),
    path("participants-directory/", ParticipantDirectoryView.as_view(), name="hopro-participants-directory"),
    # E02: Voice consent, 13-group enrollment, and self-only voice profile
    path("me/consents/", UserConsentView.as_view(), name="hopro-me-consents"),
    path("enroll/next/", EnrollmentNextSentenceView.as_view(), name="hopro-enroll-next"),
    path("enroll/sentences/<int:sentence_id>/", EnrollmentSentenceSubmitView.as_view(), name="hopro-enroll-sentence"),
    path("me/voice-profile/", VoiceProfileView.as_view(), name="hopro-me-voice-profile"),
    # E03: Meeting lifecycle, document ingestion, and per-meeting terminology
    path("meetings/", MeetingListCreateView.as_view(), name="hopro-meetings"),
    path("meetings/<str:meeting_id>/", MeetingDetailView.as_view(), name="hopro-meeting-detail"),
    path("meetings/<str:meeting_id>/documents/", MeetingDocumentUploadView.as_view(), name="hopro-meeting-documents"),
    path("meetings/<str:meeting_id>/terms/", MeetingTermsView.as_view(), name="hopro-meeting-terms"),
    # E04: Recording consent gate, LiveKit join, recording lifecycle, and conclusions
    path("meetings/<str:meeting_id>/consent/", MeetingRecordingConsentView.as_view(), name="hopro-meeting-consent"),
    path("meetings/<str:meeting_id>/join/", MeetingJoinView.as_view(), name="hopro-meeting-join"),
    path("meetings/<str:meeting_id>/start/", MeetingStartRecordingView.as_view(), name="hopro-meeting-start"),
    path("meetings/<str:meeting_id>/pause/", MeetingPauseRecordingView.as_view(), name="hopro-meeting-pause"),
    path("meetings/<str:meeting_id>/resume/", MeetingResumeRecordingView.as_view(), name="hopro-meeting-resume"),
    path("meetings/<str:meeting_id>/end/", MeetingEndRecordingView.as_view(), name="hopro-meeting-end"),
    path("segments/<uuid:segment_id>/conclusion/", SegmentConclusionCreateView.as_view(), name="hopro-segment-conclusion"),
    # E05: Internal live segment ingest and transcript endpoint
    path("internal/meetings/<str:meeting_id>/segments/", InternalSegmentIngestView.as_view(), name="hopro-internal-segments"),
    path("meetings/<str:meeting_id>/transcript/", MeetingTranscriptView.as_view(), name="hopro-meeting-transcript"),
    # E06: Post-meeting normalization, constrained LLM review, pending words & resolve
    path("meetings/<uuid:meeting_id>/normalize/", MeetingNormalizeView.as_view(), name="hopro-meeting-normalize"),
    path("meetings/<uuid:meeting_id>/review-marked/", MeetingReviewMarkedView.as_view(), name="hopro-meeting-review-marked"),
    path("me/pending-words/", PendingWordsListView.as_view(), name="hopro-me-pending-words"),
    path("marked-words/<uuid:word_id>/resolve/", ResolveMarkedWordView.as_view(), name="hopro-resolve-marked-word"),
    # E07: Minutes drafting, cross-check, approval, signing, export & audio snippet
    path("meetings/<uuid:meeting_id>/minutes/", MeetingMinutesCreateView.as_view(), name="hopro-meeting-minutes-create"),
    path("minutes/", MinutesListView.as_view(), name="hopro-minutes-list"),
    path("minutes/<uuid:minutes_id>/", MinutesDetailUpdateView.as_view(), name="hopro-minutes-detail"),
    path("minutes/<uuid:minutes_id>/approve/", MinutesApproveView.as_view(), name="hopro-minutes-approve"),
    path("minutes/<uuid:minutes_id>/sign/", MinutesSignView.as_view(), name="hopro-minutes-sign"),
    path("minutes/<uuid:minutes_id>/return/", MinutesReturnView.as_view(), name="hopro-minutes-return"),
    path("minutes/<uuid:minutes_id>/export/", MinutesExportView.as_view(), name="hopro-minutes-export"),
    path("audio/<uuid:audio_id>/snippet/", AudioSnippetView.as_view(), name="hopro-audio-snippet"),
    # E08: Admin terminology, learned readings, units, templates & retention
    path("terms/", TerminologyListCreateView.as_view(), name="hopro-terms"),
    path("terms/import-excel/", TerminologyImportExcelView.as_view(), name="hopro-terms-import"),
    path("terms/pending/", PendingLearnedReadingListView.as_view(), name="hopro-terms-pending"),
    path("terms/pending/<uuid:pending_id>/approve/", PendingLearnedReadingApproveView.as_view(), name="hopro-terms-pending-approve"),
    path("terms/pending/<uuid:pending_id>/reject/", PendingLearnedReadingRejectView.as_view(), name="hopro-terms-pending-reject"),
    path("terms/<uuid:term_id>/", TerminologyDetailView.as_view(), name="hopro-term-detail"),
    path("terms/<uuid:term_id>/restore/", TerminologyRestoreView.as_view(), name="hopro-term-restore"),
    path("units/", MeasurementUnitListCreateView.as_view(), name="hopro-units"),
    path("units/<uuid:unit_id>/", MeasurementUnitDetailView.as_view(), name="hopro-unit-detail"),
    path("templates/", MinutesTemplateListCreateView.as_view(), name="hopro-templates"),
    path("templates/<uuid:template_id>/", MinutesTemplateDetailView.as_view(), name="hopro-template-detail"),
    path("templates/<uuid:template_id>/activate/", MinutesTemplateActivateView.as_view(), name="hopro-template-activate"),
    path("settings/retention/", RetentionPolicyView.as_view(), name="hopro-retention-settings"),
    path("admin/audio-deletion-logs/", AudioDeletionAuditListView.as_view(), name="hopro-audio-deletion-logs"),
]

urlpatterns = [
    path(f"api/{settings.API_VERSION}/hopro/", include(hopro_patterns)),
]
