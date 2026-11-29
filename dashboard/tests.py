import re
import shutil
import tempfile
from datetime import date
from io import BytesIO

from django.contrib import admin
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import User
from doctors.models import DoctorProfile, Specialization

from .models import (Announcement, Article, ContactMessage, HospitalPhoto, SiteSettings,
                     Subscriber, Testimonial)


class PageTests(TestCase):
    PAGES = [
        ("dashboard:home", [], "Home"), ("dashboard:about", [], "About Us"),
        ("doctors:departments", [], "Departments"), ("doctors:doctors", [], "Doctors"),
        ("dashboard:laboratory", [], "Lab &amp; Diagnostics"), ("dashboard:contact", [], "Contact Us"),
        ("appointments:book", [], "Book an Appointment"),
    ]

    def test_every_menu_tab_opens_and_is_highlighted(self):
        for name, args, label in self.PAGES:
            response = self.client.get(reverse(name, args=args))
            self.assertEqual(response.status_code, 200, name)
            html = response.content.decode()
            menu = html[html.index('id="mainMenu"'):html.index("</nav>")]
            self.assertEqual(menu.count('aria-current="page"'), 1, name)
            current = menu.split('aria-current="page"')[1].split("</a>")[0]
            self.assertIn(label, current, name)

    def test_every_internal_link_works(self):
        department = Specialization.objects.first()
        doctor = DoctorProfile.objects.create(
            name="Dr. Test", department=department, qualification="MBBS", is_verified=True)
        Article.objects.create(title="Tip", slug="tip", body="Text", published_on=date.today())
        seen, waiting = set(), ["/"]
        while waiting:
            url = waiting.pop()
            if url in seen:
                continue
            seen.add(url)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            for link in re.findall(r'href="(/[^"#]*)"', response.content.decode()):
                if not link.startswith(("/static/", "/media/", "/admin/")):
                    waiting.append(link)
        self.assertIn(doctor.get_absolute_url(), seen)
        self.assertIn("/info/privacy/", seen)
        self.assertGreater(len(seen), 25)

    def test_unverified_doctor_is_hidden(self):
        doctor = DoctorProfile.objects.create(
            name="Dr. Hidden", department=Specialization.objects.first(), qualification="MBBS")
        self.assertNotContains(self.client.get(reverse("doctors:doctors")), "Dr. Hidden")
        self.assertEqual(self.client.get(doctor.get_absolute_url()).status_code, 404)

    def test_only_active_announcements_are_shown(self):
        Announcement.objects.create(message="Free health camp on Sunday")
        Announcement.objects.create(message="Old hidden notice", is_active=False)
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, "Free health camp on Sunday")
        self.assertNotContains(response, "Old hidden notice")

    def test_announcement_text_cannot_inject_code(self):
        Announcement.objects.create(message="<script>alert(1)</script>")
        self.assertNotContains(self.client.get("/"), "<script>alert(1)</script>")


class AdminEditingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_superuser("owner@example.com", "Str0ng-Test-Pass!", full_name="Owner")

    def details(self, **changes):
        item = SiteSettings.load()
        data = {f.name: getattr(item, f.name) for f in item._meta.fields if f.name not in ("id", "logo")}
        data["online_consultation"] = "on"
        data.update(changes)
        return data

    def test_owner_changes_details_and_colours(self):
        self.client.force_login(self.owner)
        url = reverse("admin:dashboard_sitesettings_change", args=[1])
        response = self.client.post(url, self.details(
            name="Sunrise Hospital", phone="+91 98765 43210", primary_colour="#7A1F5C"))
        self.assertEqual(response.status_code, 302)
        page = self.client.get("/")
        for text in ("Sunrise Hospital", "+91 98765 43210", "--primary: #7A1F5C"):
            self.assertContains(page, text)

    def test_unreadable_or_unsafe_colour_is_refused(self):
        self.client.force_login(self.owner)
        url = reverse("admin:dashboard_sitesettings_change", args=[1])
        for bad in ("#FFFF99", "red;}</style>"):
            self.assertEqual(self.client.post(url, self.details(primary_colour=bad)).status_code, 200)
        self.assertEqual(SiteSettings.load().primary_colour, "#1B4DB1")

    def test_every_admin_screen_opens(self):
        self.client.force_login(self.owner)
        for model in admin.site._registry:
            base = f"admin:{model._meta.app_label}_{model._meta.model_name}"
            self.assertIn(self.client.get(reverse(base + "_changelist")).status_code, (200, 302), base)
            if admin.site._registry[model].has_add_permission(self.client.get("/admin/").wsgi_request):
                self.assertEqual(self.client.get(reverse(base + "_add")).status_code, 200, base)

    def test_review_needs_permission(self):
        with self.assertRaises(ValidationError):
            Testimonial(patient_name="A", review="Good").full_clean()

    def test_contact_and_subscribe_are_saved(self):
        self.client.post(reverse("dashboard:contact"), {"name": "A", "phone": "9876543210", "message": "Hi"})
        self.assertEqual(ContactMessage.objects.count(), 1)
        response = self.client.post(reverse("dashboard:subscribe"),
                                    {"email": "A@example.com", "next": "https://evil.example/"})
        self.assertEqual(response["Location"], "/")
        self.assertEqual(Subscriber.objects.get().email, "a@example.com")


def make_upload(name="photo.jpg", size=(3000, 2000), with_gps=False):
    buffer = BytesIO()
    picture = Image.new("RGB", size, "teal")
    exif = Image.Exif()
    if with_gps:
        exif[0x010F] = "SecretCamera"
    picture.save(buffer, "JPEG", exif=exif)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


class HospitalPhotoTests(TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=folder)
        override.enable()
        self.addCleanup(shutil.rmtree, folder)
        self.addCleanup(override.disable)

    def add(self, **kwargs):
        data = {"title": "Reception", "image": make_upload()}
        data.update(kwargs)
        return HospitalPhoto.objects.create(**data)

    def test_owner_can_upload_from_admin_panel(self):
        owner = User.objects.create_superuser("owner@example.com", "Str0ng-Test-Pass!", full_name="Owner")
        self.client.force_login(owner)
        response = self.client.post(reverse("admin:dashboard_hospitalphoto_add"), {
            "title": "Front desk", "image": make_upload(), "place": "gallery",
            "is_active": "on", "order": 0,
        })
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(reverse("dashboard:about")), "Front desk")
        self.assertEqual(self.client.get(reverse("admin:dashboard_hospitalphoto_changelist")).status_code, 200)

    def test_patient_cannot_upload(self):
        patient = User.objects.create_user("p@example.com", "Str0ng-Test-Pass!", full_name="P")
        self.client.force_login(patient)
        self.client.post(reverse("admin:dashboard_hospitalphoto_add"), {
            "title": "Bad", "image": make_upload(), "place": "gallery", "order": 0,
        })
        self.assertEqual(HospitalPhoto.objects.count(), 0)

    def test_photo_is_shrunk_and_hidden_data_removed(self):
        photo = self.add(image=make_upload(with_gps=True))
        with Image.open(photo.image.path) as saved:
            self.assertEqual(saved.format, "WEBP")
            self.assertEqual(max(saved.size), 1920)
            self.assertEqual(len(saved.getexif()), 0)

    def test_fake_image_is_rejected(self):
        fake = SimpleUploadedFile("virus.jpg", b"not a picture", content_type="image/jpeg")
        owner = User.objects.create_superuser("owner@example.com", "Str0ng-Test-Pass!", full_name="Owner")
        self.client.force_login(owner)
        response = self.client.post(reverse("admin:dashboard_hospitalphoto_add"), {
            "title": "Fake", "image": fake, "place": "gallery", "order": 0,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(HospitalPhoto.objects.count(), 0)

    def test_too_large_file_is_rejected(self):
        upload = make_upload(size=(10, 10))
        upload.size = 11 * 1024 * 1024
        with self.assertRaises(ValidationError):
            HospitalPhoto(title="Big", image=upload).full_clean()

    def test_hidden_photo_is_not_shown(self):
        self.add(title="Hidden room", is_active=False)
        response = self.client.get(reverse("dashboard:about"))
        self.assertNotContains(response, "Hidden room")
        self.assertNotContains(response, 'id="gallery"')

    def test_each_place_shows_correct_number(self):
        for number in range(4):
            self.add(title=f"Hero {number}", place="hero", order=number)
        self.add(title="About picture", place="about")
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(len(response.context["hero_photos"]), 3)
        self.assertContains(response, "About picture")
        self.assertNotContains(response, "Hero 3")

    def test_old_file_is_removed_on_replace_and_delete(self):
        photo = self.add()
        storage, first = photo.image.storage, photo.image.name
        with self.captureOnCommitCallbacks(execute=True):
            photo.image = make_upload()
            photo.save()
        second = photo.image.name
        self.assertFalse(storage.exists(first))
        self.assertTrue(storage.exists(second))
        with self.captureOnCommitCallbacks(execute=True):
            HospitalPhoto.objects.all().delete()
        self.assertFalse(storage.exists(second))
