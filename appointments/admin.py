from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from notifications.models import WhatsAppNotification

from .models import Appointment


class MessageInline(admin.TabularInline):
    model = WhatsAppNotification
    fields = readonly_fields = ("event", "status", "error", "updated_at")
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("reference", "full_name", "phone", "department", "doctor", "date", "time",
                    "status", "whatsapp_status")
    list_filter = ("status", "department", "mode", "date")
    search_fields = ("full_name", "phone", "whatsapp_number", "email")
    readonly_fields = ("opted_in_at", "created_at", "updated_at")
    inlines = [MessageInline]
    actions = ["confirm", "reject", "cancel", "complete"]

    @admin.display(description="WhatsApp")
    def whatsapp_status(self, appointment):
        latest = appointment.whatsapp_messages.order_by("-id").first()
        return latest.get_status_display() if latest else "No consent / no message"

    def _change(self, request, queryset, status, allowed):
        done = 0
        for appointment in queryset:
            if appointment.status not in allowed:
                self.message_user(request, f"{appointment.reference}: not possible from "
                                  f"{appointment.get_status_display()}.", messages.WARNING)
                continue
            appointment.status = status
            try:
                appointment.full_clean()
                appointment.save()
                done += 1
            except ValidationError as error:
                self.message_user(request, f"{appointment.reference}: {' '.join(error.messages)}", messages.ERROR)
        self.message_user(request, f"{done} appointment(s) updated.")

    @admin.action(description="Confirm selected appointments")
    def confirm(self, request, queryset):
        self._change(request, queryset, "confirmed", ["pending"])

    @admin.action(description="Reject selected appointments")
    def reject(self, request, queryset):
        self._change(request, queryset, "rejected", ["pending"])

    @admin.action(description="Cancel selected appointments")
    def cancel(self, request, queryset):
        self._change(request, queryset, "cancelled", ["pending", "confirmed"])

    @admin.action(description="Mark selected as completed")
    def complete(self, request, queryset):
        self._change(request, queryset, "completed", ["confirmed"])
