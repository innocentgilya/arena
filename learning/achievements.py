"""Trophies: what they are, and when a learner earns them.

Each trophy is defined once here. `check(profile)` works out the learner's
numbers, awards any trophy they now qualify for, and returns the new ones so
the app can celebrate. Placings in challenges, monthly exams and tournaments are
awarded by those competitions (see `learning.challenges` and `learning.tournaments`).
"""
from dataclasses import dataclass
from datetime import timedelta

from django.db.models import Count, F, Q

from . import engine, grades
from .models import Attempt, DailyActivity, EarnedAchievement, Exam, StepProgress, Topic


@dataclass(frozen=True)
class Trophy:
    code: str
    name: str
    description: str
    icon: str          # Phosphor icon name, e.g. 'flame'
    tier: str          # bronze, silver, gold, diamond
    group: str         # Practice, Streaks, Mastery, Exams, Challenges, XP
    metric: str = ''   # key in the numbers dict, for progress bars
    target: int = 1


TROPHIES = [
    # practice
    Trophy('first-answer', 'First step', 'Answer your first question.', 'footprints', 'bronze', 'Practice', 'answered', 1),
    Trophy('answers-100', 'Century', 'Answer 100 questions.', 'target', 'bronze', 'Practice', 'answered', 100),
    Trophy('answers-500', 'Question machine', 'Answer 500 questions.', 'gear-six', 'silver', 'Practice', 'answered', 500),
    Trophy('answers-1000', 'Unstoppable', 'Answer 1,000 questions.', 'rocket-launch', 'gold', 'Practice', 'answered', 1000),
    Trophy('row-10', 'Sharpshooter', 'Get 10 questions right in a row.', 'crosshair', 'silver', 'Practice', 'best_run', 10),
    Trophy('row-25', 'Untouchable', 'Get 25 questions right in a row.', 'lightning', 'gold', 'Practice', 'best_run', 25),
    Trophy('goal-7', 'Goal getter', 'Reach your daily goal on 7 days.', 'check-circle', 'bronze', 'Practice', 'goal_days', 7),
    Trophy('goal-30', 'Dedicated', 'Reach your daily goal on 30 days.', 'calendar-check', 'silver', 'Practice', 'goal_days', 30),
    # streaks
    Trophy('streak-3', 'On a roll', 'Keep a 3-day streak.', 'flame', 'bronze', 'Streaks', 'streak', 3),
    Trophy('streak-7', 'Week warrior', 'Keep a 7-day streak.', 'flame', 'silver', 'Streaks', 'streak', 7),
    Trophy('streak-30', 'Unbreakable', 'Keep a 30-day streak.', 'fire', 'gold', 'Streaks', 'streak', 30),
    Trophy('streak-100', 'Legend', 'Keep a 100-day streak.', 'crown', 'diamond', 'Streaks', 'streak', 100),
    # mastery
    Trophy('level-1', 'Level up', 'Master your first level.', 'star', 'bronze', 'Mastery', 'levels', 1),
    Trophy('levels-10', 'Pathfinder', 'Master 10 levels.', 'path', 'silver', 'Mastery', 'levels', 10),
    Trophy('levels-30', 'Trailblazer', 'Master 30 levels.', 'mountains', 'gold', 'Mastery', 'levels', 30),
    Trophy('topic-1', 'Topic master', 'Master every level of a topic.', 'graduation-cap', 'gold', 'Mastery', 'topics', 1),
    # exams
    Trophy('exam-1', 'Exam ready', 'Finish your first exam.', 'exam', 'bronze', 'Exams', 'exams', 1),
    Trophy('exams-10', 'Exam veteran', 'Finish 10 exams.', 'files', 'silver', 'Exams', 'exams', 10),
    Trophy('exam-fast', 'Speed runner', 'Finish an exam of 10+ questions within 30 minutes, scoring 70% or more.', 'timer', 'silver', 'Exams', 'fast_exams', 1),
    Trophy('exam-perfect', 'Flawless', 'Score 100% in an exam of 10+ questions.', 'seal-check', 'gold', 'Exams', 'perfect_exams', 1),
    # grades: exams of 10+ questions get a KCSE-style grade (learning.grades)
    Trophy('grade-c', 'Pass mark', 'Get a C or better in an exam.', 'check-fat', 'bronze', 'Grades', 'grade_c', 1),
    Trophy('grade-b', 'Solid B', 'Get a B or better in an exam.', 'star-half', 'silver', 'Grades', 'grade_b', 1),
    Trophy('grade-b-5', 'Consistent', 'Get a B or better in 5 exams.', 'stack', 'gold', 'Grades', 'grade_b', 5),
    Trophy('grade-a-minus', 'A- achiever', 'Get an A- or better in an exam.', 'star', 'gold', 'Grades', 'grade_am', 1),
    Trophy('grade-a', 'Top grade', 'Get an A in an exam.', 'crown', 'gold', 'Grades', 'grade_a', 1),
    Trophy('grade-a-3', 'Triple A', 'Get an A in 3 exams.', 'diamond', 'diamond', 'Grades', 'grade_a', 3),
    # challenges
    Trophy('challenge-1', 'Challenger', 'Take part in a weekly challenge.', 'sword', 'bronze', 'Challenges', 'challenges', 1),
    Trophy('challenges-5', 'Regular contender', 'Take part in 5 weekly challenges.', 'shield-star', 'silver', 'Challenges', 'challenges', 5),
    Trophy('challenge-top10', 'Top ten', 'Finish in the top 10 of a weekly challenge.', 'ranking', 'silver', 'Challenges', 'top10', 1),
    Trophy('challenge-podium', 'Podium', 'Finish in the top 3 of a weekly challenge.', 'medal', 'gold', 'Challenges', 'podium', 1),
    Trophy('challenge-win', 'Champion', 'Win a weekly challenge.', 'trophy', 'diamond', 'Challenges', 'wins', 1),
    # monthly exams
    Trophy('monthly-1', 'Exam season', 'Sit a monthly exam.', 'calendar-star', 'bronze', 'Monthly exams', 'monthly', 1),
    Trophy('monthly-3', 'Month after month', 'Sit 3 monthly exams.', 'calendar-dots', 'silver', 'Monthly exams', 'monthly', 3),
    Trophy('monthly-top10', 'Top of the month', 'Finish in the top 10 of a monthly exam.', 'ranking', 'silver', 'Monthly exams', 'monthly-top10', 1),
    Trophy('monthly-podium', 'Monthly podium', 'Finish in the top 3 of a monthly exam.', 'medal', 'gold', 'Monthly exams', 'monthly-podium', 1),
    Trophy('monthly-win', 'Monthly champion', 'Come first in a monthly exam.', 'crown-simple', 'diamond', 'Monthly exams', 'monthly-win', 1),
    # tournaments
    Trophy('tournament-join', 'Contender', 'Join a tournament.', 'flag-banner', 'bronze', 'Tournaments', 'tournament-join', 1),
    Trophy('tournament-advance', 'Through!', 'Go through to the next round of a tournament.', 'arrow-fat-lines-up', 'silver', 'Tournaments', 'tournament-advance', 1),
    Trophy('tournament-final', 'Finalist', 'Reach a tournament final.', 'sword', 'gold', 'Tournaments', 'tournament-final', 1),
    Trophy('tournament-podium', 'Tournament podium', 'Finish in the top 3 of a tournament.', 'medal-military', 'gold', 'Tournaments', 'tournament-podium', 1),
    Trophy('tournament-win', 'Tournament champion', 'Win a tournament.', 'trophy', 'diamond', 'Tournaments', 'tournament-win', 1),
    # xp
    Trophy('xp-1000', 'XP 1,000 club', 'Earn 1,000 XP.', 'lightning', 'silver', 'XP', 'xp', 1000),
    Trophy('xp-5000', 'XP 5,000 club', 'Earn 5,000 XP.', 'diamond', 'gold', 'XP', 'xp', 5000),
]
BY_CODE = {t.code: t for t in TROPHIES}
TIERS = {'bronze': '#c2773a', 'silver': '#7b8aa8', 'gold': '#e0a100', 'diamond': '#3b82f6'}

# Given by the competitions themselves (learning.challenges / learning.tournaments), never by check().
PLACINGS = {'challenge-top10', 'challenge-podium', 'challenge-win',
            'monthly-top10', 'monthly-podium', 'monthly-win',
            'tournament-join', 'tournament-advance', 'tournament-final', 'tournament-podium', 'tournament-win'}


def _best_run(profile):
    """Longest run of correct answers among the most recent 2,000."""
    recent = list(Attempt.objects.filter(profile=profile).order_by('-created_at')
                  .values_list('is_correct', flat=True)[:2000])
    best = run = 0
    for ok in reversed(recent):
        run = run + 1 if ok else 0
        best = max(best, run)
    return best


def numbers(profile):
    stats = engine.stats_for(profile)
    mastered = StepProgress.objects.filter(profile=profile, mastered_at__isnull=False)
    mastered_by_topic = dict(mastered.values('step__topic_id').annotate(n=Count('id'))
                             .values_list('step__topic_id', 'n'))
    full_topics = 0
    if mastered_by_topic:
        steps_per_topic = dict(Topic.objects.filter(id__in=mastered_by_topic).annotate(n=Count('steps'))
                               .values_list('id', 'n'))
        full_topics = sum(1 for tid, n in mastered_by_topic.items() if n and n >= steps_per_topic.get(tid, 0))
    done = Exam.objects.filter(profile=profile, submitted_at__isnull=False)
    big = done.filter(total__gte=10)
    graded = list(done.exclude(grade='').values_list('grade', flat=True))
    pts = [grades.POINTS[g] for g in graded if g in grades.POINTS]
    placings = set(EarnedAchievement.objects.filter(profile=profile, code__in=PLACINGS)
                   .values_list('code', flat=True))
    return {
        'answered': Attempt.objects.filter(profile=profile).count(),
        'best_run': _best_run(profile),
        'goal_days': DailyActivity.objects.filter(profile=profile, answered__gte=stats.daily_goal).count(),
        'streak': stats.longest_streak,
        'levels': mastered.count(),
        'topics': full_topics,
        'exams': done.filter(kind=Exam.Kind.CUSTOM).count(),
        'fast_exams': big.filter(score__gte=F('total') * 0.7,
                                 submitted_at__lte=F('started_at') + timedelta(minutes=30)).count(),
        'perfect_exams': big.filter(score=F('total')).count(),
        'challenges': done.filter(kind=Exam.Kind.CHALLENGE).count(),
        'top10': int('challenge-top10' in placings),
        'podium': int('challenge-podium' in placings),
        'wins': int('challenge-win' in placings),
        'monthly': done.filter(kind=Exam.Kind.MONTHLY).count(),
        **{code: 1 for code in placings},
        'xp': stats.xp,
        'grade_c': sum(p >= 6 for p in pts), 'grade_b': sum(p >= 9 for p in pts),
        'grade_am': sum(p >= 11 for p in pts), 'grade_a': sum(p >= 12 for p in pts),
    }


def grade_shelf(profile):
    """How many times the learner has earned each grade, best first, for the trophy cabinet."""
    counts = dict(Exam.objects.filter(profile=profile, submitted_at__isnull=False).exclude(grade='')
                  .values('grade').annotate(n=Count('id')).values_list('grade', 'n'))
    return [{**grades.info(g), 'count': counts.get(g, 0)} for g in grades.LETTERS]


def as_dict(trophy, earned_at=None, value=None):
    return {
        'code': trophy.code, 'name': trophy.name, 'description': trophy.description,
        'icon': trophy.icon, 'tier': trophy.tier, 'color': TIERS[trophy.tier], 'group': trophy.group,
        'earned': earned_at is not None, 'earned_at': earned_at,
        'progress': min(value, trophy.target) if value is not None else None, 'target': trophy.target,
    }


def grant(profile, code, seen=True):
    """Give one trophy. Returns its dict if it is new, else None.
    `seen=False` keeps it for a celebration the next time the learner opens the app."""
    _, created = EarnedAchievement.objects.get_or_create(profile=profile, code=code,
                                                         defaults={'seen': seen})
    return as_dict(BY_CODE[code], earned_at=True) if created else None


def check(profile):
    """Award every trophy the learner now qualifies for; return the new ones."""
    have = set(EarnedAchievement.objects.filter(profile=profile).values_list('code', flat=True))
    todo = [t for t in TROPHIES if t.code not in have and t.code not in PLACINGS]
    if not todo:
        return []
    n = numbers(profile)
    new = []
    for t in todo:
        if n.get(t.metric, 0) >= t.target:
            got = grant(profile, t.code)
            if got:
                new.append(got)
    return new


def catalogue(profile):
    """Every trophy, with whether it is earned and progress towards it."""
    earned = dict(EarnedAchievement.objects.filter(profile=profile).values_list('code', 'earned_at'))
    n = numbers(profile)
    return [as_dict(t, earned.get(t.code), n.get(t.metric, 0)) for t in TROPHIES]


def recent(profile, limit=4):
    rows = EarnedAchievement.objects.filter(profile=profile, code__in=BY_CODE)[:limit]
    return [as_dict(BY_CODE[r.code], r.earned_at) for r in rows]


def pop_unseen(profile):
    """Trophies won while the learner was away (e.g. challenge placings), once."""
    rows = list(EarnedAchievement.objects.filter(profile=profile, seen=False, code__in=BY_CODE))
    if rows:
        EarnedAchievement.objects.filter(id__in=[r.id for r in rows]).update(seen=True)
    return [as_dict(BY_CODE[r.code], r.earned_at) for r in rows]
