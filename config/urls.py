"""Web addresses of the project."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from integrations.views import whatsapp_webhook

urlpatterns = [
    path("admin/", admin.site.urls),
    path("webhooks/whatsapp/", whatsapp_webhook, name="whatsapp_webhook"),
    path("book/", include("appointments.urls")),
    path("", include("doctors.urls")),
    path("", include("dashboard.urls")),
]

# Shows uploaded photos while developing (works only when DEBUG=True)
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
