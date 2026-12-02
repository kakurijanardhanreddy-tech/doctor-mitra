import re
from datetime import timedelta

from django import forms
from django.conf import settings
from django.utils import timezone

from dashboard.forms import StyledForm
from dashboard.models import SiteSettings
from doctors.models import DoctorProfile, Specialization

from .models import Appointment

MAX_DAYS_AHEAD = 90


def clean_number(value):
    """Turns a phone number into international form, e.g. +919876543210."""
    number = re.sub(r"[\s\-().]", "", value or "")
    code = settings.DEFAULT_COUNTRY_CODE
    if number.startswith("00"):
        number = "+" + number[2:]
    if not number.startswith("+"):
        if code == "91" and re.fullmatch(r"0?[6-9]\d{9}", number):
            number = "+91" + number[-10:]
        elif code == "91" and re.fullmatch(r"91[6-9]\d{9}", number):
            number = "+" + number
    if not re.fullmatch(r"\+[1-9]\d{7,14}", number):
        raise forms.ValidationError("Type a correct mobile number, for example 9876543210 or +919876543210.")
    return number


class AppointmentForm(StyledForm, forms.ModelForm):
    phone = forms.CharField(label="Phone number", max_length=22)
    whatsapp_number = forms.CharField(
        label="WhatsApp number", max_length=22, required=False, help_text="Leave empty if same as phone number.")
    department = forms.ModelChoiceField(
        queryset=Specialization.objects.filter(is_active=True), empty_label="Choose a department")
    doctor = forms.ModelChoiceField(
        queryset=DoctorProfile.objects.none(), required=False, empty_label="Any available doctor")
    whatsapp_opt_in = forms.BooleanField(
        required=False, label="Send my appointment details and updates to my WhatsApp number. "
                              "I can reply STOP to stop these messages.")
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))

    class Meta:
        model = Appointment
        fields = ["full_name", "phone", "whatsapp_number", "email", "department", "doctor",
                  "mode", "date", "time", "reason", "whatsapp_opt_in"]
        labels = {"full_name": "Full name", "date": "Preferred date", "time": "Preferred time",
                  "reason": "Reason for visit (optional)"}
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
            "reason": forms.Textarea(attrs={"rows": 3}),
            "mode": forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        self.fields["doctor"].queryset = DoctorProfile.visible()
        today = timezone.localdate()
        self.fields["date"].widget.attrs.update(
            min=today.isoformat(), max=(today + timedelta(days=MAX_DAYS_AHEAD)).isoformat())
        choices = Appointment.Mode.choices
        if not SiteSettings.load().online_consultation:
            choices = [c for c in choices if c[0] != Appointment.Mode.ONLINE]
        self.fields["mode"].choices = choices

    @property
    def doctor_departments(self):
        return {str(d.pk): d.department_id for d in self.fields["doctor"].queryset}

    def clean_website(self):
        if self.cleaned_data.get("website"):  # hidden trap field that only robots fill
            raise forms.ValidationError("Request could not be accepted.")
        return ""

    def clean_phone(self):
        return clean_number(self.cleaned_data["phone"])

    def clean_whatsapp_number(self):
        value = self.cleaned_data.get("whatsapp_number")
        return clean_number(value) if value else ""

    def clean_date(self):
        date = self.cleaned_data["date"]
        today = timezone.localdate()
        if not today <= date <= today + timedelta(days=MAX_DAYS_AHEAD):
            raise forms.ValidationError(f"Choose a date from today up to {MAX_DAYS_AHEAD} days ahead.")
        return date

    def clean(self):
        data = super().clean()
        data["whatsapp_number"] = data.get("whatsapp_number") or data.get("phone", "")
        doctor, department = data.get("doctor"), data.get("department")
        if doctor and department and doctor.department_id != department.pk:
            self.add_error("doctor", "This doctor belongs to another department.")
        date, time = data.get("date"), data.get("time")
        now = timezone.localtime()
        if date and time and date == now.date() and time <= now.time():
            self.add_error("time", "Choose a later time.")
        return data
