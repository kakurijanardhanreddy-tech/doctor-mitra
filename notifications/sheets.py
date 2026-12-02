"""Writes every appointment as one row in a Google Sheet (the patient register).

MySQL stays the main record. The sheet is a copy for staff to read.
Medical details (the reason for the visit) are never sent to the sheet.
"""
import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

HEADERS = [
    "Appointment ID", "Booked on", "Patient name", "Phone", "WhatsApp", "Email", "Department",
    "Doctor", "Mode", "Date", "Time", "Status", "Last updated",
]


def is_configured():
    import os
    return bool(settings.GOOGLE_SHEET_ID) and os.path.exists(settings.GOOGLE_CREDENTIALS_FILE)


def _worksheet():
    import gspread

    client = gspread.service_account(filename=settings.GOOGLE_CREDENTIALS_FILE)
    client.set_timeout(10)
    book = client.open_by_key(settings.GOOGLE_SHEET_ID)
    try:
        sheet = book.worksheet(settings.GOOGLE_SHEET_TAB)
    except gspread.WorksheetNotFound:
        sheet = book.add_worksheet(settings.GOOGLE_SHEET_TAB, rows=1000, cols=len(HEADERS))
    if sheet.row_values(1) != HEADERS:
        sheet.update(values=[HEADERS], range_name="A1", value_input_option="RAW")
    return sheet


def _row(a):
    local = timezone.localtime
    return [
        a.reference,
        local(a.created_at).strftime("%Y-%m-%d %H:%M"),
        a.full_name,
        a.phone,
        a.whatsapp_number,
        a.email,
        a.department.name,
        a.doctor.name if a.doctor else "To be assigned",
        a.get_mode_display(),
        a.date.strftime("%Y-%m-%d"),
        a.time.strftime("%H:%M"),
        a.get_status_display(),
        local(a.updated_at).strftime("%Y-%m-%d %H:%M"),
    ]


def sync_appointment(pk):
    """Adds the appointment to the sheet, or updates its row. Returns True on success."""
    from appointments.models import Appointment

    from .models import SheetSync

    if not is_configured():
        return False
    appointment = Appointment.objects.select_related("department", "doctor").get(pk=pk)
    record, _ = SheetSync.objects.get_or_create(appointment=appointment)
    try:
        sheet = _worksheet()
        values = _row(appointment)
        ids = sheet.col_values(1)
        if appointment.reference in ids:
            number = ids.index(appointment.reference) + 1
            sheet.update(values=[values], range_name=f"A{number}", value_input_option="RAW")
        else:
            sheet.append_row(values, value_input_option="RAW", table_range="A1")
    except Exception as exc:  # the booking must never fail because of the sheet
        logger.exception("Google Sheet update failed for appointment %s", pk)
        record.status, record.error = SheetSync.Status.FAILED, f"{type(exc).__name__}: {exc}"[:300]
        record.save()
        return False
    record.status, record.error, record.synced_at = SheetSync.Status.SYNCED, "", timezone.now()
    record.save()
    return True


def queue_sheet_sync(appointment):
    """Runs after the appointment is saved in the database."""
    if not is_configured():
        return
    transaction.on_commit(lambda: sync_appointment(appointment.pk), robust=True)
