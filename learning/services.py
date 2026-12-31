"""Learning actions shared by the JSON API (Flutter app) and the web pages.

Each function takes a profile that the caller has already checked belongs to
the signed-in user.
"""
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from . import access, achievements, engine, grades
from .models import Attempt, DailyActivity, Exam, ExamQuestion, Question, StepProgress, Topic

EXAM_MAX_QUESTIONS = 60
EXAM_GRACE = timedelta(minutes=1)
LEVEL_NEEDS_PLAN = 'This level is part of a paid plan. On the website you can also pick one topic to keep free.'


class LearningError(Exception):
    """A request the rules refuse, with a message for the learner."""


class PlanNeeded(LearningError):
    """Refused because it is not part of the Free plan."""


# ---------------------------------------------------------------- stats

# A learner's class, as (curriculum code, grade code), from the class on their profile.
CLASS_OF = {**{f'Form {n}': ('ke-844', f'form-{n}') for n in range(1, 5)},
            **{f'Grade {n}': ('ke-cbc', f'grade-{n}') for n in (7, 8, 9)}}


def stats_payload(profile):
    stats = engine.stats_for(profile)
    today = DailyActivity.objects.filter(profile=profile, date=timezone.localdate()).first()
    streak = stats.current_streak
    if stats.last_active and (timezone.localdate() - stats.last_active).days > (2 if stats.streak_freezes else 1):
        streak = 0  # broken; it resets on the next answer
    return {
        'xp': stats.xp,
        **engine.level_for(stats.xp),
        'streak': streak,
        'longest_streak': stats.longest_streak,
        'streak_freezes': stats.streak_freezes,
        'active_today': stats.last_active == timezone.localdate(),
        'daily_goal': stats.daily_goal,
        'answered_today': today.answered if today else 0,
        'correct_today': today.correct if today else 0,
    }


def set_daily_goal(profile, goal):
    goal = int(goal)
    if not 1 <= goal <= 200:
        raise LearningError('Choose between 1 and 200 questions a day.')
    stats = engine.stats_for(profile)
    stats.daily_goal = goal
    stats.save(update_fields=['daily_goal'])


def continue_ref(profile):
    """The level the learner practised most recently, if any."""
    last = (profile.attempts.filter(step__isnull=False).select_related('step__topic')
            .order_by('-created_at').first())
    if not last:
        return None
    return {
        'topic_id': last.step.topic_id, 'topic': last.step.topic.name,
        'step_id': last.step_id, 'step': last.step.title, 'step_order': last.step.order,
    }


# ---------------------------------------------------------------- browsing

def topics_with_progress(profile, curriculum=None, subject=None, grade=None):
    qs = Topic.objects.select_related('grade', 'subject').annotate(
        step_count=Count('steps', distinct=True),
        question_count=Count('questions', filter=Q(questions__status=Question.Status.APPROVED),
                             distinct=True),
    ).order_by('curriculum__order', 'grade__order', 'order', 'name')
    if curriculum:
        qs = qs.filter(curriculum__code=curriculum)
    if subject:
        qs = qs.filter(subject__slug=subject)
    if grade:
        qs = qs.filter(grade__code=grade)
    mastered = (StepProgress.objects.filter(profile=profile, mastered_at__isnull=False)
                .values('step__topic_id').annotate(n=Count('id')))
    mastered = {m['step__topic_id']: m['n'] for m in mastered}
    topics = list(qs)
    for t in topics:
        t.mastered_steps = mastered.get(t.id, 0)
    return topics


def started_topic_ids(profile):
    """Topics where the learner has answered at least one level question."""
    return set(Attempt.objects.filter(profile=profile, step__isnull=False)
               .values_list('step__topic_id', flat=True).distinct())


def continue_point(profile, subject=None, curriculum=None):
    """Where to carry on: the first unmastered level of the topic practised most recently.
    None when nothing has been practised yet, or that topic is fully mastered."""
    qs = Attempt.objects.filter(profile=profile, step__isnull=False).select_related(
        'step__topic__grade')
    if subject:
        qs = qs.filter(step__topic__subject__slug=subject)
    if curriculum:
        qs = qs.filter(step__topic__curriculum__code=curriculum)
    last = qs.order_by('-created_at').first()
    if last is None:
        return None
    topic = last.step.topic
    mastered = set(StepProgress.objects.filter(profile=profile, mastered_at__isnull=False)
                   .values_list('step_id', flat=True))
    steps = list(topic.steps.order_by('order'))
    nxt = next((s for s in steps if s.id not in mastered), None)
    if nxt is None:
        return None
    status = engine.step_status(profile, nxt, mastered)
    if status['state'] == 'locked':
        return None
    return {'topic': topic, 'step': nxt, 'number': steps.index(nxt) + 1, 'total': len(steps),
            'mastered': sum(1 for s in steps if s.id in mastered),
            'answered': min(status['answered'], status['required']), 'required': status['required']}


def steps_with_progress(profile, topic):
    mastered = set(StepProgress.objects.filter(profile=profile, mastered_at__isnull=False)
                   .values_list('step_id', flat=True))
    # order_by is needed: Django drops Meta.ordering from queries with GROUP BY.
    steps = list(topic.steps.annotate(question_count=Count(
        'questions', filter=Q(questions__status=Question.Status.APPROVED))).order_by('order'))
    allowed = access.Access(profile)
    for s in steps:
        s.mastery = {**engine.step_status(profile, s, mastered), 'needs_plan': not allowed.allows(s, steps[0])}
    return steps


# ---------------------------------------------------------------- practice

def _snapshot(profile):
    s = stats_payload(profile)
    return {'level': s['level'], 'answered_today': s['answered_today'], 'daily_goal': s['daily_goal'],
            'streak': s['streak'], 'active_today': s['active_today']}


def trophy_celebrations(trophies):
    return [{'kind': 'trophy', 'title': f'Trophy unlocked: {t["name"]}', 'message': t['description'],
             'icon': t['icon'], 'tier': t['tier'], 'color': t['color']} for t in trophies]


def celebrations(before, profile, mastered=None, exam=None):
    """Special moments to celebrate with animation and sound, best first.

    Each is {'kind', 'title', 'message', 'icon'}; trophies also carry 'tier' and 'color'."""
    after = _snapshot(profile)
    out = trophy_celebrations(achievements.check(profile))
    if mastered is not None:
        nxt = mastered.topic.steps.filter(order__gt=mastered.order).order_by('order').first()
        then = 'That was the last level of the topic!' if nxt is None else \
            'The next level is unlocked.' if access.Access(profile).allows(nxt) else 'You are ready for the next level.'
        out.append({'kind': 'mastery', 'title': 'Level mastered!',
                    'message': f'{mastered.title}. {then}', 'icon': 'star'})
    if after['level'] > before['level']:
        out.append({'kind': 'level', 'title': f'Level {after["level"]}!',
                    'message': 'You reached a new XP level. Keep climbing.', 'icon': 'crown'})
    if before['answered_today'] < before['daily_goal'] <= after['answered_today']:
        out.append({'kind': 'goal', 'title': 'Daily goal reached!',
                    'message': f'{after["daily_goal"]} questions today. Your streak is safe.', 'icon': 'check-circle'})
    elif not before['active_today'] and after['streak'] > 1:
        out.append({'kind': 'streak', 'title': f'{after["streak"]}-day streak!',
                    'message': 'You studied again today. Keep the fire going.', 'icon': 'flame'})
    if exam is not None and exam.total:
        pct = round(100 * exam.score / exam.total)
        if pct == 100:
            out.append({'kind': 'exam', 'title': 'Perfect score!', 'message': f'{exam.score}/{exam.total} in {exam.title}.',
                        'icon': 'seal-check'})
        elif pct >= 70:
            out.append({'kind': 'exam', 'title': 'Great result!', 'message': f'{exam.score}/{exam.total} ({pct}%).',
                        'icon': 'exam'})
    return out


def answer(profile, question, step=None, selected_index=None, answer_text='', time_ms=None,
           client_id=None, at=None):
    """Mark one practice answer and award XP. Returns a dict of the outcome.

    `client_id` and `at` come with answers from the app: its own id for the answer, and when it was given."""
    if step is not None and engine.step_status(profile, step)['state'] == 'locked':
        raise LearningError('This level is locked.')
    allowed = access.Access(profile)
    # the question's own level counts too, so a paid question can't be opened through a free level
    if not allowed.paid and not all(s and allowed.allows(s) for s in {step or question.step, question.step}):
        raise PlanNeeded(LEVEL_NEEDS_PLAN)
    before = _snapshot(profile)
    correct = engine.is_correct(question, selected_index, answer_text or '')
    with transaction.atomic():
        engine.record_attempt(profile, question, correct, step=step, time_ms=time_ms,
                              client_id=client_id, at=at)
        xp = engine.xp_for(question, correct)
        mastered_now = bool(step) and engine.check_mastery(profile, step)
        if mastered_now:
            xp += step.xp_reward
        engine.award(profile, answered=1, correct=int(correct), xp=xp,
                     day=timezone.localdate(at) if at else None)
    return {
        'correct': correct,
        'xp_gained': xp,
        'mastered_now': mastered_now,
        'progress': engine.step_status(profile, step) if step else None,
        'celebrations': celebrations(before, profile, mastered=step if mastered_now else None),
    }


# ---------------------------------------------------------------- custom exams

def exam_deadline(exam):
    if not exam.time_limit_minutes:
        return None
    return exam.started_at + timedelta(minutes=exam.time_limit_minutes)


def create_exam(profile, topic_ids, count=20, time_limit_minutes=None, difficulty=None, title=None):
    if not access.is_paid(profile.user):
        raise PlanNeeded('Building your own test is part of a paid plan.')
    topic_list = list(Topic.objects.filter(id__in=topic_ids or []))
    if not topic_list:
        raise LearningError('Choose at least one topic.')
    count = max(1, min(int(count or 20), EXAM_MAX_QUESTIONS))
    ids = engine.pick_exam_questions(topic_list, count, difficulty or None)
    if not ids:
        raise LearningError('There are no approved questions in these topics yet.')
    names = ', '.join(t.name for t in topic_list[:2]) + (' +more' if len(topic_list) > 2 else '')
    exam = Exam.objects.create(
        profile=profile, title=title or f'Custom exam: {names}',
        curriculum=topic_list[0].curriculum,
        time_limit_minutes=int(time_limit_minutes) if time_limit_minutes else None,
        config={'topics': [t.id for t in topic_list], 'count': count, 'difficulty': difficulty or None},
        total=len(ids),
    )
    ExamQuestion.objects.bulk_create(
        [ExamQuestion(exam=exam, question_id=qid, order=i + 1) for i, qid in enumerate(ids)])
    return exam


def exam_from_questions(profile, question_ids, title, time_limit_minutes=None):
    """An unranked practice copy of a set paper (e.g. a closed monthly exam)."""
    ids = list(approved_ids(question_ids))
    if not ids:
        raise LearningError('The questions in this paper are no longer available.')
    first = Question.objects.select_related('topic__curriculum').get(id=ids[0])
    exam = Exam.objects.create(
        profile=profile, title=title, curriculum=first.topic.curriculum,
        time_limit_minutes=time_limit_minutes or None,
        config={'practice_of': list(question_ids)}, total=len(ids))
    ExamQuestion.objects.bulk_create(
        [ExamQuestion(exam=exam, question_id=qid, order=i + 1) for i, qid in enumerate(ids)])
    return exam


def approved_ids(question_ids):
    """The ids that are still approved, in the order given."""
    ok = set(Question.objects.filter(id__in=question_ids, status=Question.Status.APPROVED)
             .values_list('id', flat=True))
    return [q for q in question_ids if q in ok]


def weak_topics(profile, curriculum=None, limit=2, min_answers=5, practice_only=False):
    """Topics this learner gets wrong most often (with enough answers to judge)."""
    qs = Attempt.objects.filter(profile=profile)
    if practice_only:
        qs = qs.filter(exam__isnull=True)
    if curriculum:
        qs = qs.filter(question__topic__curriculum__code=curriculum)
    rows = (qs.values('question__topic_id')
            .annotate(n=Count('id'), right=Count('id', filter=Q(is_correct=True)))
            .filter(n__gte=min_answers))
    rows = sorted(rows, key=lambda r: r['right'] / r['n'])[:limit]
    by_id = Topic.objects.select_related('grade').in_bulk([r['question__topic_id'] for r in rows])
    out = []
    for r in rows:
        t = by_id.get(r['question__topic_id'])
        if t:
            t.accuracy = round(100 * r['right'] / r['n'])
            out.append(t)
    return out


def save_exam_answer(exam, order, selected_index=None, answer_text=''):
    if exam.submitted_at:
        raise LearningError('This exam has already been submitted.')
    deadline = exam_deadline(exam)
    if deadline and timezone.now() > deadline + EXAM_GRACE:
        raise LearningError('Time is up. Submit the exam to see your results.')
    item = exam.items.filter(order=order).first()
    if item is None:
        raise LearningError('No such question in this exam.')
    item.selected_index = int(selected_index) if selected_index not in (None, '') else None
    item.answer_text = str(answer_text or '')[:60]
    item.save(update_fields=['selected_index', 'answer_text'])
    return item


def submit_exam(exam):
    """Mark every answer and award XP. Safe to call twice.
    The first time, `exam.celebrations` lists the special moments to celebrate."""
    exam.celebrations = []
    if exam.submitted_at:
        return exam
    before = _snapshot(exam.profile)
    score = xp = 0
    items = list(exam.items.select_related('question'))
    for it in items:
        answered = it.selected_index is not None or it.answer_text
        it.is_correct = bool(answered) and engine.is_correct(it.question, it.selected_index, it.answer_text)
        it.save(update_fields=['is_correct'])
        if answered:
            engine.record_attempt(exam.profile, it.question, it.is_correct, exam=exam)
            xp += engine.xp_for(it.question, it.is_correct)
        score += int(it.is_correct)
    if exam.challenge_id:
        xp += exam.challenge.bonus_xp  # for taking part
    exam.grade = grades.grade_for(score, len(items))
    xp += grades.BONUS.get(exam.grade, 0)  # the better the grade, the more XP
    exam.score, exam.xp_earned, exam.submitted_at = score, xp, timezone.now()
    exam.save(update_fields=['score', 'xp_earned', 'submitted_at', 'grade'])
    answered_count = sum(1 for it in items if it.selected_index is not None or it.answer_text)
    if answered_count or xp:
        engine.award(exam.profile, answered=answered_count, correct=score, xp=xp)
    exam.celebrations = celebrations(before, exam.profile, exam=exam)
    return exam
