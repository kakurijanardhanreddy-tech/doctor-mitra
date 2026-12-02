from django.core.management.base import BaseCommand

from appointments.models import Appointment
from notifications.sheets import is_configured, sync_appointment


class Command(BaseCommand):
    help = "Saves appointments to the Google Sheet. Use --all to save every appointment again."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true")

    def handle(self, *args, **options):
        if not is_configured():
            self.stdout.write("Google Sheet is not set up (check GOOGLE_SHEET_ID and credentials/google.json).")
            return
        qs = Appointment.objects.order_by("pk")
        if not options["all"]:
            qs = qs.exclude(sheet_sync__status="synced")
        done = sum(sync_appointment(pk) for pk in qs.values_list("pk", flat=True))
        self.stdout.write(f"Saved {done} appointment(s) to the Google Sheet.")
