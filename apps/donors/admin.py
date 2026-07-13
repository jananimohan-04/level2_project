from django.contrib import admin

from .models import Donation, Donor


class DonationInline(admin.TabularInline):
    model = Donation
    extra = 0


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):
    list_display = ("uqid", "name", "status", "donation_date", "feedback", "rating")
    list_filter = ("status", "feedback", "rating")
    search_fields = ("uqid", "name", "email")
    inlines = [DonationInline]


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ("donor", "amount", "donation_date", "service_date")
    list_filter = ("donation_date",)
