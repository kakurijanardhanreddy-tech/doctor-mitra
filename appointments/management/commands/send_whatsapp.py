from django.core.management.base import BaseCommand

from notifications.services import retry_pending


class Command(BaseCommand):
    help = "Sends waiting and failed WhatsApp messages."

    def handle(self, *args, **options):
        tried = retry_pending()
        self.stdout.write(f"Tried to send {tried} message(s). Check results in the admin panel.")
