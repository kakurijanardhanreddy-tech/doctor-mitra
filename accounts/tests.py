from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .models import User

PASSWORD = "Str0ng-Test-Pass!"


class UserModelTests(TestCase):
    def test_new_user_is_patient_with_hashed_password(self):
        user = User.objects.create_user("Ravi@Example.com", PASSWORD, full_name="Ravi Kumar")
        self.assertEqual(user.email, "ravi@example.com")
        self.assertEqual(user.role, User.Role.PATIENT)
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.is_staff)

    def test_superuser_is_administrator(self):
        admin = User.objects.create_superuser("admin@example.com", PASSWORD, full_name="Admin")
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.is_staff and admin.is_superuser)

    def test_same_email_cannot_register_twice(self):
        User.objects.create_user("a@example.com", PASSWORD, full_name="A")
        with self.assertRaises(IntegrityError):
            User.objects.create_user("A@EXAMPLE.COM", PASSWORD, full_name="B")

    def test_email_is_required(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("", PASSWORD, full_name="No Email")


class AdminAccessTests(TestCase):
    def test_admin_can_log_in_with_capital_letters_in_email(self):
        User.objects.create_superuser("admin@example.com", PASSWORD, full_name="Admin")
        self.assertTrue(self.client.login(username="Admin@Example.com", password=PASSWORD))
        self.assertEqual(self.client.get(reverse("admin:accounts_user_changelist")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:accounts_user_add")).status_code, 200)

    def test_patient_cannot_open_admin(self):
        user = User.objects.create_user("p@example.com", PASSWORD, full_name="P")
        self.client.force_login(user)
        response = self.client.get(reverse("admin:accounts_user_changelist"))
        self.assertEqual(response.status_code, 302)
