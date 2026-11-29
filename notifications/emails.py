"""Emails appointment details to the patient."""
import logging

from django.core.mail import send_mail
from django.db import transaction

from dashboard.models import SiteSettings

logger = logging.getLogger(__name__)

HEADINGS = {
    "received": "Appointment request received",
    "confirmed": "Appointment confirmed",
    "rejected": "Appointment not accepted",
    "cancelled": "Appointment cancelled",
    "rescheduled": "Appointment date or time changed",
}


def queue_email(appointment, event):
    """Prepares the email and sends it after the appointment is saved."""
    if not appointment.email:
        return
    hospital = SiteSettings.load()
    doctor = appointment.doctor.name if appointment.doctor else "To be assigned"
    subject = f"{HEADINGS[event]}: {appointment.reference} - {hospital.name}"
    body = f"""Hello {appointment.full_name},

{HEADINGS[event]}.

Appointment ID: {appointment.reference}
Department: {appointment.department.name}
Doctor: {doctor}
Date: {appointment._date():%d-%m-%Y}
Time: {appointment._time():%I:%M %p}
Mode: {appointment.get_mode_display()}
Status: {appointment.get_status_display()}

For a confirmed hospital visit, please arrive 10 minutes early.

{hospital.name}
{hospital.address}
{hospital.phone}
"""
    recipient = appointment.email
    transaction.on_commit(lambda: _send(subject, body, recipient), robust=True)


def _send(subject, body, recipient):
    try:
        send_mail(subject, body, None, [recipient])
    except Exception:
        # The booking is already saved. The reason is printed in the terminal.
        logger.exception("Appointment email could not be sent")