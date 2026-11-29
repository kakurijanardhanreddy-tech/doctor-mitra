from django.db import models
from django.urls import reverse

from dashboard.images import PHOTO_VALIDATORS, PictureModel, cleanup_on_delete


class Specialization(models.Model):
    """A medical department."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField("Web address name", unique=True, max_length=90)
    summary = models.CharField("Short description", max_length=160)
    description = models.TextField("Full description", blank=True)
    is_active = models.BooleanField("Show on website", default=True)
    order = models.PositiveIntegerField(default=0, help_text="Smaller numbers show first.")

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "department"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("doctors:department", args=[self.slug])


@cleanup_on_delete
class DoctorProfile(PictureModel):
    picture_fields = ("photo",)

    name = models.CharField(max_length=100, help_text="For example: Dr. Full Name")
    department = models.ForeignKey(Specialization, on_delete=models.PROTECT, related_name="doctors")
    photo = models.ImageField(upload_to="doctors/", blank=True, validators=PHOTO_VALIDATORS)
    qualification = models.CharField(max_length=150)
    registration_number = models.CharField("Medical registration number", max_length=60, blank=True)
    experience_years = models.PositiveSmallIntegerField("Years of experience", default=0)
    consultation_fee = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    available_days = models.CharField(max_length=100, blank=True, help_text="For example: Mon, Wed, Fri")
    about = models.TextField(blank=True)
    is_verified = models.BooleanField(
        "Verified by administrator", default=False,
        help_text="Only verified doctors are shown and can receive appointments.")
    is_active = models.BooleanField("Show on website", default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "doctor"
        indexes = [models.Index(fields=["is_verified", "is_active"])]

    def __str__(self):
        return f"{self.name} ({self.department})"

    def get_absolute_url(self):
        return reverse("doctors:doctor", args=[self.pk])

    @classmethod
    def visible(cls):
        return cls.objects.filter(
            is_verified=True, is_active=True, department__is_active=True
        ).select_related("department")
