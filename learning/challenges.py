"""Weekly challenges, monthly exams and leaderboards.

A weekly challenge runs Monday to Sunday and a monthly exam from the 1st to
the end of the month (in the site's time zone), one of each per curriculum.
Each is created on first visit, from approved questions, so there is nothing
to set up by hand; an admin can still edit its questions.
"""
import calendar
import random
from datetime import date, datetime, time, timedelta

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from userauths.models import Profile

from . import achievements, engine
from .models import DailyActivity, Exam, ExamQuestion, LearnerStats, WeeklyChallenge

CHALLENGE_SIZE = 15
CHALLENGE_MINUTES = 20
BOARD_SIZE = 50

WEEKLY, MONTHLY = WeeklyChallenge.Kind.WEEKLY, WeeklyChallenge.Kind.MONTHLY
# questions, minutes, XP for taking part
FORMAT = {WEEKLY: (CHALLENGE_SIZE, CHALLENGE_MINUTES, 25), MONTHLY: (40, 60, 75)}
# trophies for placings, given when it closes: (top ten, top three, winner)
PLACING_TROPHIES = {WEEKLY: ('challenge-top10', 'challenge-podium', 'challenge-win'),
                    MONTHLY: ('monthly-top10', 'monthly-podium', 'monthly-win')}


class ChallengeError(Exception):
    """A request the rules refuse, with a message for the learner."""


def week_start(day=None):
    day = day or timezone.localdate()
    return day - timedelta(days=day.weekday())


def period_start(kind, day=None):
    day = day or timezone.localdate()
    return day.replace(day=1) if kind == MONTHLY else week_start(day)


def period_end(kind, start):
    """The first day after the period."""
    if kind == MONTHLY:
        return start + timedelta(days=calendar.monthrange(start.year, start.month)[1])
    return start + timedelta(days=7)


def closes_at(challenge):
    """The moment it ends: midnight after its last day, local time."""
    return timezone.make_aware(datetime.combine(period_end(challenge.kind, challenge.week_start), time.min))


def is_open(challenge):
    return timezone.now() < closes_at(challenge)


def display_name(profile):
    """What other learners see: the public username, never the real name."""
    return f'@{profile.handle}' if profile.handle else 'A learner'


# ---------------------------------------------------------------- the weekly challenge

def _title(kind, start):
    if kind == MONTHLY:
        return f'{start:%B %Y} exam'
    return f'Week {start.isocalendar()[1]} challenge'


def pick_questions(pool, count):
    """A fair paper: questions spread across topics, easier ones first.
    `pool` is a list of (id, topic_id, difficulty)."""
    by_topic = {}
    for qid, topic_id, difficulty in pool:
        by_topic.setdefault(topic_id, []).append((qid, difficulty))
    for items in by_topic.values():
        random.shuffle(items)
    picked = []
    while len(picked) < count and any(by_topic.values()):
        for items in by_topic.values():
            if items and len(picked) < count:
                picked.append(items.pop())
    picked.sort(key=lambda item: item[1])
    return [qid for qid, _ in picked]


def current(curriculum, kind=WEEKLY, grade=None):
    """This week's challenge (or this month's exam) for a curriculum, created on first use.
    With `grade` (a class code such as "form-3"), a paper an admin set for that class wins
    over the one for everyone. None if there are no questions."""
    if curriculum is None:
        return None
    start = period_start(kind)
    for old in WeeklyChallenge.objects.filter(curriculum=curriculum, kind=kind, finalized=False,
                                              week_start__lt=start):
        finalize(old)
    if grade:
        mine = WeeklyChallenge.objects.filter(curriculum=curriculum, kind=kind, week_start=start,
                                              grade__code=grade).first()
        if mine:
            return mine
    found = WeeklyChallenge.objects.filter(curriculum=curriculum, kind=kind, week_start=start,
                                           grade__isnull=True).first()
    if found:
        return found
    size, minutes, bonus = FORMAT[kind]
    ids = auto_paper(curriculum, kind, size)
    if not ids:
        return None
    try:
        with transaction.atomic():
            return WeeklyChallenge.objects.create(
                curriculum=curriculum, kind=kind, week_start=start, title=_title(kind, start),
                question_ids=ids, time_limit_minutes=minutes, bonus_xp=bonus)
    except IntegrityError:  # someone else created it at the same moment
        return WeeklyChallenge.objects.get(curriculum=curriculum, kind=kind, week_start=start, grade__isnull=True)


def auto_paper(curriculum, kind, size):
    """The paper the app sets by itself when no admin has: the exam builder's balanced settings."""
    from . import exam_builder
    try:
        built = exam_builder.build({'curriculum': curriculum.code, 'count': size,
                                    'subject': engine.COMPETE_SUBJECT, 'avoid_recent_days': 60})
        return built['question_ids']
    except exam_builder.BuildError:
        pool = list(engine.compete_pool(curriculum).values_list('id', 'topic_id', 'difficulty'))
        return pick_questions(pool, size) if pool else []


def attempt_for(profile, challenge):
    return Exam.objects.filter(profile=profile, challenge=challenge).first()


def start(profile, challenge):
    """Begin (or resume) the learner's one attempt."""
    existing = attempt_for(profile, challenge)
    if existing:
        return existing
    if not is_open(challenge):
        raise ChallengeError('This monthly exam has closed. A new one opens on the 1st.' if challenge.kind == MONTHLY
                             else 'This challenge has closed. A new one opens every Monday.')
    ids = [qid for qid in challenge.question_ids if engine.approved().filter(id=qid).exists()]
    if not ids:
        raise ChallengeError('This challenge has no questions yet.')
    try:
        with transaction.atomic():
            exam = Exam.objects.create(
                profile=profile, challenge=challenge,
                kind=Exam.Kind.MONTHLY if challenge.kind == MONTHLY else Exam.Kind.CHALLENGE,
                title=f'{challenge.title} ({challenge.curriculum.short_name})',
                curriculum=challenge.curriculum, time_limit_minutes=challenge.time_limit_minutes,
                config={'challenge': challenge.id}, total=len(ids))
            ExamQuestion.objects.bulk_create(
                [ExamQuestion(exam=exam, question_id=qid, order=i + 1) for i, qid in enumerate(ids)])
    except IntegrityError:
        return attempt_for(profile, challenge)
    return exam


def ranking(challenge):
    """Submitted attempts, best first: highest score, then fastest."""
    done = list(Exam.objects.filter(challenge=challenge, submitted_at__isnull=False)
                .select_related('profile__school_ref'))
    done.sort(key=lambda e: (-e.score, e.duration_seconds or 0, e.submitted_at))
    return done


def board_row(rank, exam, profile):
    p = exam.profile
    return {
        'rank': rank, 'profile_id': p.id, 'name': display_name(p), 'school': p.public_school, 'grade': p.grade,
        'score': exam.score, 'total': exam.total, 'seconds': exam.duration_seconds,
        # other learners see an initial, never a photo
        'picture': p.profile_picture.url if p.profile_picture and p.id == profile.id else None,
        'is_me': p.id == profile.id,
    }


def challenge_board(challenge, profile, limit=BOARD_SIZE):
    ranked = ranking(challenge)
    rows = [board_row(i + 1, e, profile) for i, e in enumerate(ranked[:limit])]
    mine = next((board_row(i + 1, e, profile) for i, e in enumerate(ranked) if e.profile_id == profile.id), None)
    return {'rows': rows, 'me': mine, 'players': len(ranked)}


def finalize(challenge):
    """Once the week is over, give placing trophies (shown next time each winner opens the app)."""
    if challenge.finalized or is_open(challenge):
        return
    top10, podium, win = PLACING_TROPHIES[challenge.kind]
    for rank, exam in enumerate(ranking(challenge)[:10], start=1):
        if exam.score == 0:
            break
        achievements.grant(exam.profile, top10, seen=False)
        if rank <= 3:
            achievements.grant(exam.profile, podium, seen=False)
        if rank == 1:
            achievements.grant(exam.profile, win, seen=False)
    challenge.finalized = True
    challenge.save(update_fields=['finalized'])


def _cover_url(challenge):
    plan = getattr(challenge, 'plan', None) if hasattr(challenge, 'plan') else None
    return plan.cover_image.url if plan and plan.cover_image else None


def payload(challenge, profile):
    """Everything a client needs to show the challenge card."""
    exam = attempt_for(profile, challenge)
    board = challenge_board(challenge, profile, limit=10)
    return {
        'id': challenge.id, 'title': challenge.title, 'curriculum': challenge.curriculum.short_name,
        'kind': challenge.kind, 'kind_label': challenge.get_kind_display(),
        'week_start': challenge.week_start, 'closes_at': closes_at(challenge), 'open': is_open(challenge),
        'question_count': len(challenge.question_ids), 'time_limit_minutes': challenge.time_limit_minutes,
        'bonus_xp': challenge.bonus_xp, 'players': board['players'],
        'grade': challenge.grade.name if challenge.grade_id else '',
        'cover_image': _cover_url(challenge),
        'attempt': None if exam is None else {
            'exam_id': exam.id, 'submitted': exam.submitted_at is not None, 'score': exam.score,
            'total': exam.total, 'seconds': exam.duration_seconds,
        },
        'my_rank': board['me']['rank'] if board['me'] else None,
        'top': board['rows'],
    }


# ---------------------------------------------------------------- XP leaderboards

PERIODS = {'week': 'This week', 'all': 'All time'}
SCOPES = {'all': 'Everyone', 'school': 'My school', 'grade': 'My grade'}


def xp_board(profile, period='week', scope='all', limit=BOARD_SIZE):
    period = period if period in PERIODS else 'week'
    scope = scope if scope in SCOPES else 'all'
    people = Profile.objects.all()
    if scope == 'school':
        people = people.filter(school_ref=profile.school_ref_id) if profile.school_ref_id else people.none()
    elif scope == 'grade':
        people = people.filter(grade=profile.grade)
    if period == 'week':
        totals = (DailyActivity.objects.filter(profile__in=people, date__gte=week_start())
                  .values('profile_id').annotate(points=Sum('xp')).filter(points__gt=0))
        points = {r['profile_id']: r['points'] for r in totals}
    else:
        points = dict(LearnerStats.objects.filter(profile__in=people, xp__gt=0)
                      .values_list('profile_id', 'xp'))
    order = sorted(points.items(), key=lambda kv: (-kv[1], kv[0]))
    shown = dict(Profile.objects.select_related('school_ref').in_bulk([pid for pid, _ in order[:limit]] + [profile.id]))
    streaks = dict(LearnerStats.objects.filter(profile_id__in=shown).values_list('profile_id', 'current_streak'))

    def row(rank, pid, xp):
        p = shown[pid]
        return {
            'rank': rank, 'profile_id': pid, 'name': display_name(p), 'school': p.public_school, 'grade': p.grade,
            'xp': xp, 'streak': streaks.get(pid, 0),
            'picture': p.profile_picture.url if p.profile_picture and pid == profile.id else None,
            'is_me': pid == profile.id,
        }

    rows = [row(i + 1, pid, xp) for i, (pid, xp) in enumerate(order[:limit])]
    mine = next((row(i + 1, pid, xp) for i, (pid, xp) in enumerate(order) if pid == profile.id), None)
    return {'period': period, 'scope': scope, 'rows': rows, 'me': mine, 'players': len(order)}
