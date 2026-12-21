"""Numbers for the admin dashboard.

Totals and averages only, never a single learner. Any figure that would describe
fewer than MIN_GROUP learners is hidden (None), so nobody can be picked out.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import (Attempt, DailyActivity, Exam, ExamFeedback, GradeLevel, Question, QuestionLike,
                     QuestionReport, Topic, WeeklyChallenge)

MIN_GROUP = 5
PERIODS = {'7': ('Last 7 days', 7), '30': ('Last 30 days', 30), '90': ('Last 90 days', 90), 'all': ('All time', None)}


def _pct(part, whole):
    return round(100 * part / whole) if whole else 0


class Scope:
    """Which learners and topics the dashboard looks at."""

    def __init__(self, period='30', curriculum=None, grade=None):
        self.period = period if period in PERIODS else '30'
        self.label, days = PERIODS[self.period]
        self.today = timezone.localdate()
        self.since = self.today - timedelta(days=days - 1) if days else None
        self.curriculum = curriculum      # Curriculum or None
        self.grade = grade                # GradeLevel or None

    # Profiles store the class as a name ("Form 3", "Grade 8").
    def profiles(self, prefix=''):
        return {f'{prefix}grade': self.grade.name} if self.grade else {}

    def topics(self, prefix=''):
        out = {}
        if self.curriculum:
            out[f'{prefix}curriculum'] = self.curriculum
        if self.grade:
            out[f'{prefix}grade'] = self.grade
        return out

    def after(self, field):
        return {f'{field}__gte': self.since} if self.since else {}


def overview(scope):
    from payments.models import Payment
    activity = DailyActivity.objects.filter(**scope.after('date'), **scope.profiles('profile__'))
    totals = activity.aggregate(answered=Sum('answered'), correct=Sum('correct'))
    exams = Exam.objects.filter(submitted_at__isnull=False, **scope.profiles('profile__'))
    if scope.since:
        exams = exams.filter(submitted_at__date__gte=scope.since)
    users = get_user_model().objects.filter(is_staff=False)
    paid = Payment.objects.filter(verified=True)
    active_paid = paid.filter(valid_until__gte=scope.today)
    in_period = paid.filter(paid_at__date__gte=scope.since) if scope.since else paid
    answered = totals['answered'] or 0
    return {
        'active': activity.values('profile').distinct().count(),
        'answered': answered,
        'accuracy': _pct(totals['correct'] or 0, answered),
        'exams': exams.count(),
        'signups': users.filter(date_joined__date__gte=scope.since).count() if scope.since else users.count(),
        'paying': active_paid.values('user').distinct().count(),
        'revenue': in_period.aggregate(s=Sum('amount'))['s'] or 0,
        'renewals_due': active_paid.filter(valid_until__lte=scope.today + timedelta(days=7)).values('user').distinct().count(),
        'open_reports': QuestionReport.objects.filter(status=QuestionReport.Status.OPEN).count(),
    }


def daily(scope, days=None):
    """Learners active each day (one bar per day), for the activity chart."""
    days = days or min(90, int(scope.period) if scope.period.isdigit() else 90)
    start = scope.today - timedelta(days=days - 1)
    rows = (DailyActivity.objects.filter(date__gte=start, **scope.profiles('profile__'))
            .values('date').annotate(n=Count('profile', distinct=True), answered=Sum('answered')))
    by_day = {r['date']: r for r in rows}
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        r = by_day.get(d, {})
        out.append({'date': d, 'learners': r.get('n', 0), 'answered': r.get('answered', 0)})
    top = max([r['learners'] for r in out] + [1])
    for r in out:
        r['pct'] = round(100 * r['learners'] / top)
    return out, top


SORTS = {'hardest': 'Hardest first', 'liked': 'Most liked', 'busy': 'Most practised', 'reported': 'Most reported'}


def topics(scope, sort='hardest'):
    attempts = Attempt.objects.filter(question__topic__isnull=False, **scope.topics('question__topic__'),
                                      **scope.profiles('profile__'))
    if scope.since:
        attempts = attempts.filter(created_at__date__gte=scope.since)
    stats = {r['question__topic']: r for r in attempts.values('question__topic').annotate(
        learners=Count('profile', distinct=True), answers=Count('id'), correct=Count('id', filter=Q(is_correct=True)))}
    likes = QuestionLike.objects.filter(**scope.topics('question__topic__'))
    if scope.since:
        likes = likes.filter(created_at__date__gte=scope.since)
    likes = dict(likes.values('question__topic').annotate(n=Count('id')).values_list('question__topic', 'n'))
    reports = dict(QuestionReport.objects.filter(status=QuestionReport.Status.OPEN, **scope.topics('question__topic__'))
                   .values('question__topic').annotate(n=Count('id')).values_list('question__topic', 'n'))
    rows = []
    for t in Topic.objects.filter(**scope.topics()).select_related('grade', 'curriculum', 'subject'):
        s = stats.get(t.id)
        if not s and not likes.get(t.id) and not reports.get(t.id):
            continue
        learners = s['learners'] if s else 0
        enough = learners >= MIN_GROUP
        rows.append({
            'topic': t, 'learners': learners if enough else None, 'answers': s['answers'] if s else 0,
            'accuracy': _pct(s['correct'], s['answers']) if s and enough else None,
            'likes': likes.get(t.id, 0), 'reports': reports.get(t.id, 0), 'enough': enough,
        })
    key = {
        'hardest': lambda r: (r['accuracy'] is None, r['accuracy'] if r['accuracy'] is not None else 0),
        'liked': lambda r: -r['likes'],
        'busy': lambda r: -r['answers'],
        'reported': lambda r: -r['reports'],
    }.get(sort, None)
    rows.sort(key=key or (lambda r: 0))
    return rows


def exams(scope, limit=12):
    """Monthly exams and weekly challenges: how many sat them, how they scored, how they felt."""
    qs = WeeklyChallenge.objects.select_related('curriculum', 'grade').order_by('-week_start')
    if scope.curriculum:
        qs = qs.filter(curriculum=scope.curriculum)
    if scope.grade:
        qs = qs.filter(Q(grade=scope.grade) | Q(grade__isnull=True))
    if scope.since:
        qs = qs.filter(week_start__gte=scope.since - timedelta(days=31))
    out = []
    for c in qs[:limit]:
        taken = Exam.objects.filter(challenge=c, **scope.profiles('profile__'))
        done = taken.filter(submitted_at__isnull=False)
        sat = done.count()
        agg = done.aggregate(score=Sum('score'), total=Sum('total'))
        fb = ExamFeedback.objects.filter(exam__in=done)
        feel = dict(fb.exclude(feel='').values('feel').annotate(n=Count('id')).values_list('feel', 'n'))
        votes = sum(feel.values())
        out.append({
            'challenge': c, 'started': taken.count(), 'sat': sat,
            'finish_rate': _pct(sat, taken.count()),
            'average': _pct(agg['score'] or 0, agg['total'] or 0) if sat >= MIN_GROUP else None,
            'likes': fb.filter(liked=True).count(),
            'votes': votes,
            'feel': [(k, label, feel.get(k, 0), _pct(feel.get(k, 0), votes))
                     for k, label in ExamFeedback.Feel.choices] if votes >= MIN_GROUP else None,
        })
    return out


def questions_to_check(scope, limit=8):
    """Questions where most learners go wrong (the marked answer may be wrong), and the most reported."""
    qs = Question.objects.filter(status=Question.Status.APPROVED, times_answered__gte=20, **scope.topics('topic__'))
    low = [q for q in qs.select_related('topic') if q.times_correct / q.times_answered < .25]
    low.sort(key=lambda q: q.times_correct / q.times_answered)
    for q in low:
        q.right = _pct(q.times_correct, q.times_answered)
    reported = (Question.objects.filter(reports__status=QuestionReport.Status.OPEN, **scope.topics('topic__'))
                .annotate(n=Count('reports', filter=Q(reports__status=QuestionReport.Status.OPEN)))
                .select_related('topic').order_by('-n')[:limit])
    liked = (Question.objects.filter(likes__isnull=False, **scope.topics('topic__'))
             .annotate(n=Count('likes')).select_related('topic').order_by('-n')[:limit])
    return {'low': low[:limit], 'reported': list(reported), 'liked': list(liked)}


def grade_for(curriculum, code):
    if not code:
        return None
    qs = GradeLevel.objects.filter(code=code)
    if curriculum:
        qs = qs.filter(curriculum=curriculum)
    return qs.first()
