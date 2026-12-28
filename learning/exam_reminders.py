"""Emails a learner asked for with "Remind me" on the home page: an exam opens, or closes soon.

Sent once a day, together with the plan reminders (`manage.py send_renewal_reminders`), or alone
with `manage.py send_exam_reminders`. Each goes once. Learners who have finished the paper get none.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Exam, ExamReminder

logger = logging.getLogger(__name__)
OPENS, CLOSES = ExamReminder.Moment.OPENS, ExamReminder.Moment.CLOSES
LATE_DAYS = 3  # if the daily job misses a day, "it is open" still goes out this many days later


def due(today=None):
    today = today or timezone.localdate()
    rows = (ExamReminder.objects.select_related('profile__user', 'challenge')
            .filter(emailed=False, remind_on__lte=today, profile__user__is_active=True)
            .filter(Q(moment=CLOSES, event_on__gte=today)
                    | Q(moment=OPENS, event_on__gte=today - timedelta(days=LATE_DAYS))))
    for r in rows:
        done = r.challenge_id and Exam.objects.filter(profile=r.profile, challenge=r.challenge,
                                                      submitted_at__isnull=False).exists()
        if not done:
            yield r


def send(reminder):
    """Email one reminder and record it. Returns True if it was emailed."""
    user = reminder.profile.user
    # claim it first, so two runs at once can't both send it
    if not user.email or not ExamReminder.objects.filter(id=reminder.id, emailed=False).update(emailed=True):
        return False
    opens = reminder.moment == OPENS
    day = f'{reminder.event_on:%A} {reminder.event_on.day} {reminder.event_on:%B}'
    context = {
        'name': reminder.profile.name, 'title': reminder.title,
        'headline': f'{reminder.title} is open' if opens else f'{reminder.title} closes soon',
        'text': 'You can take it now. You get one attempt, so pick a quiet time.' if opens else
                f'The last day to take it is {day}. You get one attempt, so pick a quiet time.',
        'url': f'{settings.SITE_URL}/exams/' + (f'challenge/{reminder.challenge_id}/' if reminder.challenge_id else ''),
    }
    try:
        send_mail(context['headline'], render_to_string('learning/email/exam_reminder.txt', context),
                  settings.DEFAULT_FROM_EMAIL, [user.email],
                  html_message=render_to_string('learning/email/exam_reminder.html', context))
    except Exception:  # noqa: BLE001 - a mail outage must not stop the other reminders
        logger.exception('Exam reminder %s failed; it will be retried on the next run.', reminder.id)
        ExamReminder.objects.filter(id=reminder.id).update(emailed=False)
        return False
    return True
