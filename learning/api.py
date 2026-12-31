"""REST endpoints for learning paths, practice, stats and custom exams (/api/learn/...).

Every call acts as one of the signed-in user's profiles, passed as `profile`
(query string for GET, body otherwise).
"""

from django.shortcuts import get_object_or_404
from django.views.decorators.gzip import gzip_page
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from userauths.models import Profile

from . import access, achievements, challenges, engine, offline, services, tournaments
from .models import Curriculum, Exam, Question, Step, Topic, Tournament, TournamentRound, WeeklyChallenge
from .services import LearningError, stats_payload


def _profile(request):
    pid = request.query_params.get('profile') if request.method == 'GET' else request.data.get('profile')
    if not pid:
        raise ValidationError({'profile': 'Which profile is studying? Pass "profile".'})
    return get_object_or_404(Profile, id=pid, user=request.user)


def _media(request, field):
    return request.build_absolute_uri(field.url) if field else None


def question_payload(request, q, reveal=False):
    data = {
        'id': q.id,
        'kind': q.kind,
        'difficulty': q.difficulty,
        'stem': q.stem,
        'choices': q.choices if q.kind == Question.Kind.MCQ else [],
        'hint': q.hint,
        'diagram': _media(request, q.diagram),
        'topic': q.topic.name,
        'source': q.get_source_display() if q.source != Question.Source.AI else None,
        'exam_year': q.exam_year,
    }
    if reveal:
        data.update(correct_index=q.correct_index, answer=q.answer, explanation=q.explanation)
    return data


# ---------------------------------------------------------------- browsing

@api_view(['GET'])
def curricula(request):
    out = []
    for c in Curriculum.objects.filter(is_active=True).prefetch_related('grades'):
        subjects = (c.topics.values('subject__id', 'subject__name', 'subject__slug', 'subject__color')
                    .distinct().order_by('subject__order'))
        out.append({
            'id': c.id, 'code': c.code, 'name': c.name, 'short_name': c.short_name,
            'country': c.country, 'description': c.description,
            'grades': [{'id': g.id, 'code': g.code, 'name': g.name} for g in c.grades.all()],
            'subjects': [{'id': s['subject__id'], 'name': s['subject__name'], 'slug': s['subject__slug'],
                          'color': s['subject__color']} for s in subjects],
        })
    return Response(out)


def _topic(t):
    return {
        'id': t.id, 'name': t.name, 'strand': t.strand, 'description': t.description,
        'grade': {'id': t.grade.id, 'code': t.grade.code, 'name': t.grade.name},
        'step_count': t.step_count, 'mastered_steps': t.mastered_steps,
        'question_count': t.question_count,
    }


@api_view(['GET'])
def topics(request):
    profile = _profile(request)
    params = request.query_params
    qs = services.topics_with_progress(profile, params.get('curriculum'), params.get('subject'),
                                       params.get('grade'))
    return Response([_topic(t) for t in qs])


def _topic_detail(topic, steps):
    return {
        'id': topic.id, 'name': topic.name, 'description': topic.description, 'strand': topic.strand,
        'grade': topic.grade.name, 'curriculum': topic.curriculum.short_name,
        'subject': topic.subject.name,
        'steps': [{
            'id': s.id, 'order': s.order, 'title': s.title, 'objective': s.objective,
            'xp_reward': s.xp_reward, 'question_count': s.question_count,
            **s.mastery,
        } for s in steps],
    }


@api_view(['GET'])
def topic_detail(request, topic_id):
    profile = _profile(request)
    topic = get_object_or_404(Topic.objects.select_related('grade', 'curriculum', 'subject'), id=topic_id)
    steps = services.steps_with_progress(profile, topic)
    return Response(_topic_detail(topic, steps))


# ---------------------------------------------------------------- practice

@api_view(['GET'])
def next_question(request, step_id):
    profile = _profile(request)
    step = get_object_or_404(Step.objects.select_related('topic'), id=step_id)
    progress = engine.step_status(profile, step)
    if progress['state'] == 'locked':
        raise PermissionDenied('Master the previous level first to unlock this one.')
    if not access.Access(profile).allows(step):
        raise PermissionDenied(services.LEVEL_NEEDS_PLAN)
    q = engine.next_question(profile, step)
    if q is None:
        return Response({'detail': 'No approved questions in this level yet.'}, status=404)
    return Response({'question': question_payload(request, q), 'progress': progress})


@api_view(['POST'])
def answer_question(request, question_id):
    profile = _profile(request)
    q = get_object_or_404(engine.approved().select_related('topic'), id=question_id)
    step = None
    if request.data.get('step'):
        step = get_object_or_404(Step, id=request.data['step'], topic=q.topic)
    try:
        result = services.answer(profile, q, step, request.data.get('selected_index'),
                                 request.data.get('answer', ''), request.data.get('time_ms'),
                                 client_id=str(request.data.get('id') or '')[:40] or None)
    except LearningError as exc:
        raise PermissionDenied(str(exc))
    return Response({
        **result,
        'celebrations': result['celebrations'] + achievement_celebrations(profile),
        'question': question_payload(request, q, reveal=True),
        'stats': stats_payload(profile),
    })


@gzip_page  # much smaller to download on mobile data
@api_view(['GET'])
def offline_pack(request):
    """Everything the app needs to practise without internet: topics, levels, and questions with answers."""
    profile = _profile(request)
    topics = offline.pack(profile, request.query_params.get('curriculum') or '')
    return Response({
        'topics': [{
            **_topic(topic),
            'detail': _with_recent(topic, steps),
            'questions': {str(step_id): [{**question_payload(request, q, reveal=True), 'tolerance': q.tolerance}
                                         for q in qs] for step_id, qs in questions.items()},
        } for topic, steps, questions in topics],
    })


def _with_recent(topic, steps):
    data = _topic_detail(topic, steps)
    for row, step in zip(data['steps'], steps):
        row['recent'] = step.recent
    return data


@api_view(['POST'])
def offline_sync(request):
    """Answers given without internet. `done` lists the ids the app can now forget."""
    profile = _profile(request)
    answers = request.data.get('answers')
    if not isinstance(answers, list):
        raise ValidationError({'answers': 'Send a list of answers.'})
    done, saved, refused = offline.sync(profile, answers)
    return Response({'done': done, 'saved': saved, 'refused': refused})


# ---------------------------------------------------------------- stats

@api_view(['GET', 'PATCH'])
def stats(request):
    profile = _profile(request)
    if request.method == 'PATCH':
        try:
            services.set_daily_goal(profile, request.data.get('daily_goal', 0))
        except (LearningError, TypeError, ValueError) as exc:
            raise ValidationError({'daily_goal': str(exc) if isinstance(exc, LearningError)
                                   else 'Choose between 1 and 200 questions a day.'})
    return Response({
        **stats_payload(profile),
        **_home(request, profile),
        'week': engine.week_activity(profile),
        'continue': services.continue_ref(profile),
        'recent_trophies': achievements.recent(profile),
        'celebrations': achievement_celebrations(profile),
    })


def _home(request, profile):
    """What the app's Home shows, the same as the website's: the one level to do next and the next exam."""
    from web import home  # here because web imports learning
    code, grade = services.CLASS_OF.get(profile.grade, (None, None))
    active = Curriculum.objects.filter(is_active=True)
    cur = active.filter(code=request.query_params.get('curriculum') or code).first() or active.first()
    own = grade if cur and cur.code == code else None
    hero = home.hero(profile, home.next_up(profile, cur, own))
    here = home.study_class(cur, own)
    monthly = challenges.current(cur, challenges.MONTHLY, own) if cur else None
    exam = home.exam_board(profile, cur, challenges.payload(monthly, profile) if monthly else None,
                           home.scheduled_monthly(cur, own))
    return {
        'next': hero and {
            'topic_id': hero['topic'].id, 'topic': hero['topic'].name, 'step_id': hero['step'].id,
            'step': hero['step'].title, 'number': hero['number'], 'total': hero['total'], 'choose': hero['choose'],
            'answered': hero['answered'], 'required': hero['required'], 'accuracy': hero['accuracy'],
            'target': hero['target'], 'count': hero['count'], 'left': hero['left'], 'goal': hero['goal'],
            'last': hero['last']},
        'revising': here.name if here and own and here.code != own else '',
        'paid': access.Access(profile).paid,
        'next_exam': exam and {k: exam[k] for k in ('title', 'date', 'when', 'questions', 'minutes', 'open',
                                                    'started', 'exam_id', 'challenge_id')},
    }


@api_view(['POST'])
def free_topic(request):
    """On the Free plan: choose the one topic with every level open."""
    profile = _profile(request)
    topic = get_object_or_404(Topic, id=request.data.get('topic') or 0)
    if not access.pick_free_topic(profile, topic):
        raise ValidationError({'detail': 'You have already started your free topic, so it can no longer be changed.'})
    return Response({'topic': topic.id, 'name': topic.name})


def achievement_celebrations(profile):
    """Trophies won while away (e.g. a challenge placing), as celebrations, once."""
    return services.trophy_celebrations(achievements.pop_unseen(profile))


# ---------------------------------------------------------------- custom exams

def _exam_payload(request, exam):
    submitted = exam.submitted_at is not None
    reveal = submitted and access.Access(exam.profile).can_review(exam)
    deadline = services.exam_deadline(exam)
    return {
        'id': exam.id, 'title': exam.title, 'config': exam.config,
        'time_limit_minutes': exam.time_limit_minutes,
        'started_at': exam.started_at, 'deadline': deadline, 'submitted_at': exam.submitted_at,
        'score': exam.score, 'total': exam.total, 'xp_earned': exam.xp_earned,
        'kind': exam.kind, 'challenge': exam.challenge_id, 'round': exam.round_id,
        'competition': exam.kind != Exam.Kind.CUSTOM, 'seconds': exam.duration_seconds,
        'answers_need_plan': submitted and not reveal,
        'items': [{
            'order': it.order,
            'selected_index': it.selected_index,
            'answer_text': it.answer_text,
            'is_correct': it.is_correct if submitted else None,
            'question': question_payload(request, it.question, reveal=reveal),
        } for it in exam.items.select_related('question__topic')],
    }


@api_view(['GET'])
def question_count(request):
    ids = [i for i in request.query_params.get('topics', '').split(',') if i.isdigit()]
    qs = engine.approved().filter(topic_id__in=ids)
    return Response({'count': qs.count()})


@api_view(['GET', 'POST'])
def exams(request):
    profile = _profile(request)
    if request.method == 'GET':
        return Response([{
            'id': e.id, 'title': e.title, 'started_at': e.started_at, 'submitted_at': e.submitted_at,
            'score': e.score, 'total': e.total, 'question_count': e.items.count(), 'kind': e.kind,
        } for e in profile.exams.all()[:50]])

    try:
        exam = services.create_exam(
            profile, request.data.get('topics') or [], request.data.get('count', 20),
            request.data.get('time_limit_minutes'), request.data.get('difficulty'),
            request.data.get('title'))
    except services.PlanNeeded as exc:
        raise PermissionDenied(str(exc))
    except LearningError as exc:
        raise ValidationError({'topics': str(exc)})
    return Response(_exam_payload(request, exam), status=status.HTTP_201_CREATED)


def _owned_exam(request, exam_id):
    return get_object_or_404(Exam, id=exam_id, profile=_profile(request))


@api_view(['GET'])
def exam_detail(request, exam_id):
    return Response(_exam_payload(request, _owned_exam(request, exam_id)))


@api_view(['POST'])
def exam_answer(request, exam_id):
    exam = _owned_exam(request, exam_id)
    try:
        services.save_exam_answer(exam, request.data.get('order'), request.data.get('selected_index'),
                                  request.data.get('answer', ''))
    except LearningError as exc:
        raise ValidationError({'detail': str(exc)})
    return Response({'saved': True})


@api_view(['POST'])
def exam_submit(request, exam_id):
    exam = _owned_exam(request, exam_id)
    services.submit_exam(exam)
    out = {**_exam_payload(request, exam), 'stats': stats_payload(exam.profile),
           'celebrations': exam.celebrations + achievement_celebrations(exam.profile)}
    if exam.kind != Exam.Kind.CUSTOM:
        out['rank'], out['players'] = tournaments.exam_rank(exam)
    return Response(out)


# ---------------------------------------------------------------- challenges, leaderboards, trophies

def _absolute_pictures(request, rows):
    for r in rows:
        if r.get('picture'):
            r['picture'] = request.build_absolute_uri(r['picture'])
    return rows


def _curriculum_for(request):
    code = request.query_params.get('curriculum')
    qs = Curriculum.objects.filter(is_active=True)
    return (qs.filter(code=code).first() if code else None) or qs.first()


@api_view(['GET'])
def challenge_current(request):
    profile = _profile(request)
    kind = request.query_params.get('kind', challenges.WEEKLY)
    if kind not in challenges.FORMAT:
        raise ValidationError({'kind': 'Use weekly or monthly.'})
    challenge = challenges.current(_curriculum_for(request), kind)
    if challenge is None:
        return Response({'detail': 'Nothing yet: there are no approved questions.'}, status=404)
    data = challenges.payload(challenge, profile)
    _absolute_pictures(request, data['top'])
    return Response(data)


@api_view(['POST'])
def challenge_start(request, challenge_id):
    profile = _profile(request)
    challenge = get_object_or_404(WeeklyChallenge, id=challenge_id)
    try:
        exam = challenges.start(profile, challenge)
    except challenges.ChallengeError as exc:
        raise ValidationError({'detail': str(exc)})
    return Response(_exam_payload(request, exam), status=status.HTTP_201_CREATED)


@api_view(['GET'])
def challenge_board(request, challenge_id):
    profile = _profile(request)
    challenge = get_object_or_404(WeeklyChallenge, id=challenge_id)
    board = challenges.challenge_board(challenge, profile)
    _absolute_pictures(request, board['rows'] + ([board['me']] if board['me'] else []))
    return Response({'title': challenge.title, **board})


@api_view(['GET'])
def tournament_list(request):
    profile = _profile(request)
    return Response([tournaments.summary(t, profile) for t in tournaments.visible(profile)])


def _tournament(tournament_id):
    return get_object_or_404(Tournament, id=tournament_id, is_published=True)


@api_view(['GET'])
def tournament_detail(request, tournament_id):
    profile = _profile(request)
    data = tournaments.detail(_tournament(tournament_id), profile)
    if data['board']:
        _absolute_pictures(request, data['board']['rows'] + ([data['board']['me']] if data['board']['me'] else []))
    data['celebrations'] = achievement_celebrations(profile)
    return Response(data)


@api_view(['POST'])
def tournament_join(request, tournament_id):
    profile = _profile(request)
    try:
        tournaments.join(_tournament(tournament_id), profile)
    except tournaments.TournamentError as exc:
        raise ValidationError({'detail': str(exc)})
    return Response({'joined': True, 'celebrations': achievement_celebrations(profile)},
                    status=status.HTTP_201_CREATED)


@api_view(['POST'])
def tournament_round_start(request, tournament_id, number):
    profile = _profile(request)
    rnd = get_object_or_404(TournamentRound, tournament=_tournament(tournament_id), number=number)
    try:
        exam = tournaments.start_round(rnd, profile)
    except tournaments.TournamentError as exc:
        raise ValidationError({'detail': str(exc)})
    return Response(_exam_payload(request, exam), status=status.HTTP_201_CREATED)


@api_view(['GET'])
def leaderboard(request):
    profile = _profile(request)
    board = challenges.xp_board(profile, request.query_params.get('period', 'week'),
                                request.query_params.get('scope', 'all'))
    _absolute_pictures(request, board['rows'] + ([board['me']] if board['me'] else []))
    return Response(board)


@api_view(['GET'])
def trophies(request):
    profile = _profile(request)
    new = services.trophy_celebrations(achievements.check(profile))  # earned before trophies existed
    items = achievements.catalogue(profile)
    return Response({'earned': sum(1 for t in items if t['earned']), 'total': len(items), 'trophies': items,
                     'celebrations': new + achievement_celebrations(profile)})
