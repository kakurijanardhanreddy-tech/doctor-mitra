from django.db import transaction
from django.shortcuts import redirect, render

from dashboard.ratelimit import too_many
from doctors.models import DoctorProfile, Specialization

from .forms import AppointmentForm
from .models import Appointment


def book(request):
    if request.method == "POST":
        form = AppointmentForm(request.POST)
        if form.is_valid():
            if too_many(request, "book"):
                form.add_error(None, "Too many requests. Please try again later or call us.")
            else:
                appointment = _save_once(form)
                if appointment:
                    request.session["appointment_id"] = appointment.pk
                    return redirect("appointments:done")
                form.add_error(None, "A request for this number, department, date and time already exists.")
    else:
        initial = {}
        department = Specialization.objects.filter(slug=request.GET.get("department", "")).first()
        doctor_id = request.GET.get("doctor", "")
        if doctor_id.isdigit():
            doctor = DoctorProfile.visible().filter(pk=doctor_id).first()
            if doctor:
                initial["doctor"], department = doctor, doctor.department
        if department:
            initial["department"] = department
        form = AppointmentForm(initial=initial)
    return render(request, "appointments/book.html", {"form": form})


@transaction.atomic
def _save_once(form):
    """Saves the request unless the same one exists. The lock stops double clicks."""
    data = form.cleaned_data
    Specialization.objects.select_for_update().get(pk=data["department"].pk)
    duplicate = Appointment.objects.select_for_update().filter(
        whatsapp_number=data["whatsapp_number"], department=data["department"],
        date=data["date"], time=data["time"], status__in=Appointment.ACTIVE)
    if duplicate.exists():
        return None
    return form.save()


def done(request):
    pk = request.session.get("appointment_id")
    appointment = Appointment.objects.filter(pk=pk).first() if pk else None
    if not appointment:
        return redirect("appointments:book")
    notice = appointment.whatsapp_messages.order_by("-id").first()
    return render(request, "appointments/done.html", {"appointment": appointment, "notice": notice})
