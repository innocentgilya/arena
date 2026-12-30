"""Admin area: the exam builder. Staff accounts only."""
from datetime import date

from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from learning import challenges, exam_builder, plans, question_import, thinking
from learning.models import Curriculum, ExamPlan, GradeLevel, Question, Topic, WeeklyChallenge

from .views import staff_required

KINDS = [(WeeklyChallenge.Kind.MONTHLY, 'Monthly exam'), (WeeklyChallenge.Kind.WEEKLY, 'Weekly challenge')]
RECENT = [(0, 'Allow any'), (60, '2 months'), (120, '4 months'), (365, '1 year')]
SHARES = [(25, '25%'), (35, '35%'), (50, '50%'), (100, 'No limit')]


def _next_month():
    today = timezone.localdate()
    return date(today.year + (today.month == 12), today.month % 12 + 1, 1)


def _int(value, default, low=None, high=None):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    if low is not None:
        n = max(low, n)
    if high is not None:
        n = min(high, n)
    return n


def _from_post(post):
    """(blueprint dict, plan fields) from the builder form."""
    curriculum = Curriculum.objects.filter(code=post.get('curriculum'), is_active=True).first()
    if curriculum is None:
        raise exam_builder.BuildError('Choose a syllabus.')
    kind = post.get('kind') if post.get('kind') in dict(KINDS) else WeeklyChallenge.Kind.MONTHLY
    grade = curriculum.grades.filter(code=post.get('grade')).first() if post.get('grade') else None
    grades = []
    if grade:
        grades = [g.code for g in curriculum.grades.all()
                  if g.order <= grade.order] if post.get('include_earlier') else [grade.code]
    try:
        opens = date.fromisoformat(post.get('opens_on') or '')
    except ValueError:
        opens = _next_month() if kind == WeeklyChallenge.Kind.MONTHLY else timezone.localdate()
    opens = challenges.period_start(kind, opens)
    blueprint = exam_builder.Blueprint.from_dict({
        'curriculum': curriculum.code, 'grades': grades,
        'topics': [t for t in post.getlist('topics') if t.isdigit()],
        'count': _int(post.get('count'), 40, 5, 100),
        'difficulty': {b: post.get(f'd_{b}') for b in exam_builder.BANDS},
        'thinking': {k: post.get(f't_{k}') for k in thinking.LEVELS},
        'avoid_recent_days': _int(post.get('avoid_recent_days'), 120, 0, 730),
        'max_topic_share': _int(post.get('max_topic_share'), 35, 10, 100),
    }).to_dict()
    fields = {
        'kind': kind, 'curriculum': curriculum, 'grade': grade, 'opens_on': opens,
        'title': (post.get('title') or '').strip()[:120] or exam_builder.suggested_title(
            kind, opens, grade.name if grade else ''),
        'minutes': _int(post.get('minutes'), 0, 0, 300),
        'bonus_xp': _int(post.get('bonus_xp'), 75 if kind == WeeklyChallenge.Kind.MONTHLY else 25, 0, 1000),
    }
    return blueprint, fields


def _form_context(plan=None, post=None):
    bp = (plan.blueprint if plan else {}) or {}
    curricula = list(Curriculum.objects.filter(is_active=True).prefetch_related('grades'))
    topics = (Topic.objects.filter(subject__slug='mathematics', curriculum__is_active=True)
              .select_related('grade', 'curriculum').order_by('curriculum__order', 'grade__order', 'order'))
    counts = {}
    for tid in Question.objects.filter(status=Question.Status.APPROVED).values_list('topic_id', flat=True):
        counts[tid] = counts.get(tid, 0) + 1
    topics = [t for t in topics if counts.get(t.id)]
    for t in topics:
        t.n = counts[t.id]
    diff = bp.get('difficulty') or exam_builder.DIFFICULTY_PRESETS['balanced'][1]
    think = bp.get('thinking') or {}
    grade_code = plan.grade.code if plan and plan.grade else ''
    return {
        'nav': 'manage', 'plan': plan, 'curricula': curricula, 'topics': topics, 'kinds': KINDS,
        'recent_choices': RECENT, 'share_choices': SHARES,
        'difficulty_presets': [(k, v[0], v[1]) for k, v in exam_builder.DIFFICULTY_PRESETS.items()],
        'thinking_presets': [(k, v[0], v[1]) for k, v in exam_builder.THINKING_PRESETS.items()],
        'bands': [(b, exam_builder.BAND_LABELS[b], round(float(diff.get(b, 0)))) for b in exam_builder.BANDS],
        'levels': [(k, thinking.LABELS[k], round(float(think.get(k, 0)))) for k in thinking.LEVELS],
        'v': {
            'kind': plan.kind if plan else WeeklyChallenge.Kind.MONTHLY,
            'curriculum': plan.curriculum.code if plan else (curricula[0].code if curricula else ''),
            'grade': grade_code,
            'include_earlier': bool(plan and plan.grade and len(bp.get('grades') or []) > 1),
            'topics': set(bp.get('topics') or []),
            'count': bp.get('count', 40), 'title': plan.title if plan else '',
            'opens_on': (plan.opens_on if plan else _next_month()).isoformat(),
            'minutes': plan.time_limit_minutes if plan else '', 'bonus_xp': plan.bonus_xp if plan else 75,
            'avoid_recent_days': bp.get('avoid_recent_days', 120), 'max_topic_share': bp.get('max_topic_share', 35),
        },
    }


@staff_required
def exams(request):
    items = list(ExamPlan.objects.select_related('curriculum', 'grade', 'challenge').order_by('-opens_on', '-updated_at'))
    groups = {'draft': [], 'scheduled': [], 'live': [], 'closed': []}
    for p in items:
        p.state = plans.state(p)
        p.sat = p.challenge.attempts.count() if p.challenge else 0
        groups[p.state].append(p)
    return render(request, 'web/manage/exams.html', {
        'nav': 'manage', 'groups': [('live', 'Live now', groups['live']), ('scheduled', 'Scheduled', groups['scheduled']),
                                    ('draft', 'Drafts', groups['draft']), ('closed', 'Closed', groups['closed'])],
        'empty': not items,
    })


@staff_required
def exam_new(request):
    if request.method == 'POST':
        try:
            blueprint, f = _from_post(request.POST)
            built = exam_builder.build(blueprint)
        except exam_builder.BuildError as exc:
            messages.error(request, str(exc))
            return render(request, 'web/manage/exam_form.html', _form_context())
        blueprint['seed'] = built['seed']
        plan = ExamPlan.objects.create(
            title=f['title'], kind=f['kind'], curriculum=f['curriculum'], grade=f['grade'], opens_on=f['opens_on'],
            blueprint=blueprint, report=built['report'], question_ids=built['question_ids'],
            time_limit_minutes=f['minutes'] or built['report']['minutes'], bonus_xp=f['bonus_xp'],
            created_by=request.user)
        messages.success(request, f'Paper built: {len(plan.question_ids)} questions. Check it, then publish.')
        return redirect('web:manage_exam', plan_id=plan.id)
    return render(request, 'web/manage/exam_form.html', _form_context())


def _questions(ids):
    by_id = Question.objects.select_related('topic__grade', 'step').in_bulk(ids)
    out = []
    for n, qid in enumerate(ids, start=1):
        q = by_id.get(qid)
        if q is None:
            continue
        q.n = n
        q.band, q.p = exam_builder.band_of(q.difficulty, q.times_answered, q.times_correct)
        q.p = round(100 * q.p)
        out.append(q)
    return out


@staff_required
def exam(request, plan_id):
    plan = get_object_or_404(ExamPlan.objects.select_related('curriculum', 'grade', 'challenge'), id=plan_id)
    plan.state = plans.state(plan)
    plan.sat = plan.challenge.attempts.count() if plan.challenge else 0
    return render(request, 'web/manage/exam.html', {
        'nav': 'manage', 'plan': plan, 'r': plan.report, 'questions': _questions(plan.question_ids),
        'locked': plan.sat > 0, 'level_labels': thinking.LABELS,
    })


def _refresh(plan):
    plan.report = exam_builder.evaluate(plan.blueprint, plan.question_ids)


@staff_required
@require_POST
def exam_action(request, plan_id):
    plan = get_object_or_404(ExamPlan, id=plan_id)
    action = request.POST.get('action')
    back = redirect('web:manage_exam', plan_id=plan.id)
    sat = plan.challenge.attempts.exists() if plan.challenge else False
    if sat and action not in ('cover',):
        messages.error(request, 'Learners have started this exam, so its questions can no longer change.')
        return back
    try:
        if action == 'swap':
            qid = int(request.POST.get('question'))
            plan.question_ids = exam_builder.swap(plan.blueprint, plan.question_ids, qid)
            _refresh(plan)
            messages.success(request, 'Question swapped for the best fit.')
        elif action == 'remove':
            qid = int(request.POST.get('question'))
            plan.question_ids = [i for i in plan.question_ids if i != qid]
            _refresh(plan)
            messages.success(request, 'Question removed.')
        elif action == 'rebuild':
            bp = dict(plan.blueprint, seed=None)
            built = exam_builder.build(bp)
            plan.blueprint = dict(bp, seed=built['seed'])
            plan.question_ids, plan.report = built['question_ids'], built['report']
            messages.success(request, 'A fresh paper was built from the same settings.')
        elif action == 'details':
            plan.title = (request.POST.get('title') or plan.title).strip()[:120]
            plan.time_limit_minutes = _int(request.POST.get('minutes'), plan.time_limit_minutes, 5, 300)
            plan.bonus_xp = _int(request.POST.get('bonus_xp'), plan.bonus_xp, 0, 1000)
            messages.success(request, 'Details saved.')
        elif action == 'cover':
            if request.FILES.get('cover'):
                plan.cover_image = request.FILES['cover']
            elif request.POST.get('clear'):
                plan.cover_image = None
            messages.success(request, 'Cover updated.')
        elif action == 'publish':
            plan.save()
            plans.publish(plan, request.user)
            what = 'scheduled' if plans.state(plan) == 'scheduled' else 'published'
            messages.success(request, f'"{plan.title}" is {what}. Learners see it from {plan.opens_on.day} {plan.opens_on:%B %Y}.')
            return back
        elif action == 'unpublish':
            plans.unpublish(plan)
            messages.success(request, 'Moved back to drafts. Learners no longer see it.')
            return back
        elif action == 'delete':
            if plan.status == ExamPlan.Status.PUBLISHED:
                plans.unpublish(plan)
            plan.delete()
            messages.success(request, 'Draft deleted.')
            return redirect('web:manage_exams')
        else:
            return back
    except (exam_builder.BuildError, plans.PlanError) as exc:
        messages.error(request, str(exc))
        return back
    except (TypeError, ValueError):
        return back
    plan.save()
    if plan.status == ExamPlan.Status.PUBLISHED and action in ('swap', 'remove', 'rebuild', 'details'):
        try:
            plans.publish(plan, request.user)  # keep the live copy in step
        except plans.PlanError as exc:
            messages.error(request, str(exc))
    return back


@staff_required
def exam_edit(request, plan_id):
    plan = get_object_or_404(ExamPlan, id=plan_id)
    if plan.challenge and plan.challenge.attempts.exists():
        messages.error(request, 'Learners have started this exam, so its settings can no longer change.')
        return redirect('web:manage_exam', plan_id=plan.id)
    if request.method == 'POST':
        try:
            blueprint, f = _from_post(request.POST)
            built = exam_builder.build(blueprint)
            blueprint['seed'] = built['seed']
            plan.title, plan.kind, plan.curriculum, plan.grade = f['title'], f['kind'], f['curriculum'], f['grade']
            plan.opens_on, plan.bonus_xp = f['opens_on'], f['bonus_xp']
            plan.time_limit_minutes = f['minutes'] or built['report']['minutes']
            plan.blueprint, plan.report, plan.question_ids = blueprint, built['report'], built['question_ids']
            plan.save()
            if plan.status == ExamPlan.Status.PUBLISHED:
                plans.publish(plan, request.user)
            messages.success(request, 'Rebuilt with the new settings.')
            return redirect('web:manage_exam', plan_id=plan.id)
        except (exam_builder.BuildError, plans.PlanError) as exc:
            messages.error(request, str(exc))
    return render(request, 'web/manage/exam_form.html', _form_context(plan))


@staff_required
def preview_count(request):
    """How many approved questions match the current settings (for the live hint on the form)."""
    from django.http import JsonResponse
    try:
        blueprint, _ = _from_post(request.GET)
        topics, pool = exam_builder.load_pool(exam_builder.Blueprint.from_dict(blueprint))
    except exam_builder.BuildError:
        return JsonResponse({'pool': 0, 'fresh': 0, 'topics': 0})
    return JsonResponse({'pool': len(pool), 'fresh': sum(1 for c in pool if not c.recent),
                         'topics': len({c.topic_id for c in pool})})


@staff_required
def dashboard(request):
    from learning import analytics
    curriculum = Curriculum.objects.filter(code=request.GET.get('curriculum'), is_active=True).first()
    grade = analytics.grade_for(curriculum, request.GET.get('grade'))
    scope = analytics.Scope(request.GET.get('period', '30'), curriculum, grade)
    sort = request.GET.get('sort') if request.GET.get('sort') in analytics.SORTS else 'hardest'
    days, top = analytics.daily(scope)
    return render(request, 'web/manage/dashboard.html', {
        'nav': 'dashboard', 'scope': scope, 'o': analytics.overview(scope),
        'days': days, 'day_top': top, 'topics': analytics.topics(scope, sort)[:25], 'sort': sort,
        'sorts': analytics.SORTS.items(), 'exams': analytics.exams(scope),
        'check': analytics.questions_to_check(scope), 'periods': [(k, v[0]) for k, v in analytics.PERIODS.items()],
        'curricula': Curriculum.objects.filter(is_active=True).prefetch_related('grades'),
        'min_group': analytics.MIN_GROUP,
    })


# ---------------------------------------------------------------- adding questions from a spreadsheet

@staff_required
def questions_upload(request):
    """Upload a spreadsheet of questions and their diagrams. The page sends the same files twice:
    first to check them, then to save the good rows as drafts. Nothing is kept in between."""
    if request.method != 'POST':
        return render(request, 'web/manage/questions_upload.html', {
            'nav': 'review', 'max_rows': question_import.MAX_ROWS, 'max_pictures': question_import.MAX_PICTURES})
    sheet = request.FILES.get('sheet')
    try:
        if sheet is None:
            raise question_import.ImportProblem('Choose your question file first.')
        result = question_import.check(sheet, request.FILES.getlist('pictures'))
    except question_import.ImportProblem as e:
        return JsonResponse({'detail': str(e)}, status=400)
    if request.POST.get('action') == 'save' and result.ready:
        n = question_import.save(result)
        messages.success(request, f'{n} question{"s" if n != 1 else ""} added. Learners will see '
                                  f'{"them" if n != 1 else "it"} once approved here.')
        topics = {r.question.topic_id for r in result.ready}
        return JsonResponse({'next': reverse('web:review') + (f'?topic={topics.pop()}' if len(topics) == 1 else '')})
    return render(request, 'web/manage/questions_check.html', {'result': result})


@staff_required
def questions_template(request):
    res = HttpResponse(question_import.workbook(),
                       content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    res['Content-Disposition'] = 'attachment; filename="studyarena-questions.xlsx"'
    return res
