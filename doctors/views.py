from django.shortcuts import get_object_or_404, render

from .models import DoctorProfile, Specialization


def department_list(request):
    return render(request, "doctors/departments.html",
                  {"departments": Specialization.objects.filter(is_active=True)})


def department(request, slug):
    item = get_object_or_404(Specialization, slug=slug, is_active=True)
    return render(request, "doctors/department.html",
                  {"department": item, "doctors": DoctorProfile.visible().filter(department=item)})


def doctor_list(request):
    query = request.GET.get("q", "").strip()[:80]
    selected = request.GET.get("department", "")
    doctors = DoctorProfile.visible()
    if query:
        doctors = doctors.filter(name__icontains=query)
    if selected:
        doctors = doctors.filter(department__slug=selected)
    return render(request, "doctors/doctors.html", {
        "doctors": doctors, "query": query, "selected": selected,
        "departments": Specialization.objects.filter(is_active=True),
    })


def doctor(request, pk):
    item = get_object_or_404(DoctorProfile.visible(), pk=pk)
    return render(request, "doctors/doctor.html", {"doctor": item})
