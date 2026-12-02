from django.contrib import admin

from .models import WhatsAppNotification
from .services import deliver


@admin.register(WhatsAppNotification)
class WhatsAppAdmin(admin.ModelAdmin):
    list_display = ("appointment", "event", "recipient", "status", "attempts", "error", "updated_at")
    list_filter = ("status", "event")
    actions = ["send_again"]

    def has_add_permission(self, request):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    @admin.action(description="Send selected messages again", permissions=["change"])
    def send_again(self, request, queryset):
        for message in queryset.order_by("pk"):
            deliver(message.pk)
        self.message_user(request, "Done. Messages already accepted or delivered were not sent twice.")


from .models import SheetSync  # noqa: E402
from .sheets import sync_appointment  # noqa: E402


@admin.register(SheetSync)
class SheetSyncAdmin(admin.ModelAdmin):
    list_display = ("appointment", "status", "synced_at", "error")
    list_filter = ("status",)
    actions = ["send_again"]

    def has_add_permission(self, request):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    @admin.action(description="Save selected appointments to the Google Sheet again", permissions=["change"])
    def send_again(self, request, queryset):
        done = sum(sync_appointment(r.appointment_id) for r in queryset)
        self.message_user(request, f"{done} of {queryset.count()} saved to the Google Sheet.")
