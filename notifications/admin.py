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
