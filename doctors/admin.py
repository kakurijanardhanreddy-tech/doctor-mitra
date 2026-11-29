from django.contrib import admin

from .models import DoctorProfile, Specialization


@admin.register(Specialization)
class SpecializationAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "order")
    list_editable = ("is_active", "order")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(DoctorProfile)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("name", "department", "consultation_fee", "is_verified", "is_active", "order")
    list_editable = ("is_verified", "is_active", "order")
    list_filter = ("department", "is_verified")
    search_fields = ("name", "qualification")
