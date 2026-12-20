from django.contrib import admin

from payments.models import Payment, RenewalReminder, SubscriptionPlan


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ['name', 'price', 'max_profiles', 'duration_days']


class RenewalReminderInline(admin.TabularInline):
    model = RenewalReminder
    extra = 0
    readonly_fields = ['kind', 'sent_at', 'emailed']
    can_delete = False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['reference', 'user', 'plan', 'amount', 'verified', 'channel', 'paid_at', 'valid_until']
    list_filter = ['verified', 'channel', 'plan']
    search_fields = ['reference', 'user__email', 'user__username']
    date_hierarchy = 'created_at'
    inlines = [RenewalReminderInline]


@admin.register(RenewalReminder)
class RenewalReminderAdmin(admin.ModelAdmin):
    list_display = ['payment', 'kind', 'sent_at', 'emailed']
    list_filter = ['kind', 'emailed']
