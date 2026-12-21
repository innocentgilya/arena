"""Publishing exam plans: a plan becomes the monthly exam (or weekly challenge)
for its period, for everyone on the syllabus or for one class."""
from django.db import transaction
from django.utils import timezone

from . import challenges
from .models import ExamPlan, WeeklyChallenge


class PlanError(Exception):
    """Something the rules refuse, with a message for the admin."""


def period_start(kind, day):
    return challenges.period_start(kind, day)


def state(plan, today=None):
    """draft, scheduled, live or closed."""
    if plan.status == ExamPlan.Status.DRAFT:
        return 'draft'
    today = today or timezone.localdate()
    start = plan.opens_on
    if today < start:
        return 'scheduled'
    return 'live' if today < challenges.period_end(plan.kind, start) else 'closed'


def _slot(plan):
    return WeeklyChallenge.objects.filter(curriculum=plan.curriculum, kind=plan.kind,
                                          week_start=plan.opens_on, grade=plan.grade).first()


@transaction.atomic
def publish(plan, user=None):
    """Make the plan the paper learners sit. An exam nobody has started yet in the same
    slot (such as the one the app built by itself) is replaced; one already sat is not."""
    if not plan.question_ids:
        raise PlanError('The paper has no questions.')
    plan.opens_on = period_start(plan.kind, plan.opens_on)
    if challenges.period_end(plan.kind, plan.opens_on) <= timezone.localdate():
        raise PlanError('That period has already ended. Choose a month (or week) that is still to come.')
    challenge = plan.challenge or _slot(plan)
    if challenge and challenge.attempts.exists():
        n = challenge.attempts.count()
        raise PlanError(f'{n} learner{"s have" if n != 1 else " has"} already started the exam in this slot, '
                        'so it can no longer be replaced. Choose another month or class.')
    other = ExamPlan.objects.filter(challenge=challenge).exclude(id=plan.id).first() if challenge else None
    if other:
        raise PlanError(f'"{other.title}" is already published in this slot. Unpublish it first.')
    fields = {'title': plan.title, 'question_ids': list(plan.question_ids),
              'time_limit_minutes': plan.time_limit_minutes, 'bonus_xp': plan.bonus_xp}
    if challenge:
        for k, v in fields.items():
            setattr(challenge, k, v)
        challenge.week_start, challenge.grade = plan.opens_on, plan.grade
        challenge.save()
    else:
        challenge = WeeklyChallenge.objects.create(curriculum=plan.curriculum, kind=plan.kind,
                                                   week_start=plan.opens_on, grade=plan.grade, **fields)
    plan.challenge = challenge
    plan.status = ExamPlan.Status.PUBLISHED
    plan.published_at = timezone.now()
    plan.save()
    return challenge


@transaction.atomic
def unpublish(plan):
    """Take it back to a draft, while nobody has started it."""
    challenge = plan.challenge
    if challenge and challenge.attempts.exists():
        raise PlanError('Learners have already started this exam, so it stays published.')
    plan.challenge = None
    plan.status = ExamPlan.Status.DRAFT
    plan.published_at = None
    plan.save()
    if challenge:
        challenge.delete()  # the app builds a general one again if the slot is empty
