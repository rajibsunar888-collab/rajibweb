import csv

from django.conf import settings
from django.contrib import admin, messages
from django.core.mail import send_mail
from django.db.models import Sum
from django.http import HttpResponse

from .models import (
    BlogPost, ContactMessage, GalleryImage, PageView, Project, QuoteRequest, Service,
    SiteProfile, Skill, SkillArea, Subscriber, Testimonial,
)

admin.site.site_header = "Rajib Sunar - Portfolio admin"
admin.site.site_title = "Portfolio admin"
admin.site.index_title = "Manage your portfolio"

# Reply text for each service
SERVICE_REPLIES = {
    "Web Design": (
        "Thank you for your interest in my web design services. I have reviewed your request "
        "and would be glad to help you build a modern, responsive website that fits your goals.\n\n"
        "To prepare an accurate proposal, please share:\n"
        "- The purpose of the website and the pages you need\n"
        "- Websites you like (for style reference)\n"
        "- Your logo, brand colours and content, if available"
    ),
    "Software Development": (
        "Thank you for contacting me about software development. I have reviewed your request "
        "and would be happy to discuss how I can build a reliable solution for your needs.\n\n"
        "To prepare a clear estimate, please share:\n"
        "- A short description of the problem the software should solve\n"
        "- The main features you expect\n"
        "- Who will use it (for example staff, students or customers)"
    ),
    "Graphic Design": (
        "Thank you for your graphic design enquiry. I have reviewed your request and would "
        "be pleased to create professional visuals for you.\n\n"
        "To get started, please share:\n"
        "- The type of design you need (poster, banner, social media, brochure, etc.)\n"
        "- Your text, logo and brand colours\n"
        "- Any reference designs you like"
    ),
    "Logo Design": (
        "Thank you for your interest in my logo design service. I have reviewed your request "
        "and would love to help you create a distinctive identity for your brand.\n\n"
        "To get started, please share:\n"
        "- Your business or brand name and what it does\n"
        "- Your preferred style and colours\n"
        "- Examples of logos you admire"
    ),
    "Content Creation": (
        "Thank you for your content creation enquiry. I have reviewed your request and would "
        "be glad to help you produce content that engages your audience.\n\n"
        "To plan the work, please share:\n"
        "- The type of content you need and the platform it is for\n"
        "- Your target audience\n"
        "- Your goals and preferred tone"
    ),
    "Video Editing": (
        "Thank you for your video editing enquiry. I have reviewed your request and would be "
        "happy to deliver a polished final video.\n\n"
        "To get started, please share:\n"
        "- A link to your raw footage or a sample video\n"
        "- The desired length and where it will be published\n"
        "- Any music, style or branding preferences"
    ),
    "Photography": (
        "Thank you for your photography enquiry. I have reviewed your request and would be "
        "delighted to capture your moments or products professionally.\n\n"
        "To confirm the booking details, please share:\n"
        "- The type of shoot and the number of people or items\n"
        "- The preferred date, time and location\n"
        "- Any style or reference images you like"
    ),
}

DEFAULT_REPLY = (
    "Thank you for reaching out. I have received your quote request and I am reviewing "
    "the details.\n\n"
    "To help me prepare a suitable proposal, please reply to this email with a short "
    "description of your project, your expected timeline and your budget."
)


def get_reply_for(service_name):
    """Return the reply that matches the service. 'Other / not sure' gets the default."""
    clean = str(service_name).strip().lower().replace("-", " ").replace("_", " ")

    if not clean or clean.startswith("other") or "not sure" in clean:
        return DEFAULT_REPLY

    for key, text in SERVICE_REPLIES.items():
        k = key.lower()
        if clean == k or k in clean or clean in k:
            return text

    return DEFAULT_REPLY


@admin.register(SiteProfile)
class SiteProfileAdmin(admin.ModelAdmin):
    readonly_fields = ("cv_downloads",)

    def has_add_permission(self, request):
        return not SiteProfile.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "level", "order")
    list_editable = ("level", "order")


@admin.register(SkillArea)
class SkillAreaAdmin(admin.ModelAdmin):
    list_display = ("title", "order")
    list_editable = ("order",)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "featured", "published", "order")
    list_editable = ("featured", "published", "order")
    list_filter = ("category", "featured", "published")
    search_fields = ("title", "description", "tech_tags")


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("title", "accent", "show_on_home", "published", "order")
    list_editable = ("show_on_home", "published", "order")


@admin.register(GalleryImage)
class GalleryImageAdmin(admin.ModelAdmin):
    list_display = ("__str__", "published", "order")
    list_editable = ("published", "order")


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "subject", "created", "is_read", "email_sent")
    list_filter = ("is_read", "email_sent", "created")
    list_editable = ("is_read",)
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("name", "email", "subject", "message", "ip_address", "created", "email_sent")

    def has_add_permission(self, request):
        return False


@admin.register(QuoteRequest)
class QuoteRequestAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "service", "budget", "deadline", "status", "created")
    list_filter = ("status", "budget", "service", "created")
    list_editable = ("status",)
    search_fields = ("name", "email", "details")
    readonly_fields = ("name", "email", "service", "budget", "deadline", "details",
                       "ip_address", "created", "email_sent")

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)

        # Send the email only when status was just changed to "Replied"
        if not (change and "status" in form.changed_data):
            return
        if str(obj.status).lower() != "replied":
            return

        # Get the readable service name (works for text fields, choices and foreign keys)
        raw = obj.service
        if hasattr(obj, "get_service_display"):
            service_name = obj.get_service_display()
        elif isinstance(raw, str):
            service_name = raw
        else:
            service_name = getattr(raw, "title", "") or str(raw)

        reply = get_reply_for(service_name)

        subject = (
            f"Your {service_name} quote request - Rajib Sunar"
            if service_name else "Your quote request - Rajib Sunar"
        )

        first_name = (obj.name or "there").strip().split(" ")[0]
        body = (
            f"Dear {first_name},\n\n"
            f"{reply}\n\n"
            "I will review your reply and get back to you within 24 hours with the next steps "
            "and a quotation.\n\n"
            "Kind regards,\n\n"
            "Rajib Sunar\n"
            " Django Developer & web developer \n"
            
        )

        try:
            send_mail(
                subject=subject,
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[obj.email],
                fail_silently=False,
            )
            self.message_user(request, f"Reply email sent to {obj.email}", messages.SUCCESS)
        except Exception as e:
            self.message_user(request, f"Could not send email to {obj.email}: {e}", messages.ERROR)


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("name", "role", "rating", "approved", "created")
    list_filter = ("approved", "rating")
    list_editable = ("approved",)
    search_fields = ("name", "text")
    actions = ["approve_selected"]

    @admin.action(description="Approve selected reviews")
    def approve_selected(self, request, queryset):
        queryset.update(approved=True)


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ("title", "published", "views", "created")
    list_editable = ("published",)
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "body")
    readonly_fields = ("views",)


@admin.register(Subscriber)
class SubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "active", "created")
    list_filter = ("active",)
    list_editable = ("active",)
    search_fields = ("email",)
    actions = ["export_csv"]

    @admin.action(description="Export selected subscribers as CSV")
    def export_csv(self, request, queryset):
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="subscribers.csv"'
        w = csv.writer(resp)
        w.writerow(["email", "active", "subscribed"])
        for s in queryset:
            w.writerow([s.email, s.active, s.created.isoformat()])
        return resp


@admin.register(PageView)
class PageViewAdmin(admin.ModelAdmin):
    list_display= ("path", "day", "count")
    list_filter = ("day",)
    search_fields = ("path",)
    date_hierarchy = "day"

    def has_add_permission(self, request):
        return False
