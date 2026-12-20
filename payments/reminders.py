"""Renewal reminders: emails sent before and after a plan runs out.

Run once a day (`manage.py send_renewal_reminders`, a Cloud Scheduler job in production).
Each kind of reminder goes at most once per payment. Renewing (a newer payment) stops
the reminders for the old one, because only the user's latest plan is looked at.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone

from api.subscriptions import REMIND_DAYS_BEFORE, latest_paid, plan_label
from payments.models import Payment, RenewalReminder

logger = logging.getLogger(__name__)

EXPIRED_REMINDER_DAYS = 7  # the "your plan has ended" email goes within a week of the end

SUBJECTS = {
    RenewalReminder.Kind.ENDING: 'Your StudyArena plan ends in {days} days',
    RenewalReminder.Kind.LAST_DAY: 'Your StudyArena plan ends today',
    RenewalReminder.Kind.EXPIRED: 'Your StudyArena plan has ended. Your progress is saved',
}


def kind_for(days_left):
    if 1 <= days_left <= REMIND_DAYS_BEFORE:
        return RenewalReminder.Kind.ENDING
    if days_left == 0:
        return RenewalReminder.Kind.LAST_DAY
    if -EXPIRED_REMINDER_DAYS <= days_left <= -1:
        return RenewalReminder.Kind.EXPIRED
    return None


def due(today=None):
    """(payment, kind, days_left) for every reminder that should go out today."""
    today = today or timezone.localdate()
    window = (Payment.objects.filter(verified=True, valid_until__range=(
        today - timedelta(days=EXPIRED_REMINDER_DAYS), today + timedelta(days=REMIND_DAYS_BEFORE)))
        .values_list('user_id', flat=True).distinct())
    for user in get_user_model().objects.filter(id__in=window, is_active=True):
        payment = latest_paid(user)
        days_left = (payment.valid_until - today).days
        kind = kind_for(days_left)
        if kind and not RenewalReminder.objects.filter(payment=payment, kind=kind).exists():
            yield payment, kind, days_left


def send(payment, kind, days_left):
    """Email one reminder and record it. Returns True if it was emailed."""
    user = payment.user
    if not user.email or not user.is_active:
        return False
    reminder, created = RenewalReminder.objects.get_or_create(payment=payment, kind=kind)
    if not created:
        return False
    context = {
        'name': user.username or user.email.split('@')[0], 'kind': kind, 'days_left': days_left,
        'days_ago': -days_left, 'plan': plan_label(payment.plan) or 'StudyArena',
        'valid_until': payment.valid_until, 'renew_url': f'{settings.SITE_URL}/plans/',
    }
    try:
        send_mail(
            SUBJECTS[kind].format(days=days_left),
            render_to_string('payments/email/renewal.txt', context),
            settings.DEFAULT_FROM_EMAIL, [user.email],
            html_message=render_to_string('payments/email/renewal.html', context),
        )
    except Exception:  # noqa: BLE001 - a mail outage must not stop the other reminders
        logger.exception('Renewal reminder to %s failed; it will be retried on the next run.', user.email)
        reminder.delete()
        return False
    reminder.emailed = True
    reminder.save(update_fields=['emailed'])
    return True
