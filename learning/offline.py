"""Practice without internet.

pack():  what the phone app keeps so a learner can practise offline.
sync():  the answers it saved meanwhile. They are marked again here, so the app is never trusted,
         and each has its own id, so an answer sent twice counts once.
Exams, challenges and tournaments are timed and ranked, so they always need internet.
"""
import random
from datetime import timedelta

from django.db import IntegrityError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from . import engine, services
from .models import Attempt, Step, TournamentRound, WeeklyChallenge

PER_LEVEL = 30     # questions kept for each level
OLDEST = timedelta(days=30)
MOST = 200         # answers in one request


def _in_competition():
    """Questions in papers that are still open. Their answers must not be on anyone's phone."""
    recent = timezone.localdate() - timedelta(days=31)
    papers = list(WeeklyChallenge.objects.filter(finalized=False, week_start__gte=recent)
                  .values_list('question_ids', flat=True))
    papers += TournamentRound.objects.filter(finalized=False).values_list('question_ids', flat=True)
    return {q for paper in papers for q in paper}


def pack(profile, curriculum):
    """[(topic, steps, {step_id: questions})] for every level the learner's plan opens."""
    skip = _in_competition()
    pool = {}
    # pictures would need internet, so those questions are left for later
    for q in engine.approved().filter(topic__curriculum__code=curriculum, step__isnull=False, diagram='') \
            .select_related('topic'):
        if q.id not in skip:
            pool.setdefault(q.step_id, []).append(q)
    out = []
    for topic in services.topics_with_progress(profile, curriculum):
        if not topic.step_count:
            continue
        steps = services.steps_with_progress(profile, topic)
        questions = {}
        for step in steps:
            step.recent = list(Attempt.objects.filter(profile=profile, step=step).order_by('-created_at')
                               .values_list('is_correct', flat=True)[:step.mastery_questions])
            ready = [] if step.mastery['needs_plan'] else pool.get(step.id, [])
            questions[step.id] = random.sample(ready, min(PER_LEVEL, len(ready)))
        out.append((topic, steps, questions))
    return out


def _when(text):
    now = timezone.now()
    try:
        at = parse_datetime(str(text))
    except ValueError:
        at = None
    if at is None:
        return now
    if timezone.is_naive(at):
        at = timezone.make_aware(at)
    return min(max(at, now - OLDEST), now)  # a phone's clock can be wrong


def sync(profile, answers):
    """Save answers given offline, oldest first. Returns (ids finished with, how many counted, refused)."""
    done, saved, refused = [], 0, []
    answers = sorted((a for a in answers[:MOST] if isinstance(a, dict) and a.get('id')),
                     key=lambda a: _when(a.get('at')))
    for a in answers:
        key = str(a['id'])[:40]
        done.append(a['id'])
        if Attempt.objects.filter(profile=profile, client_id=key).exists():
            continue
        try:
            question = engine.approved().filter(id=int(a.get('question') or 0)).first()
            step = Step.objects.filter(id=int(a.get('step') or 0)).first()
            if question is None or step is None or step.topic_id != question.topic_id:
                raise services.LearningError('This question is no longer used.')
            services.answer(profile, question, step, a.get('selected_index'), str(a.get('answer') or ''),
                            _time(a.get('time_ms')), client_id=key, at=_when(a.get('at')))
            saved += 1
        except services.LearningError as exc:
            refused.append(str(exc))
        except (TypeError, ValueError):
            refused.append('This answer could not be read.')
        except IntegrityError:
            pass  # the same answer arrived twice at the same moment
    return done, saved, sorted(set(refused))


def _time(ms):
    try:
        return min(max(int(ms), 0), 3_600_000)
    except (TypeError, ValueError):
        return None
