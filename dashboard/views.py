from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from appointments.forms import AppointmentForm
from doctors.models import DoctorProfile, Specialization

from .forms import ContactForm, SubscribeForm
from .models import Article, HospitalPhoto, Page, Service, Subscriber, Testimonial
from .ratelimit import too_many


def photos(place):
    return HospitalPhoto.objects.filter(is_active=True, place=place)


def home(request):
    return render(request, "dashboard/home.html", {
        "hero_photos": photos("hero")[:3],
        "about_photo": photos("about").first(),
        "departments": Specialization.objects.filter(is_active=True)[:8],
        "doctors": DoctorProfile.visible()[:3],
        "facilities": Service.objects.filter(is_active=True, kind="facility")[:6],
        "testimonials": Testimonial.objects.filter(is_active=True, consent_received=True)[:3],
        "articles": Article.objects.filter(is_active=True)[:3],
        "form": AppointmentForm(),
    })


def about(request):
    return render(request, "dashboard/about.html", {
        "about_photo": photos("about").first(),
        "gallery_photos": photos("gallery"),
        "facilities": Service.objects.filter(is_active=True, kind="facility"),
    })


def laboratory(request):
    return render(request, "dashboard/laboratory.html", {
        "services": Service.objects.filter(is_active=True, kind="lab"),
    })


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if too_many(request, "contact"):
            messages.error(request, "Too many messages. Please try again later or call us.")
        else:
            form.save()
            messages.success(request, "Thank you. Your message has been saved for our staff.")
            return redirect("dashboard:contact")
    return render(request, "dashboard/contact.html", {"form": form})


@require_POST
def subscribe(request):
    form = SubscribeForm(request.POST)
    if too_many(request, "subscribe"):
        messages.error(request, "Too many tries. Please try again later.")
    elif form.is_valid():
        Subscriber.objects.get_or_create(email=form.cleaned_data["email"].lower())
        messages.success(request, "Your email has been added to our list.")
    else:
        messages.error(request, "Please type a correct email address.")
    back = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(back, {request.get_host()}, request.is_secure()):
        back = "/"
    return redirect(back)


def article_list(request):
    return render(request, "dashboard/articles.html", {"articles": Article.objects.filter(is_active=True)})


def article(request, slug):
    item = get_object_or_404(Article, slug=slug, is_active=True)
    return render(request, "dashboard/article.html", {"article": item})


def page(request, slug):
    return render(request, "dashboard/page.html", {"page": get_object_or_404(Page, slug=slug)})
