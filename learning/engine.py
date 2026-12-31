"""Game rules: marking, XP, streaks, mastery, and picking questions.

Kept apart from the views so the rules are easy to read, test and tune.
"""
import random
from datetime import timedelta
from fractions import Fraction

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Attempt, DailyActivity, LearnerStats, Question, Step, StepProgress

XP_WRONG = 2  # effort still counts


def xp_for(question, correct):
    return 10 + 2 * (question.difficulty - 1) if correct else XP_WRONG


def level_for(xp):
    """Level n needs 50*n*(n+1)/2 XP in total: 50, 150, 300, 500, ..."""
    level, need = 1, 50
    while xp >= need:
        level += 1
        need += 50 * level
    previous = need - 50 * level
    return {'level': level, 'level_start_xp': previous, 'next_level_xp': need}


# ---------------------------------------------------------------- marking

def _number(text):
    text = str(text).strip().replace(' ', '').replace(',', '')
    if not text:
        raise ValueError('empty')
    return float(Fraction(text))


def is_correct(question, selected_index=None, answer_text=''):
    if question.kind == Question.Kind.MCQ:
        return selected_index is not None and int(selected_index) == question.correct_index
    try:
        return abs(_number(answer_text) - _number(question.answer)) <= max(question.tolerance, 1e-9)
    except (ValueError, ZeroDivisionError):
        return str(answer_text).strip().lower() == question.answer.strip().lower()


# ---------------------------------------------------------------- streaks and XP

def stats_for(profile):
    stats, _ = LearnerStats.objects.get_or_create(profile=profile)
    return stats


def _touch_streak(stats, today):
    if stats.last_active and stats.last_active >= today:  # later: an answer saved offline on an earlier day
        return
    gap = (today - stats.last_active).days if stats.last_active else None
    if gap == 1:
        stats.current_streak += 1
    elif gap == 2 and stats.streak_freezes > 0:
        stats.streak_freezes -= 1  # a freeze covers the missed day
        stats.current_streak += 1
    else:
        stats.current_streak = 1
    stats.longest_streak = max(stats.longest_streak, stats.current_streak)
    stats.last_active = today


def award(profile, answered, correct, xp, day=None):
    """Record activity for today, or for the day an offline answer was given; returns the LearnerStats."""
    today = day or timezone.localdate()
    with transaction.atomic():
        stats = LearnerStats.objects.select_for_update().get_or_create(profile=profile)[0]
        day, _ = DailyActivity.objects.get_or_create(profile=profile, date=today)
        reached_goal_before = day.answered >= stats.daily_goal
        day.answered += answered
        day.correct += correct
        day.xp += xp
        day.save()
        _touch_streak(stats, today)
        stats.xp += xp
        # Earn a streak freeze (max 2) on each day the goal is first reached, every 7-day streak.
        if (not reached_goal_before and day.answered >= stats.daily_goal
                and stats.current_streak % 7 == 0 and stats.streak_freezes < 2):
            stats.streak_freezes += 1
        stats.save()
    return stats


# ---------------------------------------------------------------- mastery

def step_status(profile, step, mastered_ids=None):
    """Progress on one level: locked / open / mastered, plus mastery numbers."""
    if mastered_ids is None:
        mastered_ids = set(StepProgress.objects.filter(profile=profile, mastered_at__isnull=False)
                           .values_list('step_id', flat=True))
    recent = list(Attempt.objects.filter(profile=profile, step=step)
                  .order_by('-created_at').values_list('is_correct', flat=True)[:step.mastery_questions])
    done = len(recent)
    accuracy = round(100 * sum(recent) / done) if done else 0
    if step.id in mastered_ids:
        state = 'mastered'
    else:
        previous = step.topic.steps.filter(order__lt=step.order).order_by('-order').first()
        state = 'open' if previous is None or previous.id in mastered_ids else 'locked'
    return {
        'state': state,
        'answered': done,
        'required': step.mastery_questions,
        'accuracy': accuracy,
        'target_accuracy': step.mastery_accuracy,
    }


def check_mastery(profile, step):
    """Mark the level mastered once the recent window is full and accurate enough.
    Returns True only the first time it is mastered."""
    status = step_status(profile, step)
    if status['state'] == 'mastered':
        return False
    if status['answered'] >= step.mastery_questions and status['accuracy'] >= step.mastery_accuracy:
        StepProgress.objects.update_or_create(profile=profile, step=step,
                                              defaults={'mastered_at': timezone.now()})
        return True
    return False


# ---------------------------------------------------------------- picking questions

def approved():
    return Question.objects.filter(status=Question.Status.APPROVED)


# Weekly challenges, monthly exams and tournaments are maths papers for now.
COMPETE_SUBJECT = 'mathematics'


def compete_pool(curriculum):
    """Approved questions that competitions may use for a curriculum."""
    return approved().filter(topic__curriculum=curriculum, topic__subject__slug=COMPETE_SUBJECT)


def next_question(profile, step):
    """A random approved question for the level, avoiding the ones seen most recently."""
    pool = list(approved().filter(step=step).values_list('id', flat=True))
    if not pool:
        return None
    recent = list(Attempt.objects.filter(profile=profile, step=step)
                  .order_by('-created_at').values_list('question_id', flat=True)[:len(pool) // 2 + 1])
    fresh = [q for q in pool if q not in recent] or pool
    return approved().get(id=random.choice(fresh))


def pick_exam_questions(topics, count, difficulty=None):
    qs = approved().filter(topic__in=topics)
    if difficulty:
        qs = qs.filter(difficulty__in=difficulty)
    ids = list(qs.values_list('id', flat=True))
    random.shuffle(ids)
    return ids[:count]


def record_attempt(profile, question, correct, step=None, exam=None, time_ms=None, client_id=None, at=None):
    attempt = Attempt.objects.create(profile=profile, question=question, step=step, exam=exam,
                                     is_correct=correct, time_ms=time_ms, client_id=client_id)
    if at:
        Attempt.objects.filter(id=attempt.id).update(created_at=at)
    Question.objects.filter(id=question.id).update(
        times_answered=F('times_answered') + 1,
        times_correct=F('times_correct') + (1 if correct else 0))


def week_activity(profile):
    today = timezone.localdate()
    start = today - timedelta(days=6)
    rows = {d.date: d for d in DailyActivity.objects.filter(profile=profile, date__gte=start)}
    out = []
    for i in range(7):
        day = start + timedelta(days=i)
        row = rows.get(day)
        out.append({'date': day.isoformat(), 'answered': row.answered if row else 0,
                    'xp': row.xp if row else 0})
    return out
