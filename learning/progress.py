"""How one learner is doing, in plain numbers, for the parent page and the weekly email."""
from datetime import timedelta

from django.db.models import Max
from django.utils import timezone

from . import access, services
from .models import DailyActivity, Exam, StepProgress


def report(profile, end=None):
    """The seven days up to and including `end` (today unless given), plus where they stand overall."""
    end = end or timezone.localdate()
    start = end - timedelta(days=6)
    rows = {d.date: d for d in DailyActivity.objects.filter(profile=profile, date__range=(start, end))}
    days = [{'label': (start + timedelta(days=i)).strftime('%a'),
             'answered': rows[start + timedelta(days=i)].answered if start + timedelta(days=i) in rows else 0}
            for i in range(7)]
    answered = sum(d['answered'] for d in days)
    correct = sum(d.correct for d in rows.values())
    done = StepProgress.objects.filter(profile=profile, mastered_at__isnull=False).select_related('step__topic')
    passed = [p.step for p in done.order_by('mastered_at')
              if start <= timezone.localtime(p.mastered_at).date() <= end]
    exam = (Exam.objects.filter(profile=profile, kind=Exam.Kind.MONTHLY, submitted_at__isnull=False, total__gt=0)
            .order_by('-submitted_at').first())
    paid = access.is_paid(profile.user)
    return {
        'profile': profile, 'start': start, 'end': end, 'days': days,
        'practised': sum(1 for d in days if d['answered']), 'answered': answered,
        'right': round(100 * correct / answered) if answered else None,
        'passed': passed, 'levels': done.count(),
        'topics': sum(1 for t in services.topics_with_progress(profile) if t.step_count and t.mastered_steps == t.step_count),
        'streak': services.stats_payload(profile)['streak'],
        # the monthly exam's weak topics are part of a paid plan; practice is always counted
        'weak': [t for t in services.weak_topics(profile, limit=3, practice_only=not paid) if t.accuracy < 80],
        'exam': exam, 'exam_pct': round(100 * exam.score / exam.total) if exam else None,
        'last_active': DailyActivity.objects.filter(profile=profile, answered__gt=0).aggregate(d=Max('date'))['d'],
    }
