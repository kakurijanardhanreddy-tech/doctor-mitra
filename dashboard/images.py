"""Safe handling of public pictures: size checks, resizing and removal of hidden data."""
import uuid
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import FileExtensionValidator
from django.db import models, transaction
from django.db.models.signals import post_delete
from PIL import Image, ImageOps

MAX_PHOTO_MB = 10
MAX_PHOTO_PIXELS = 50_000_000


def validate_photo(file):
    """Rejects files that are too large. Runs only for newly chosen files."""
    if getattr(file, "_committed", False):
        return
    if file.size > MAX_PHOTO_MB * 1024 * 1024:
        raise ValidationError(f"The photo must be smaller than {MAX_PHOTO_MB} MB.")
    image = getattr(file.file, "image", None)  # set by Django's image check
    if image and image.width * image.height > MAX_PHOTO_PIXELS:
        raise ValidationError("The photo has too many pixels. Please upload a smaller one.")


PHOTO_VALIDATORS = [FileExtensionValidator(["jpg", "jpeg", "png", "webp"]), validate_photo]


class PictureModel(models.Model):
    """Base for tables that hold pictures. List the picture fields in picture_fields."""

    picture_fields = ("image",)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        old = None
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).values(*self.picture_fields).first()
        for name in self.picture_fields:
            field = getattr(self, name)
            if field and not field._committed:
                self._process_picture(field)
        super().save(*args, **kwargs)
        for name in self.picture_fields:
            field = getattr(self, name)
            if old and old[name] and old[name] != field.name:
                storage, old_name = field.storage, old[name]
                transaction.on_commit(lambda s=storage, n=old_name: s.delete(n))

    @staticmethod
    def _process_picture(field):
        """Turns the photo upright, shrinks it and removes hidden data such as GPS location."""
        field.open()
        with Image.open(field) as source:
            picture = ImageOps.exif_transpose(source)
            has_alpha = picture.mode in ("RGBA", "LA") or "transparency" in picture.info
            picture = picture.convert("RGBA" if has_alpha else "RGB")
            picture.thumbnail((1920, 1920))
            output = BytesIO()
            picture.save(output, "WEBP", quality=85, exif=b"")
        field.save(f"{uuid.uuid4().hex}.webp", ContentFile(output.getvalue()), save=False)


def delete_picture_files(sender, instance, **kwargs):
    for name in sender.picture_fields:
        field = getattr(instance, name)
        if field:
            storage, file_name = field.storage, field.name
            transaction.on_commit(lambda s=storage, n=file_name: s.delete(n))


def cleanup_on_delete(model):
    post_delete.connect(delete_picture_files, sender=model)
    return model
