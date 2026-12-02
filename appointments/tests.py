import hashlib
import hmac
import io
import json
import urllib.error
from datetime import time, timedelta
from unittest import mock

from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from doctors.models import DoctorProfile, Specialization
from notifications.models import WhatsAppNotification
from notifications.services import deliver, retry_pending

from .models import Appointment

CONFIG = {"enabled": True, "token": "test-token", "phone_number_id": "111", "template": "appointment_update",
          "language": "en", "api_version": "v26.0", "app_secret": "app-secret", "verify_token": "verify-me"}
META = "integrations.whatsapp.urllib.request.urlopen"


def meta_ok(message_id="wamid.1"):
    return lambda *a, **k: io.BytesIO(json.dumps({"messages": [{"id": message_id}]}).encode())


def meta_error(code=400):
    def fail(*args, **kwargs):
        body = io.BytesIO(b'{"error": {"code": 132001, "message": "Template not found"}}')
        raise urllib.error.HTTPError("url", code, "bad", {}, body)
    return fail


@override_settings(WHATSAPP=CONFIG)
class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.department = Specialization.objects.get(slug="cardiology")
        self.day = timezone.localdate() + timedelta(days=3)

    def data(self, **changes):
        data = {"email": "ravi@example.com", "full_name": "Ravi Kumar", "phone": "98765 43210", "department": self.department.pk,
                "mode": "in_person", "date": self.day.isoformat(), "time": "10:30",
                "reason": "Private chest pain note", "whatsapp_opt_in": "on"}
        data.update(changes)
        return {k: v for k, v in data.items() if v is not None}

    def book(self, **changes):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("appointments:book"), self.data(**changes))


class BookingTests(Base):
    def test_booking_is_saved_and_message_sent_to_whatsapp_number(self):
        with mock.patch(META, side_effect=meta_ok()) as meta:
            response = self.book(whatsapp_number="9123456780")
        self.assertRedirects(response, reverse("appointments:done"))
        appointment = Appointment.objects.get()
        self.assertEqual(appointment.status, "pending")
        self.assertEqual(appointment.phone, "+919876543210")
        request = meta.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(request.full_url, "https://graph.facebook.com/v26.0/111/messages")
        self.assertEqual(body["to"], "919123456780")
        values = [p["text"] for p in body["template"]["components"][0]["parameters"]]
        self.assertEqual(len(values), 8)
        for expected in ("Ravi Kumar", appointment.reference, "Cardiology", "10:30 AM"):
            self.assertIn(expected, values)
        self.assertNotIn("chest", request.data.decode())
        message = WhatsAppNotification.objects.get()
        self.assertEqual((message.status, message.message_id), ("accepted", "wamid.1"))

    def test_no_consent_means_no_message(self):
        with mock.patch(META) as meta:
            self.book(whatsapp_opt_in=None)
        self.assertEqual(Appointment.objects.count(), 1)
        meta.assert_not_called()
        self.assertEqual(WhatsAppNotification.objects.count(), 0)

    @override_settings(WHATSAPP={**CONFIG, "enabled": False})
    def test_not_set_up_never_claims_sent(self):
        with mock.patch(META) as meta:
            self.book()
        meta.assert_not_called()
        self.assertEqual(WhatsAppNotification.objects.get().status, "not_configured")

    def test_failure_keeps_booking_and_retry_works(self):
        with mock.patch(META, side_effect=meta_error()):
            self.book()
        message = WhatsAppNotification.objects.get()
        self.assertEqual(Appointment.objects.count(), 1)
        self.assertEqual(message.status, "failed")
        self.assertIn("Template not found", message.error)
        with mock.patch(META, side_effect=meta_ok()) as meta:
            retry_pending()
            retry_pending()
            deliver(message.pk)
        self.assertEqual(meta.call_count, 1)

    def test_timeout_is_not_resent_automatically(self):
        with mock.patch(META, side_effect=TimeoutError):
            self.book()
        self.assertEqual(WhatsAppNotification.objects.get().status, "unknown")
        with mock.patch(META) as meta:
            retry_pending()
        meta.assert_not_called()

    def test_same_request_twice_is_saved_once(self):
        with mock.patch(META, side_effect=meta_ok()):
            self.book()
            response = self.book()
        self.assertContains(response, "already exists")
        self.assertEqual(Appointment.objects.count(), 1)

    def test_wrong_input_is_refused(self):
        other = DoctorProfile.objects.create(
            name="Dr. Skin", department=Specialization.objects.get(slug="dermatology"),
            qualification="MBBS", is_verified=True)
        unverified = DoctorProfile.objects.create(name="Dr. New", department=self.department, qualification="MBBS")
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        for changes in ({"phone": "123"}, {"date": yesterday}, {"doctor": other.pk},
                        {"doctor": unverified.pk}, {"website": "spam"}, {"full_name": ""}):
            self.assertEqual(self.book(**changes).status_code, 200, changes)
        self.assertEqual(Appointment.objects.count(), 0)

    def test_too_many_requests_are_stopped(self):
        for number in range(7):
            self.book(time=f"1{number}:00", whatsapp_opt_in=None)
        self.assertEqual(Appointment.objects.count(), 5)

    def test_strangers_cannot_see_confirmation_page(self):
        self.book(whatsapp_opt_in=None)
        self.client.cookies.clear()
        self.assertRedirects(self.client.get(reverse("appointments:done")), reverse("appointments:book"))


class StatusTests(Base):
    def make(self, **changes):
        data = {"full_name": "A", "phone": "+919876543210", "whatsapp_number": "+919876543210",
                "department": self.department, "date": self.day, "time": time(10, 30), "whatsapp_opt_in": True}
        data.update(changes)
        with self.captureOnCommitCallbacks(execute=True):
            return Appointment.objects.create(**data)

    def admin_action(self, name, *items):
        owner = User.objects.filter(role="admin").first() or User.objects.create_superuser(
            "o@example.com", "Str0ng-Test-Pass!", full_name="O")
        self.client.force_login(owner)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("admin:appointments_appointment_changelist"),
                                    {"action": name, "_selected_action": [i.pk for i in items]})

    def test_confirm_reschedule_cancel_send_one_message_each(self):
        with mock.patch(META, side_effect=[io.BytesIO(
                json.dumps({"messages": [{"id": f"w{i}"}]}).encode()) for i in range(4)]) as meta:
            item = self.make()
            self.admin_action("confirm", item)
            self.admin_action("confirm", item)  # second time changes nothing
            item.refresh_from_db()
            with self.captureOnCommitCallbacks(execute=True):
                item.time = time(11, 0)
                item.save()
            with self.captureOnCommitCallbacks(execute=True):
                item.save()
            self.admin_action("cancel", item)
        self.assertEqual(meta.call_count, 4)
        self.assertEqual(list(WhatsAppNotification.objects.order_by("pk").values_list("event", flat=True)),
                         ["received", "confirmed", "rescheduled", "cancelled"])

    def test_reject(self):
        with mock.patch(META, side_effect=meta_error()):
            item = self.make()
            self.admin_action("reject", item)
        self.assertTrue(WhatsAppNotification.objects.filter(event="rejected").exists())

    def test_old_failed_message_is_not_sent_after_newer_one(self):
        with mock.patch(META, side_effect=meta_error()):
            item = self.make()
            self.admin_action("confirm", item)
        with mock.patch(META, side_effect=meta_ok()) as meta:
            retry_pending()
        self.assertEqual(meta.call_count, 1)
        self.assertEqual(WhatsAppNotification.objects.get(event="received").status, "skipped")

    def test_doctor_cannot_have_two_confirmed_at_same_time(self):
        doctor = DoctorProfile.objects.create(
            name="Dr. A", department=self.department, qualification="MBBS", is_verified=True)
        first = self.make(doctor=doctor, whatsapp_opt_in=False)
        second = self.make(doctor=doctor, whatsapp_opt_in=False, whatsapp_number="+919000000000")
        self.admin_action("confirm", first, second)
        self.assertEqual(Appointment.objects.filter(status="confirmed").count(), 1)


class WebhookTests(Base):
    def post(self, value, secret="app-secret"):
        body = json.dumps({"entry": [{"changes": [{"value": value}]}]}).encode()
        signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return self.client.post("/webhooks/whatsapp/", body, content_type="application/json",
                                headers={"X-Hub-Signature-256": signature})

    def test_verification(self):
        query = {"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "42"}
        self.assertEqual(self.client.get("/webhooks/whatsapp/", query).content, b"42")
        query["hub.verify_token"] = "wrong"
        self.assertEqual(self.client.get("/webhooks/whatsapp/", query).status_code, 403)

    def test_delivery_reports_and_wrong_signature(self):
        with mock.patch(META, side_effect=meta_ok()):
            self.book()
        report = lambda status: {"statuses": [{"id": "wamid.1", "status": status}]}
        self.assertEqual(self.post(report("delivered"), secret="attacker").status_code, 403)
        self.assertEqual(WhatsAppNotification.objects.get().status, "accepted")
        self.post(report("delivered"))
        self.post(report("sent"))  # late report must not move backwards
        self.assertEqual(WhatsAppNotification.objects.get().status, "delivered")
        self.post(report("read"))
        self.assertEqual(WhatsAppNotification.objects.get().status, "read")

    def test_stop_reply_withdraws_consent(self):
        with mock.patch(META, side_effect=meta_ok()):
            self.book()
        self.post({"messages": [{"from": "919876543210", "text": {"body": " Stop "}}]})
        self.assertFalse(Appointment.objects.get().whatsapp_opt_in)


class EmailTests(Base):
    def test_booking_and_confirmation_emails(self):
        self.book(whatsapp_opt_in=None)
        item = Appointment.objects.get()
        self.assertEqual(mail.outbox[0].to, ["ravi@example.com"])
        self.assertIn("request received", mail.outbox[0].subject)
        with self.captureOnCommitCallbacks(execute=True):
            item.status = "confirmed"
            item.save()
        with self.captureOnCommitCallbacks(execute=True):
            item.save()
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("Appointment confirmed", mail.outbox[1].subject)
        for text in (item.reference, "Cardiology", "10:30 AM", "Status: Confirmed"):
            self.assertIn(text, mail.outbox[1].body)
        self.assertNotIn("chest", mail.outbox[1].body)

    def test_email_is_required(self):
        self.assertEqual(self.book(email="").status_code, 200)
        self.assertEqual(Appointment.objects.count(), 0)

    def test_email_failure_keeps_booking(self):
        with mock.patch("notifications.emails.send_mail", side_effect=OSError), self.assertLogs("notifications.emails"):
            self.assertEqual(self.book(whatsapp_opt_in=None).status_code, 302)
        self.assertEqual(Appointment.objects.count(), 1)
