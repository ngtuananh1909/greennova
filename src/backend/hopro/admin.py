"""Django admin registrations for HopRo non-content metadata and governance models.

Admin content isolation: content-bearing meeting models (MeetingDocument,
MeetingTermOverride, MeetingAudio, TranscriptSegment, SpecialSpan, MarkedWord,
MeetingConclusion, MeetingMinutes) are intentionally NOT registered here so
Django Admin superusers/staff cannot browse meeting audio, transcripts, or minutes.
"""

from django.contrib import admin

from hopro import models

admin.site.register(models.HoproUserProfile)
admin.site.register(models.ConsentRecord)
admin.site.register(models.VoiceProfileGroup)
admin.site.register(models.HoproMeeting)
admin.site.register(models.MeetingParticipant)
admin.site.register(models.MinutesTemplate)
admin.site.register(models.TerminologyEntry)
admin.site.register(models.PendingLearnedReading)
admin.site.register(models.MeasurementUnit)
admin.site.register(models.RetentionPolicy)
admin.site.register(models.AudioDeletionAudit)
