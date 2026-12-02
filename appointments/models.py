from django.db import models, transaction
from django.utils import timezone


class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    class Mode(models.TextChoices):
        IN_PERSON = "in_person", "In-Person"
        ONLINE = "online", "Online"

    ACTIVE = (Status.PENDING, Status.CONFIRMED)

    full_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=16)
    whatsapp_number = models.CharField(max_length=16, db_index=True)
    email = models.EmailField(blank=True)
    department = models.ForeignKey("doctors.Specialization", on_delete=models.PROTECT, related_name="appointments")
    doctor = models.ForeignKey(
        "doctors.DoctorProfile", on_delete=models.PROTECT, null=True, blank=True, related_name="appointments")
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.IN_PERSON)
    date = models.DateField("Appointment date")
    time = models.TimeField("Appointment time")
    reason = models.TextField(blank=True, max_length=500)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    whatsapp_opt_in = models.BooleanField("Agreed to WhatsApp messages", default=False)
    opted_in_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "date"]), models.Index(fields=["doctor", "date", "time"])]

    @property
    def reference(self):
        return f"APP{1000 + self.pk}" if self.pk else ""

    def __str__(self):
        return f"{self.reference} {self.full_name}"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.doctor_id and self.department_id and self.doctor.department_id != self.department_id:
            raise ValidationError({"doctor": "This doctor belongs to another department."})
        if self.doctor_id and self.status == self.Status.CONFIRMED:
            if not self.doctor.is_verified:
                raise ValidationError({"doctor": "This doctor is not verified yet."})
            clash = Appointment.objects.filter(
                doctor=self.doctor, date=self.date, time=self.time, status=self.Status.CONFIRMED
            ).exclude(pk=self.pk)
            if clash.exists():
                raise ValidationError({"time": "This doctor already has a confirmed appointment at this time."})

    def save(self, *args, **kwargs):
        """Saves, then prepares a WhatsApp message if something important changed."""
        from notifications.emails import queue_email
        from notifications.services import queue_whatsapp
        from notifications.sheets import queue_sheet_sync

        if self.whatsapp_opt_in and not self.opted_in_at:
            self.opted_in_at = timezone.now()
        with transaction.atomic():
            old = None
            if self.pk:
                old = Appointment.objects.select_for_update().filter(pk=self.pk).first()
            if self.doctor_id and self.status == self.Status.CONFIRMED:
                # Lock the doctor so two staff members cannot confirm the same slot together.
                type(self.doctor).objects.select_for_update().get(pk=self.doctor_id)
                self.clean()
            super().save(*args, **kwargs)
            event = self._event(old)
            if event:
                queue_whatsapp(self, event)
                queue_email(self, event)
            queue_sheet_sync(self)

    def _event(self, old):
        if old is None:
            return "received" if self.status == self.Status.PENDING else (
                "confirmed" if self.status == self.Status.CONFIRMED else None)
        if old.status != self.status:
            if self.status in (self.Status.CONFIRMED, self.Status.REJECTED, self.Status.CANCELLED):
                return self.status.value if hasattr(self.status, "value") else self.status
            return None
        if self.status in self.ACTIVE and (old.date, old.time) != (self._date(), self._time()):
            return "rescheduled"
        return None

    def _date(self):
        return self._meta.get_field("date").to_python(self.date)

    def _time(self):
        return self._meta.get_field("time").to_python(self.time)
