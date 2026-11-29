"""Creates, sends and retries appointment messages."""
import logging

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from dashboard.models import SiteSettings
from integrations import whatsapp

from .models import WhatsAppNotification as Message

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5

STATUS_TEXT = {
    "received": "Request received, waiting for confirmation",
    "confirmed": "Confirmed",
    "rejected": "Not accepted",
    "cancelled": "Cancelled",
    "rescheduled": "Date or time changed",
}


def build_parameters(appointment, event):
    """The eight values placed into the approved template. No medical details."""
    status = STATUS_TEXT[event]
    if event == "rescheduled":
        status += f" ({appointment.get_status_display()})"
    values = [
        appointment.full_name,
        SiteSettings.load().name,
        appointment.reference,
        appointment.department.name,
        appointment.doctor.name if appointment.doctor else "To be assigned",
        appointment._date().strftime("%d-%m-%Y"),
        appointment._time().strftime("%I:%M %p"),
        status,
    ]
    return [" ".join(str(v).split()) for v in values]  # Meta rejects line breaks and long gaps


def queue_whatsapp(appointment, event):
    """Records one message per change, only for patients who agreed."""
    if not appointment.whatsapp_opt_in:
        return None
    stamp = "" if event == "received" else f":{appointment.updated_at.timestamp()}"
    message, created = Message.objects.get_or_create(
        dedupe_key=f"{appointment.pk}:{event}{stamp}",
        defaults={"appointment": appointment, "event": event,
                  "recipient": appointment.whatsapp_number,
                  "parameters": build_parameters(appointment, event)})
    if created:
        # Send only after the appointment is safely saved in the database.
        transaction.on_commit(lambda: deliver(message.pk), robust=True)
    return message


def deliver(pk):
    """Sends one message. Only one program can claim it, which prevents duplicates."""
    claimed = Message.objects.filter(
        pk=pk, status__in=["queued", "not_configured", "failed", "unknown"]
    ).update(status="sending", updated_at=timezone.now())
    if not claimed:
        return
    message = Message.objects.select_related("appointment").get(pk=pk)
    newer = Message.objects.filter(appointment=message.appointment, pk__gt=pk).exists()
    if newer or not message.appointment.whatsapp_opt_in:
        _finish(message, "skipped", "")
        return
    if not whatsapp.is_configured():
        _finish(message, "not_configured", "Add the WhatsApp settings to the .env file.")
        return
    Message.objects.filter(pk=pk).update(attempts=F("attempts") + 1)
    try:
        message_id = whatsapp.send_template(message.recipient, message.parameters)
    except whatsapp.Rejected as error:
        _finish(message, "failed", str(error))
    except whatsapp.Uncertain as error:
        _finish(message, "unknown", str(error))
    except Exception:
        logger.exception("WhatsApp message %s could not be sent", pk)
        _finish(message, "unknown", "Unexpected error. See the terminal.")
    else:
        Message.objects.filter(pk=pk).update(
            status="accepted", message_id=message_id, error="", updated_at=timezone.now())


def _finish(message, status, error):
    Message.objects.filter(pk=message.pk).update(status=status, error=error[:500], updated_at=timezone.now())


def retry_pending():
    """Retries safe cases only. 'Unknown' ones need a person to decide."""
    ids = list(Message.objects.filter(
        status__in=["queued", "not_configured", "failed"], attempts__lt=MAX_ATTEMPTS,
        appointment__date__gte=timezone.localdate(),
    ).order_by("pk").values_list("pk", flat=True))
    for pk in ids:
        deliver(pk)
    return len(ids)
