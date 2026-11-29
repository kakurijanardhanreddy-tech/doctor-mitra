"""Receives delivery reports and STOP replies from Meta."""
import hashlib
import hmac
import json

from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt

from appointments.models import Appointment
from notifications.models import WhatsAppNotification

RANK = {"sending": 0, "unknown": 0, "accepted": 1, "failed": 2, "sent": 2, "delivered": 3, "read": 4}


@csrf_exempt  # Meta cannot send our CSRF token; the signature below proves the sender instead.
def whatsapp_webhook(request):
    config = settings.WHATSAPP
    if request.method == "GET":
        token = config["verify_token"]
        if (token and request.GET.get("hub.mode") == "subscribe"
                and hmac.compare_digest(request.GET.get("hub.verify_token", "").encode(), token.encode())):
            return HttpResponse(request.GET.get("hub.challenge", ""), content_type="text/plain")
        return HttpResponseForbidden()
    if request.method != "POST" or not _signed(request, config["app_secret"]):
        return HttpResponseForbidden()
    try:
        data = json.loads(request.body)
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                for status in value.get("statuses", []):
                    _update_status(status)
                for incoming in value.get("messages", []):
                    _handle_reply(incoming)
    except (ValueError, AttributeError, TypeError, KeyError):
        return HttpResponse(status=400)
    return HttpResponse("OK")


def _signed(request, secret):
    if not secret:
        return False
    expected = "sha256=" + hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(request.headers.get("X-Hub-Signature-256", "").encode(), expected.encode())


def _update_status(status):
    new = status.get("status")
    if new not in RANK or not status.get("id"):
        return
    message = WhatsAppNotification.objects.filter(message_id=status["id"]).first()
    # Reports can arrive out of order, so a status never moves backwards.
    if not message or RANK[new] <= RANK.get(message.status, 0):
        return
    error = ""
    if new == "failed" and status.get("errors"):
        first = status["errors"][0]
        error = f"{first.get('code')}: {first.get('title')}"[:500]
    message.status, message.error = new, error
    message.save(update_fields=["status", "error", "updated_at"])


def _handle_reply(incoming):
    text = (incoming.get("text") or {}).get("body", "").strip().lower()
    if text == "stop" and incoming.get("from"):
        Appointment.objects.filter(whatsapp_number="+" + incoming["from"].lstrip("+")).update(whatsapp_opt_in=False)
