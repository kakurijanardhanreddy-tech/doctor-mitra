from django.urls import path

from . import views

app_name = "doctors"

urlpatterns = [
    path("departments/", views.department_list, name="departments"),
    path("departments/<slug:slug>/", views.department, name="department"),
    path("doctors/", views.doctor_list, name="doctors"),
    path("doctors/<int:pk>/", views.doctor, name="doctor"),
]
