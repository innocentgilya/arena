"""The weekly progress email for parents.

Goes out on Sunday for the seven days up to Saturday, with the daily reminder job
(`manage.py send_renewal_reminders`) or alone with `manage.py send_parent_reports`.
A missed Sunday is caught up on Monday or Tuesday. Each account gets one a week.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone

from . import progress

logger = logging.getLogger(__name__)
CATCH_UP_DAYS = 2
QUIET_DAYS = 28  # stop writing when nobody on the account has practised for this long


def sunday(today):
    return today - timedelta(days=(today.weekday() + 1) % 7)


def due(today=None):
    today = today or timezone.localdate()
    day = sunday(today)
    if (today - day).days > CATCH_UP_DAYS:
        return
    users = (get_user_model().objects.filter(weekly_report=True, is_active=True, user_profiles__isnull=False)
             .filter(Q(report_sent_on__isnull=True) | Q(report_sent_on__lt=day)).distinct())
    since = day - timedelta(days=QUIET_DAYS)
    for user in users:
        joined = timezone.localtime(user.date_joined).date()
        active = user.user_profiles.filter(daily_activity__date__gte=since, daily_activity__answered__gt=0).exists()
        if joined < day and (active or joined >= since):
            yield user


def send(user, today=None):
    """Email one report and record it. Returns True if it was emailed."""
    day = sunday(today or timezone.localdate())
    before = user.report_sent_on
    # claim it first, so two runs at once can't both send it
    claimed = (get_user_model().objects.filter(id=user.id, weekly_report=True)
               .filter(Q(report_sent_on__isnull=True) | Q(report_sent_on__lt=day)).update(report_sent_on=day))
    if not user.email or not claimed:
        return False
    end = day - timedelta(days=1)
    children = [progress.report(p, end) for p in user.user_profiles.order_by('id')]
    names = [c['profile'].name.split()[0] for c in children if c['profile'].name.split()]
    who = names[0] if len(names) == 1 else 'Your family'
    context = {'name': user.username, 'children': children, 'start': end - timedelta(days=6), 'end': end,
               'url': f'{settings.SITE_URL}/parents/'}
    try:
        send_mail(f"{who}'s maths this week",
                  render_to_string('learning/email/parent_report.txt', context),
                  settings.DEFAULT_FROM_EMAIL, [user.email],
                  html_message=render_to_string('learning/email/parent_report.html', context))
    except Exception:  # noqa: BLE001 - a mail outage must not stop the other reports
        logger.exception('Parent report %s failed; it will be retried on the next run.', user.id)
        get_user_model().objects.filter(id=user.id).update(report_sent_on=before)
        return False
    return True
