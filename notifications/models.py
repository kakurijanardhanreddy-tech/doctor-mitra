from django.db import models


class WhatsAppNotification(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Waiting to send"
        NOT_CONFIGURED = "not_configured", "Not sent: WhatsApp not set up"
        SENDING = "sending", "Sending"
        ACCEPTED = "accepted", "Accepted by Meta (delivery not yet proven)"
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        READ = "read", "Read"
        FAILED = "failed", "Failed"
        UNKNOWN = "unknown", "Unknown: check before sending again"
        SKIPPED = "skipped", "Skipped: outdated or consent withdrawn"

    appointment = models.ForeignKey(
        "appointments.Appointment", on_delete=models.CASCADE, related_name="whatsapp_messages")
    event = models.CharField(max_length=20)
    dedupe_key = models.CharField(max_length=80, unique=True)
    recipient = models.CharField(max_length=16)
    parameters = models.JSONField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED, db_index=True)
    message_id = models.CharField(max_length=200, blank=True, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "WhatsApp message"

    def __str__(self):
        return f"{self.appointment.reference} {self.event}"


class SheetSync(models.Model):
    """Records whether an appointment row was written to the Google Sheet."""

    class Status(models.TextChoices):
        SYNCED = "synced", "Saved in Google Sheet"
        FAILED = "failed", "Failed"

    appointment = models.OneToOneField("appointments.Appointment", on_delete=models.CASCADE, related_name="sheet_sync")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.FAILED)
    error = models.CharField(max_length=300, blank=True)
    synced_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Google Sheet record"
        verbose_name_plural = "Google Sheet records"

    def __str__(self):
        return f"{self.appointment} - {self.get_status_display()}"
