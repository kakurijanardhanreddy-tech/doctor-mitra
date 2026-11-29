"""Adds starting content. The owner can change all of it in the admin panel."""
from django.conf import settings
from django.db import migrations
from django.utils.text import slugify

DEPARTMENTS = [
    ("Cardiology", "Heart and blood vessel care."), ("Dermatology", "Skin, hair and nail care."),
    ("General Medicine", "Everyday illness and health checks."), ("Neurology", "Brain and nerve care."),
    ("Orthopedics", "Bone and joint care."), ("Pediatrics", "Health care for children."),
    ("Pulmonology", "Lung and breathing care."), ("Nephrology", "Kidney care."),
    ("ENT", "Ear, nose and throat care."), ("Gastroenterology", "Stomach and digestive care."),
    ("Urology", "Urinary system care."), ("Psychiatry", "Mental health support."),
    ("Radiology", "Medical imaging and scans."), ("Anaesthesia", "Anaesthesia and pain management."),
    ("Spine Surgery", "Care for conditions of the spine."), ("Neurosurgery", "Surgery of the brain and nerves."),
]

TERMS = """DRAFT: please ask a legal adviser to check this before the website goes live.

An appointment request sent through this website is not confirmed until our staff confirm it.

Do not use this website for emergencies. Contact emergency services or visit the nearest hospital.

Website information is general and does not replace advice from a doctor."""

PRIVACY = """DRAFT: please ask a legal adviser to check this before the website goes live.

We collect the details you type in our forms, such as your name, phone number, email address, appointment choices and reason for visit. We use them to handle your appointment or message.

If you tick the WhatsApp box, we send your name, appointment ID, department, doctor, date, time and status to Meta's WhatsApp service so the message can reach you. Reply STOP to stop these messages.

Contact the hospital to ask for your details to be corrected or removed."""


def seed(apps, schema_editor):
    Department = apps.get_model("doctors", "Specialization")
    for order, (name, summary) in enumerate(DEPARTMENTS, 1):
        Department.objects.get_or_create(
            slug=slugify(name), defaults={"name": name, "summary": summary, "order": order})
    Page = apps.get_model("dashboard", "Page")
    Page.objects.get_or_create(slug="terms", defaults={"title": "Terms and Conditions", "body": TERMS})
    Page.objects.get_or_create(slug="privacy", defaults={"title": "Privacy Policy", "body": PRIVACY})
    # Start from the details already in .env, if any
    old = getattr(settings, "HOSPITAL", {})
    values = {k: old[k] for k in ("name", "phone", "email", "address") if old.get(k)}
    apps.get_model("dashboard", "SiteSettings").objects.get_or_create(pk=1, defaults=values)


class Migration(migrations.Migration):
    dependencies = [
        ("dashboard", "0003_article_contactmessage_page_service_sitesettings_and_more"),
        ("doctors", "0001_initial"),
    ]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
