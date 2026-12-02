"""Tests for the Google Sheet register, the WhatsApp link, the map link and the favicon."""
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from dashboard.models import SiteSettings
from notifications.models import SheetSync
from notifications.sheets import HEADERS, sync_appointment

from .tests import Base
from .models import Appointment

SHEET = {"GOOGLE_SHEET_ID": "abc", "GOOGLE_CREDENTIALS_FILE": __file__}  # any existing file


class FakeSheet:
    def __init__(self):
        self.rows = [list(HEADERS)]

    def row_values(self, n):
        return self.rows[n - 1]

    def col_values(self, n):
        return [r[0] for r in self.rows]

    def update(self, values, range_name, value_input_option=None):
        assert value_input_option == "RAW"
        if range_name != "A1":
            self.rows[int(range_name[1:]) - 1] = values[0]

    def append_row(self, values, value_input_option=None, table_range=None):
        assert value_input_option == "RAW"
        self.rows.append(values)


@override_settings(**SHEET)
class SheetTests(Base):
    def test_booking_adds_one_row_and_update_changes_same_row(self):
        fake = FakeSheet()
        with mock.patch("notifications.sheets._worksheet", return_value=fake):
            self.book(whatsapp_opt_in=None)
            self.assertEqual(len(fake.rows), 2)
            a = Appointment.objects.get()
            self.assertEqual(fake.rows[1][0], a.reference)
            self.assertEqual(fake.rows[1][3], "+919876543210")
            self.assertEqual(fake.rows[1][11], "Pending")
            with self.captureOnCommitCallbacks(execute=True):
                a.status = "rejected"
                a.save()
            self.assertEqual(len(fake.rows), 2)
            self.assertEqual(fake.rows[1][11], "Rejected")
        self.assertEqual(SheetSync.objects.get().status, "synced")

    def test_reason_is_never_sent(self):
        fake = FakeSheet()
        with mock.patch("notifications.sheets._worksheet", return_value=fake):
            self.book(reason="private medical detail", whatsapp_opt_in=None)
        self.assertNotIn("private medical detail", str(fake.rows))

    def test_sheet_failure_keeps_booking_and_is_recorded(self):
        with mock.patch("notifications.sheets._worksheet", side_effect=OSError("no internet")), \
                self.assertLogs("notifications.sheets"):
            self.assertEqual(self.book(whatsapp_opt_in=None).status_code, 302)
        self.assertEqual(Appointment.objects.count(), 1)
        record = SheetSync.objects.get()
        self.assertEqual(record.status, "failed")
        self.assertIn("no internet", record.error)

    def test_retry_after_failure_works(self):
        with mock.patch("notifications.sheets._worksheet", side_effect=OSError), self.assertLogs("notifications.sheets"):
            self.book(whatsapp_opt_in=None)
        fake = FakeSheet()
        with mock.patch("notifications.sheets._worksheet", return_value=fake):
            self.assertTrue(sync_appointment(Appointment.objects.get().pk))
        self.assertEqual(len(fake.rows), 2)
        self.assertEqual(SheetSync.objects.get().status, "synced")

    @override_settings(GOOGLE_SHEET_ID="")
    def test_not_configured_does_nothing(self):
        with mock.patch("notifications.sheets._worksheet") as ws:
            self.book(whatsapp_opt_in=None)
        ws.assert_not_called()
        self.assertEqual(SheetSync.objects.count(), 0)


class LinkTests(TestCase):
    def test_whatsapp_link_and_maps_url(self):
        s = SiteSettings.load()
        s.whatsapp_number, s.address, s.map_link = "98765 43210", "12 Main Road,\nChennai", ""
        s.save()
        self.assertTrue(s.whatsapp_link.startswith("https://wa.me/919876543210?text=Hello"))
        self.assertIn("query=12+Main+Road%2C+Chennai", s.maps_url)
        s.map_link = "https://maps.app.goo.gl/xyz"
        self.assertEqual(s.maps_url, "https://maps.app.goo.gl/xyz")

    def test_empty_values_show_no_link_and_no_button(self):
        s = SiteSettings.load()
        s.whatsapp_number = s.address = s.map_link = ""
        s.save()
        self.assertEqual((s.whatsapp_link, s.maps_url), ("", ""))
        html = self.client.get(reverse("dashboard:home")).content.decode()
        self.assertNotIn("wa.me", html)
        self.assertNotIn("Get Directions", html)

    def test_home_page_shows_links_favicon_and_side_content(self):
        s = SiteSettings.load()
        s.whatsapp_number, s.address = "919876543210", "12 Main Road"
        s.save()
        html = self.client.get(reverse("dashboard:home")).content.decode()
        for text in ("wa.me/919876543210", "wa-float", "Get Directions", "How it works",
                     "favicon.ico", "apple-touch-icon", "og:image"):
            self.assertIn(text, html)

    def test_favicon_address_redirects(self):
        r = self.client.get("/favicon.ico")
        self.assertEqual(r.status_code, 301)
        self.assertTrue(r["Location"].endswith("img/favicon.ico"))
