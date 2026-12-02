from django.contrib import admin
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html

from .models import (Announcement, Article, ContactMessage, HospitalPhoto, Page, Service,
                     SiteSettings, Subscriber, Testimonial)

admin.site.site_header = admin.site.site_title = "Hospital Administration"
admin.site.index_title = "Add and change your website details"


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        ("Hospital", {"fields": ("name", "logo", "tagline")}),
        ("Home page top", {"fields": ("hero_title", "hero_highlight", "hero_text")}),
        ("About", {"fields": ("about_title", "about_text")}),
        ("Contact", {"fields": ("address", "map_link", "opening_hours", "phone", "phone_2", "whatsapp_number", "email", "email_2")}),
        ("Social media", {"fields": ("facebook", "instagram", "youtube")}),
        ("Options and colours", {"fields": ("online_consultation", "primary_colour", "accent_colour")}),
    )

    def changelist_view(self, request, extra_context=None):
        SiteSettings.load()
        return redirect(reverse("admin:dashboard_sitesettings_change", args=[1]))

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("message", "is_active", "order", "created_at")
    list_editable = ("is_active", "order")


@admin.register(HospitalPhoto)
class HospitalPhotoAdmin(admin.ModelAdmin):
    list_display = ("preview", "title", "place", "is_active", "order")
    list_display_links = ("preview", "title")
    list_editable = ("place", "is_active", "order")
    list_filter = ("place", "is_active")
    search_fields = ("title",)

    @admin.display(description="Photo")
    def preview(self, photo):
        return format_html(
            '<img src="{}" alt="" style="width:90px;height:60px;object-fit:cover;border-radius:8px">',
            photo.image.url)


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "is_active", "order")
    list_editable = ("is_active", "order")
    list_filter = ("kind",)


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("patient_name", "consent_received", "is_active", "order")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "published_on", "is_active")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "updated_at")

    def get_readonly_fields(self, request, obj=None):
        return ("slug",) if obj else ()


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "email", "handled", "created_at")
    list_editable = ("handled",)
    list_filter = ("handled",)


@admin.register(Subscriber)
class SubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "created_at")
