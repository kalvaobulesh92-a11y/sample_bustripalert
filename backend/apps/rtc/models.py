"""RTC Provider synchronization and status logs (APSRTC / TGSRTC / GTFS).
Kept strictly independent so one provider failure never impacts another or private operators.
"""

from django.db import models


class RTCProviderSyncLog(models.Model):
    class Provider(models.TextChoices):
        APSRTC = "APSRTC", "APSRTC"
        TGSRTC = "TGSRTC", "TGSRTC"
        RECLAIM_CITY = "RECLAIM_CITY", "Reclaim City Community Dataset"

    class Status(models.TextChoices):
        SUCCESS = "SUCCESS", "Success"
        UNAVAILABLE = "UNAVAILABLE", "Unavailable / No Verified Public API"
        ERROR = "ERROR", "Error"

    provider = models.CharField(max_length=25, choices=Provider.choices)
    status = models.CharField(max_length=20, choices=Status.choices)
    source_url = models.URLField(blank=True)
    records_checked = models.PositiveIntegerField(default=0)
    message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
