"""Information every page needs (used by the header and footer)."""
from doctors.models import Specialization

from .models import Announcement, SiteSettings


def hospital(request):
    return {
        "hospital": SiteSettings.load(),
        "announcements": Announcement.objects.filter(is_active=True),
        "footer_departments": Specialization.objects.filter(is_active=True),
    }
