"""Website content that the hospital owner edits in the admin panel."""
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models

from .images import PHOTO_VALIDATORS, PictureModel, cleanup_on_delete, validate_photo  # noqa: F401

INK = "#101C33"
hex_colour = RegexValidator(r"^#[0-9A-Fa-f]{6}\Z", "Type a colour like #1B4DB1.")


def contrast(first, second):
    def light(colour):
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((light(first), light(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class SiteSettings(PictureModel):
    """One record holding the hospital's main details."""

    picture_fields = ("logo",)

    name = models.CharField("Hospital name", max_length=100, default="CareNest Hospital")
    logo = models.ImageField(upload_to="logo/", blank=True, validators=PHOTO_VALIDATORS)
    tagline = models.CharField(max_length=120, default="Multispeciality care for your whole family")
    hero_title = models.CharField("Main headline", max_length=100, default="Here for your health,")
    hero_highlight = models.CharField("Highlighted words", max_length=60, default="at every step")
    hero_text = models.TextField(
        "Text under headline", default="Choose a speciality, meet the right doctor and visit us with confidence.")
    about_title = models.CharField(max_length=120, default="About Our Hospital")
    about_text = models.TextField(default=(
        "We believe good healthcare starts with listening. We explain health matters in simple words "
        "and treat every person with dignity and care."))
    address = models.TextField(blank=True)
    map_link = models.URLField("Google Maps link", blank=True, max_length=500)
    opening_hours = models.TextField(blank=True, help_text="One line per day or group of days.")
    phone = models.CharField(max_length=30, blank=True)
    whatsapp_number = models.CharField(
        "WhatsApp number for questions", max_length=20, blank=True,
        help_text="Digits only, with country code. Example: 919876543210. Patients tap a button to chat with this number.")
    phone_2 = models.CharField("Second phone", max_length=30, blank=True)
    email = models.EmailField(blank=True)
    email_2 = models.EmailField("Second email", blank=True)
    facebook = models.URLField(blank=True)
    instagram = models.URLField(blank=True)
    youtube = models.URLField(blank=True)
    online_consultation = models.BooleanField("Offer online consultation requests", default=True)
    primary_colour = models.CharField(
        max_length=7, default="#1B4DB1", validators=[hex_colour], help_text="Menus and headings. Use a dark colour.")
    accent_colour = models.CharField(
        max_length=7, default="#F6B23C", validators=[hex_colour], help_text="Buttons. Use a light, bright colour.")

    class Meta:
        verbose_name = verbose_name_plural = "Hospital details"

    @property
    def whatsapp_link(self):
        """Opens a WhatsApp chat with this hospital. Empty if no number is set."""
        from urllib.parse import quote

        from django.conf import settings
        digits = "".join(c for c in self.whatsapp_number if c.isdigit())
        if len(digits) == 10:
            digits = settings.DEFAULT_COUNTRY_CODE + digits
        if len(digits) < 11:
            return ""
        return f"https://wa.me/{digits}?text=" + quote(f"Hello {self.name}, I have a question.")

    @property
    def maps_url(self):
        """Google Maps link: the saved link, or a search made from the address."""
        from urllib.parse import quote_plus
        if self.map_link:
            return self.map_link
        if self.address.strip():
            return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(" ".join(self.address.split()))
        return ""

    def clean(self):
        errors = {}
        for field, other, text in (
            ("primary_colour", "#FFFFFF", "Too light to read on white. Choose a darker colour."),
            ("accent_colour", INK, "Too dark for button text. Choose a lighter colour."),
        ):
            value = getattr(self, field)
            try:
                hex_colour(value)
            except ValidationError:
                continue  # the format error is already reported
            if contrast(value, other) < 4.5:
                errors[field] = text
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]

    def __str__(self):
        return self.name


cleanup_on_delete(SiteSettings)


class Ordered(models.Model):
    is_active = models.BooleanField("Show on website", default=True)
    order = models.PositiveIntegerField(default=0, help_text="Smaller numbers show first.")

    class Meta:
        abstract = True


class Announcement(Ordered):
    message = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "-created_at"]
        indexes = [models.Index(fields=["is_active", "order"])]

    def __str__(self):
        return self.message


@cleanup_on_delete
class HospitalPhoto(PictureModel):
    """A public website picture uploaded by the hospital owner."""

    class Place(models.TextChoices):
        HERO = "hero", "Top of home page (first 3 are shown)"
        ABOUT = "about", "About Us (first 1 is shown)"
        GALLERY = "gallery", "Photo gallery (all are shown)"

    image = models.ImageField(
        upload_to="hospital_photos/", validators=PHOTO_VALIDATORS,
        help_text="JPG, PNG or WebP, up to 10 MB. Upload only photos you have permission "
                  "to publish. Get written consent before showing any patient.")
    title = models.CharField(max_length=100, help_text="Short description, e.g. Reception area.")
    place = models.CharField("Where to show", max_length=10, choices=Place.choices, default=Place.GALLERY)
    is_active = models.BooleanField("Show on website", default=True)
    order = models.PositiveIntegerField(default=0, help_text="Smaller numbers show first.")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "-uploaded_at"]
        indexes = [models.Index(fields=["is_active", "place", "order"])]

    def __str__(self):
        return self.title


class Service(Ordered):
    class Kind(models.TextChoices):
        LAB = "lab", "Lab & Diagnostics"
        FACILITY = "facility", "Hospital facility"

    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.LAB)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "lab service or facility"
        verbose_name_plural = "lab services and facilities"

    def __str__(self):
        return self.name


class Testimonial(Ordered):
    patient_name = models.CharField(max_length=100)
    review = models.TextField(help_text="Use the patient's own words only.")
    consent_received = models.BooleanField("Patient gave permission to publish", default=False)
    date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["order", "-date"]
        verbose_name = "patient review"

    def clean(self):
        if self.is_active and not self.consent_received:
            raise ValidationError({"consent_received": "Permission is needed before showing a review."})

    def __str__(self):
        return self.patient_name


@cleanup_on_delete
class Article(PictureModel):
    title = models.CharField(max_length=150)
    slug = models.SlugField("Web address name", unique=True, max_length=160)
    category = models.CharField(max_length=50, default="News")
    image = models.ImageField(upload_to="articles/", blank=True, validators=PHOTO_VALIDATORS)
    body = models.TextField()
    published_on = models.DateField()
    is_active = models.BooleanField("Show on website", default=True)

    class Meta:
        ordering = ["-published_on", "-id"]

    def __str__(self):
        return self.title


class Page(models.Model):
    """Text pages such as Privacy Policy. The two seeded web address names must stay."""

    slug = models.SlugField("Web address name", unique=True)
    title = models.CharField(max_length=120)
    body = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    message = models.TextField(max_length=1000)
    handled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.phone})"


class Subscriber(models.Model):
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email