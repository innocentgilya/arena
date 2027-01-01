"""The StudyArena web app (desktop browsers): server-rendered pages.

Phones and tablets use the Flutter app, which talks to the JSON API in `api`
and `learning.api`. Both share the rules in `learning.services` and
`api.subscriptions`, so the web and the apps behave the same.
"""
import json
from datetime import date, timedelta
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.db.models import Count, Q
from django.core.paginator import Paginator
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from api.subscriptions import (activate, active_payment, is_paid, new_reference, paystack_initialize, plan_label,
                               paystack_verify, profile_limit_message)
from learning import (access, achievements, challenges, engine, feedback, grades, progress, services, thinking,
                      tournaments)
from learning.models import (Curriculum, Exam, ExamFeedback, Question, QuestionReport, Step, Subject, Topic, Tournament, TournamentRound,
                             WeeklyChallenge)
from learning.services import CLASS_OF, LearningError
from library import pages
from library.models import GRADE_CHOICES, Book, PastPapaer, UserBook
from payments.models import Payment, SubscriptionPlan
from social.models import AskQuestion
from userauths import signin as signin_check
from userauths.models import Profile, School

from . import legal
from .forms import AnswerForm, AskForm, ProfileForm, SignInForm, SignUpForm

User = get_user_model()

JUNIOR_GRADES = {'Grade 7', 'Grade 8', 'Grade 9'}


# ---------------------------------------------------------------- helpers

def _signin_url(request):
    return f"{reverse('web:signin')}?next={request.get_full_path()}"


def signed_in(view):
    @wraps(view)
    def inner(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(_signin_url(request))
        return view(request, *args, **kwargs)
    return inner


def profile_required(view):
    """Needs a signed-in user and a chosen profile, available as request.profile."""
    @wraps(view)
    def inner(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(_signin_url(request))
        profile = active_profile(request)
        if profile is None:
            return redirect('web:profiles')
        request.profile = profile
        return view(request, *args, **kwargs)
    return inner


def active_profile(request):
    pid = request.session.get('profile_id')
    if not pid or not request.user.is_authenticated:
        return None
    return Profile.objects.filter(id=pid, user=request.user).first()


def _curriculum(request, profile):
    key = f'curriculum_{profile.id}'
    if key not in request.session:
        request.session[key] = 'ke-cbc' if profile.grade in JUNIOR_GRADES else 'ke-844'
    return request.session[key]


def _celebrate(request, items):
    """Queue celebrations (confetti, sound, a card) for the next page shown."""
    if items:
        request.session['celebrate'] = request.session.get('celebrate', []) + list(items)


def _curriculum_obj(request, profile):
    code = _curriculum(request, profile)
    qs = Curriculum.objects.filter(is_active=True)
    return qs.filter(code=code).first() or qs.first()


def _can_read(user):
    if not getattr(settings, 'API_REQUIRE_SUBSCRIPTION_FOR_PDFS', True):
        return True
    return is_paid(user)


def _own_grade(profile, cur):
    """The learner's own class in the syllabus they are looking at, as a grade code, or None."""
    own = CLASS_OF.get(profile.grade)
    return own[1] if cur and own and own[0] == cur.code else None


def _plan_needed(request, text):
    messages.info(request, text)
    return redirect('web:plans')


def _safe_next(request, fallback):
    nxt = request.POST.get('next') or request.GET.get('next')
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return fallback


def _week(profile, goal):
    week = engine.week_activity(profile)
    top = max([goal] + [d['answered'] for d in week]) or 1
    for d in week:
        d['label'] = date.fromisoformat(d['date']).strftime('%a')
        d['height'] = 6 + round(94 * d['answered'] / top)
        d['met'] = d['answered'] >= goal
    return week


# ---------------------------------------------------------------- public pages and accounts

def landing(request):
    if request.user.is_authenticated:
        return redirect('web:dashboard')
    plans = list(SubscriptionPlan.objects.all().order_by('price'))
    featured = plans[len(plans) // 2].id if plans else None
    cards = []
    for i, plan in enumerate(plans):
        n = plan.max_profiles
        if i == 0:
            features = ['Everything in Free', 'Every level of every topic', 'Monthly exam answers and topics to fix',
                        'Tests you build yourself']
        else:
            features = [f'Everything in {plan_label(plans[i - 1])}', f'A profile for each of {n} children', 'Progress for each child']
        cards.append({
            'plan': plan,
            'name': plan_label(plan),
            'who': '1 child' if n == 1 else (f'Up to {n} children' if i == len(plans) - 1 and i else f'{n} children'),
            'features': features,
            'featured': plan.id == featured,
            'badge': 'Best for two' if n == 2 else 'Recommended',
        })
    return render(request, 'web/landing.html', {
        'plans': cards, 'free_features': access.FREE_FEATURES, 'trophies': len(achievements.TROPHIES),
        'cheapest': plans[0] if plans else None,
        'most_children': max((p.max_profiles for p in plans), default=0),
    })


def legal_page(request, name):
    return render(request, 'web/legal.html', {'name': name, 'doc': legal.load(name), 'operator': legal.OPERATOR})


def signin(request):
    if request.user.is_authenticated:
        return redirect('web:dashboard')
    form = SignInForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user, problem = signin_check.check(form.cleaned_data['email'], form.cleaned_data['password'], request)
        if problem:
            form.add_error('email' if problem == signin_check.NO_ACCOUNT else 'password', problem[1])
        else:
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            profiles = list(user.user_profiles.all()[:2])
            home_page = reverse('web:parents' if user.account_type == User.AccountType.PARENT else 'web:dashboard')
            if len(profiles) == 1:
                request.session['profile_id'] = profiles[0].id
                return redirect(_safe_next(request, home_page))
            if profiles and user.account_type == User.AccountType.PARENT:
                return redirect(_safe_next(request, home_page))
            return redirect('web:profiles')
    return render(request, 'web/signin.html', {'form': form})


def signup(request):
    if request.user.is_authenticated:
        return redirect('web:dashboard')
    form = SignUpForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        parent = data['who'] == User.AccountType.PARENT
        user = User.objects.create_user(email=data['email'], username=data['username'], password=data['password'],
                                        account_type=data['who'], weekly_report=parent,
                                        terms_version=legal.VERSION, terms_accepted_at=timezone.now())
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        if not data['grade']:  # a class we don't list: the profile form has them all
            messages.success(request, 'Welcome to StudyArena! Tell us who is learning.')
            return redirect('web:profile_new')
        profile = Profile.objects.create(user=user, name=data['child_name'] if parent else data['username'][:50],
                                         grade=data['grade'])
        request.session['profile_id'] = profile.id
        if parent:
            messages.success(request, f"Welcome to StudyArena! {profile.name}'s profile is ready.")
            return redirect('web:parents')
        messages.success(request, f'Karibu, {profile.name}! Here is your first question.')
        return _first_question(request, profile)
    return render(request, 'web/signup.html', {'form': form, 'revise': _revision_classes()})


def _first_question(request, profile):
    from . import home
    cur = _curriculum_obj(request, profile)
    point = home.next_up(profile, cur, _own_grade(profile, cur))
    return redirect('web:practice', step_id=point['step'].id) if point else redirect('web:dashboard')


def _revision_classes():
    """Classes with no levels yet, and the class they start with instead: {'Form 4': 'Form 3'}."""
    from . import home
    curricula = {c.code: c for c in Curriculum.objects.filter(is_active=True).prefetch_related('grades')}
    out = {}
    for name, (code, grade) in CLASS_OF.items():
        here = home.study_class(curricula.get(code), grade)
        if here and here.code != grade:
            out[name] = here.name
    return out


def signout(request):
    logout(request)
    return redirect('web:landing')


@signed_in
def profiles(request):
    return render(request, 'web/profiles.html', {
        'profiles': request.user.user_profiles.all().order_by('id'),
        'refusal': profile_limit_message(request.user),
    })


@signed_in
@require_POST
def use_profile(request, profile_id):
    profile = get_object_or_404(Profile, id=profile_id, user=request.user)
    request.session['profile_id'] = profile.id
    return redirect('web:dashboard')


@signed_in
def profile_form(request, profile_id=None):
    instance = None
    if profile_id is not None:
        instance = get_object_or_404(Profile, id=profile_id, user=request.user)
    else:
        refusal = profile_limit_message(request.user)
        if refusal:
            messages.warning(request, refusal)
            return redirect('web:plans')
    photo = instance.profile_picture.url if instance and instance.profile_picture else ''  # the saved one
    initial = {} if instance else {'grade': request.session.get('signup_grade', '')}
    form = ProfileForm(request.POST or None, request.FILES or None, instance=instance, initial=initial)
    if request.method == 'POST' and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.save()
        if instance is None:
            request.session['profile_id'] = profile.id
            messages.success(request, f'Profile created. Karibu, {profile.name}!')
            return redirect('web:parents' if request.user.account_type == User.AccountType.PARENT else 'web:dashboard')
        messages.success(request, 'Profile updated.')
        return redirect('web:account')
    return render(request, 'web/profile_form.html', {
        'form': form, 'editing': instance, 'photo': photo, 'colours': Profile.Colour.choices,
        'colour': form['avatar_colour'].value() or Profile.Colour.BLUE,
        'schools': School.objects.filter(approved=True).values_list('name', flat=True),
    })


# ---------------------------------------------------------------- home

@profile_required
def dashboard(request):
    """One thing to do next, today's goal and the next exam. Tables and news are on Compete."""
    from . import home
    profile = request.profile
    stats = services.stats_payload(profile)
    cur = _curriculum_obj(request, profile)
    grade_code = _own_grade(profile, cur)
    here = home.study_class(cur, grade_code)
    return render(request, 'web/dashboard.html', {
        'nav': 'home', 'stats': stats, 'greeting': _greeting(),
        'first_name': (profile.name.split() or [''])[0],
        'hero': home.hero(profile, home.next_up(profile, cur, grade_code)),
        'revising': here.name if here and here.code != grade_code else '',
        'paid': is_paid(request.user),
        'remaining': max(0, stats['daily_goal'] - stats['answered_today']),
        'goal_pct': min(100, round(100 * stats['answered_today'] / max(stats['daily_goal'], 1))),
        'week': _week(profile, stats['daily_goal']),
        'goals': [(5, 'Casual'), (10, 'Regular'), (20, 'Serious'), (40, 'Intense')],
        'exam': home.exam_board(profile, cur, _challenge_card(request, challenges.MONTHLY),
                                home.scheduled_monthly(cur, grade_code)),
    })


# ---------------------------------------------------------------- parents

@signed_in
def parents(request):
    """How each child on the account is doing, in plain words."""
    children = [progress.report(p) for p in request.user.user_profiles.order_by('id')]
    if not children:
        return redirect('web:profile_new')
    return render(request, 'web/parents.html', {
        'nav': 'parents', 'children': children, 'payment': active_payment(request.user),
        'paid': is_paid(request.user), 'refusal': profile_limit_message(request.user)})


@signed_in
@require_POST
def parent_report(request):
    request.user.weekly_report = request.POST.get('on') == '1'
    request.user.save(update_fields=['weekly_report'])
    messages.success(request, f"We'll email {request.user.email} every Sunday." if request.user.weekly_report
                     else 'The weekly email is off.')
    return redirect('web:parents')


@profile_required
@require_POST
def exam_reminder(request):
    """"Remind me" on the home exam board: sets the email reminder, or removes it."""
    from . import home
    cur = _curriculum_obj(request, request.profile)
    own = CLASS_OF.get(request.profile.grade)
    code = own[1] if cur and own and own[0] == cur.code else None
    board = home.exam_board(request.profile, cur, _challenge_card(request, challenges.MONTHLY),
                            home.scheduled_monthly(cur, code))
    if not board or not (board['remind_on'] or board['reminder']):
        messages.error(request, 'There is no exam to remind you about right now.')
        return redirect('web:dashboard')
    reminder = home.toggle_reminder(request.profile, board)
    if reminder:
        d = reminder.remind_on
        messages.success(request, f"Reminder set. We'll email {request.user.email} on {d:%A} {d.day} {d:%B}.")
    else:
        messages.success(request, 'Reminder removed.')
    return redirect('web:dashboard')


def _greeting():
    h = timezone.localtime().hour
    return 'Good morning' if h < 12 else 'Good afternoon' if h < 17 else 'Good evening'


def _next_trophy(profile):
    """The unearned trophy the learner is closest to (placings excluded: those can't be worked towards)."""
    todo = [t for t in achievements.catalogue(profile)
            if not t['earned'] and t['code'] not in achievements.PLACINGS and t['target']]
    if not todo:
        return None
    best = max(todo, key=lambda t: ((t['progress'] or 0) / t['target'], -t['target']))
    best['pct'] = round(100 * (best['progress'] or 0) / best['target'])
    return best


@profile_required
@require_POST
def billboard_react(request):
    from . import home
    try:
        rows = home.toggle_reaction(request.profile, request.POST.get('key', ''), request.POST.get('emoji', ''))
    except ValueError as exc:
        return JsonResponse({'detail': str(exc)}, status=400)
    return JsonResponse({'reactions': rows})


@profile_required
@require_POST
def exam_redo(request):
    """A short practice exam of questions the learner got wrong in the last two weeks."""
    from . import home
    ids = home.to_redo(request.profile)
    if not ids:
        messages.info(request, 'Nothing to redo. You have fixed every recent mistake!')
        return redirect('web:exams')
    exam = services.exam_from_questions(request.profile, ids, 'Redo: questions you got wrong', 10)
    return redirect('web:exam', exam_id=exam.id)


def _challenge_card(request, kind=challenges.WEEKLY):
    cur = _curriculum_obj(request, request.profile)
    own = CLASS_OF.get(request.profile.grade)
    challenge = challenges.current(cur, kind, own[1] if cur and own and own[0] == cur.code else None)
    if challenge is None:
        return None
    data = challenges.payload(challenge, request.profile)
    for row in data['top']:
        row['time'] = _minutes_seconds(row['seconds'])
    if data['attempt']:
        data['attempt']['time'] = _minutes_seconds(data['attempt']['seconds'])
    return data


@profile_required
@require_POST
def set_goal(request):
    try:
        services.set_daily_goal(request.profile, request.POST.get('daily_goal', 0))
        messages.success(request, 'Daily goal updated.')
    except (LearningError, ValueError) as exc:
        messages.error(request, str(exc) if isinstance(exc, LearningError) else 'Choose a number of questions.')
    return redirect(_safe_next(request, reverse('web:dashboard')))


# ---------------------------------------------------------------- learn

def _learn_grade(request, profile, current):
    """The class shown on Learn: the one picked last, else the learner's own class, else all."""
    if current is None:
        return None
    codes = {g.code for g in current.grades.all()}
    key = f'learn_grade_{profile.id}_{current.code}'
    if 'grade' in request.GET:
        request.session[key] = request.GET['grade'] if request.GET['grade'] in codes else 'all'
    grade = request.session.get(key)
    if grade is None:
        from . import home
        here = home.study_class(current, _own_grade(profile, current))
        grade = here.code if here else 'all'
    return grade if grade in codes else None


@profile_required
def learn(request):
    profile = request.profile
    if request.GET.get('curriculum'):
        request.session[f'curriculum_{profile.id}'] = request.GET['curriculum']
    subjects = list(Subject.objects.all())
    key = f'subject_{profile.id}'
    if request.GET.get('subject') and any(s.slug == request.GET['subject'] for s in subjects):
        request.session[key] = request.GET['subject']
    slug = request.session.get(key, 'mathematics')
    subject = next((s for s in subjects if s.slug == slug), None) or next(
        (s for s in subjects if s.is_available), subjects[0] if subjects else None)

    code = _curriculum(request, profile)
    curricula = list(Curriculum.objects.filter(is_active=True).prefetch_related('grades'))
    current = next((c for c in curricula if c.code == code), curricula[0] if curricula else None)
    grade = _learn_grade(request, profile, current)
    topics, resume = [], None
    if subject and subject.is_available and current:
        topics = services.topics_with_progress(profile, current.code, subject=subject.slug, grade=grade)
        resume = services.continue_point(profile, subject.slug, current.code)
    started = services.started_topic_ids(profile) if topics else set()
    for t in topics:
        t.pct = round(100 * t.mastered_steps / t.step_count) if t.step_count else 0
        t.started = t.id in started or t.mastered_steps > 0
        t.dots = [i < t.mastered_steps for i in range(t.step_count)]
    paths = [t for t in topics if t.step_count]
    if resume:
        resume['dots'] = [i < resume['mastered'] for i in range(resume['total'])]
    from . import home
    own = _own_grade(profile, current)
    here = home.study_class(current, own)
    return render(request, 'web/learn.html', {
        'access': access.Access(profile),
        # their own class has no levels yet, so another one is open for revision
        'waiting': bool(own and here and here.code != own and grade == here.code),
        'nav': 'learn', 'subjects': subjects, 'subject': subject,
        'curricula': curricula, 'current': current, 'grade': grade,
        'grade_name': next((g.name for g in current.grades.all() if g.code == grade), '') if current else '',
        'all_topics': topics, 'paths': paths,
        'in_progress': [t for t in paths if t.started and t.pct < 100],
        'not_started': [t for t in paths if not t.started],
        'mastered': [t for t in paths if t.pct == 100],
        'later': [t for t in topics if not t.step_count],
        'resume': resume,
        'start': None if resume else next((t for t in paths if not t.started), None),
    })


@profile_required
@require_POST
def set_syllabus(request):
    code = request.POST.get('curriculum')
    if Curriculum.objects.filter(code=code, is_active=True).exists():
        request.session[f'curriculum_{request.profile.id}'] = code
        messages.success(request, 'Syllabus updated.')
    return redirect(_safe_next(request, reverse('web:learn')))


@profile_required
def search(request):
    term = request.GET.get('q', '').strip()
    topics, books = [], []
    if term:
        topics = list(Topic.objects.filter(name__icontains=term, subject__is_available=True,
                                           curriculum__is_active=True)
                      .select_related('grade', 'curriculum', 'subject')
                      .annotate(step_count=Count('steps', distinct=True))
                      .order_by('-step_count', 'curriculum__order', 'grade__order', 'order')[:30])
        books = list(Book.objects.filter(Q(title__icontains=term) | Q(subject__icontains=term)
                                         | Q(author__icontains=term)).order_by('-id')[:12])
    saved = set(UserBook.objects.filter(profile=request.profile).values_list('book_id', flat=True))
    return render(request, 'web/search.html', {'nav': 'learn', 'term': term, 'topics': topics,
                                               'books': books, 'kind': 'books', 'saved': saved})


@profile_required
def topic(request, topic_id):
    topic = get_object_or_404(Topic.objects.select_related('grade', 'curriculum', 'subject'), id=topic_id)
    steps = services.steps_with_progress(request.profile, topic)
    mastered = sum(1 for s in steps if s.mastery['state'] == 'mastered')
    for s in steps:
        p = s.mastery
        s.pct = 100 if p['state'] == 'mastered' else round(100 * min(p['answered'], p['required']) / p['required'])
    return render(request, 'web/topic.html', {
        'access': access.Access(request.profile), 'nav': 'learn', 'topic': topic, 'steps': steps, 'mastered': mastered,
        'pct': round(100 * mastered / len(steps)) if steps else 0,
        'has_notes': bool(topic.notes or any(s.notes for s in steps)),
    })


@profile_required
@require_POST
def free_topic(request, topic_id):
    """On the Free plan: choose the one topic with every level open."""
    topic = get_object_or_404(Topic, id=topic_id)
    if access.pick_free_topic(request.profile, topic):
        messages.success(request, f'{topic.name} is your free topic. Every level in it is open to you.')
    else:
        messages.error(request, 'You have already started your free topic, so it can no longer be changed.')
    return redirect('web:topic', topic_id=topic.id)


@profile_required
def topic_notes(request, topic_id):
    """The "Before you start" notes: the topic overview, then the notes for each level."""
    topic = get_object_or_404(Topic.objects.select_related('grade', 'curriculum', 'subject'), id=topic_id)
    steps = services.steps_with_progress(request.profile, topic)
    return render(request, 'web/topic_notes.html', {
        'nav': 'learn', 'topic': topic, 'steps': steps,
        'noted': [s for s in steps if s.notes and not s.mastery['needs_plan']],
        'paid_notes': sum(1 for s in steps if s.notes and s.mastery['needs_plan']),
    })


@profile_required
def practice(request, step_id):
    step = get_object_or_404(Step.objects.select_related('topic'), id=step_id)
    profile = request.profile
    progress = engine.step_status(profile, step)
    if progress['state'] == 'locked':
        messages.warning(request, 'Master the level before this one to unlock it.')
        return redirect('web:topic', topic_id=step.topic_id)

    allowed = access.Access(profile)
    if not allowed.allows(step):
        return render(request, 'web/level_paid.html', {
            'nav': 'learn', 'step': step, 'topic': step.topic, 'access': allowed,
            'cheapest': SubscriptionPlan.objects.order_by('price').first(), 'features': access.PAID_FEATURES})

    result = selected = typed = None
    if request.method == 'POST':
        question = get_object_or_404(engine.approved().filter(step=step), id=request.POST.get('question'))
        selected = request.POST.get('choice')
        selected = int(selected) if selected not in (None, '') else None
        typed = request.POST.get('answer', '').strip()
        started = request.POST.get('started', '')
        time_ms = None
        if started.isdigit():
            time_ms = max(0, int(timezone.now().timestamp() * 1000) - int(started))
        try:
            result = services.answer(profile, question, step, selected, typed, time_ms)
        except LearningError as exc:
            messages.warning(request, str(exc))
            return redirect('web:topic', topic_id=step.topic_id)
        progress = result['progress']
        _celebrate(request, result['celebrations'])
    else:
        question = engine.next_question(profile, step)

    if result:
        feedback.mark_liked(profile, [question])
    p = progress
    return render(request, 'web/practice.html', {
        'nav': 'learn', 'step': step, 'question': question, 'result': result,
        'selected': selected, 'typed': typed, 'progress': p,
        'progress_pct': 100 if p['state'] == 'mastered' else round(100 * min(p['answered'], p['required']) / p['required']),
        'started': int(timezone.now().timestamp() * 1000),
        'praise': ['Correct!', 'Nice one!', 'Sawa sawa!', 'Great work!', 'Spot on!'][p['answered'] % 5],
    })


# ---------------------------------------------------------------- exams

# Exam covers. Each kind has its own colour: monthly navy, weekly teal, special (tournaments)
# royal purple, custom white, past papers pale blue. See .xcover in app.css.

def _day(d):
    return f'{d:%a} {d.day} {d:%b}'


def _last_day(c):
    return timezone.localtime(c['closes_at']).date() - timedelta(days=1)


def _closes_label(c):
    days = (_last_day(c) - timezone.localdate()).days
    return 'Closes today' if days <= 0 else 'Closes tomorrow' if days == 1 else f'Closes in {days} days'


def _pct(score, total):
    return round(100 * score / total) if total else 0


def _challenge_cover(c):
    monthly = c['kind'] == challenges.MONTHLY
    start, a = c['week_start'], c['attempt']
    if a and a['submitted']:
        ribbon, tone, line = f"Done · {_pct(a['score'], a['total'])}%", 'done', f"{a['score']} of {a['total']}"
        if c['my_rank']:
            line += f" · rank {c['my_rank']}"
    elif a:
        ribbon, tone, line = 'In progress', 'open', 'Finish before the timer runs out'
    elif c['open']:
        ribbon, tone, line = _closes_label(c), 'open', f'Closes {_day(_last_day(c))}'
    else:
        ribbon, tone, line = 'Closed', 'closed', f"{c['players']} took part"
    return {
        'kind': 'monthly' if monthly else 'weekly', 'eyebrow': c['kind_label'],
        'big': start.strftime('%b').upper() if monthly else f'W{start.isocalendar()[1]}',
        'title': c['title'], 'sub': f"{c['curriculum']} syllabus",
        'meta': f"{c['question_count']} questions · {c['time_limit_minutes']} min",
        'ribbon': ribbon, 'tone': tone, 'name': c['title'], 'line': line,
        'url': reverse('web:challenge', args=[c['id']]), 'image': c.get('cover_image'),
    }


def _tournament_cover(s):
    cr = s['current_round']
    if s['status'] == 'live':
        ribbon, tone = 'Live', 'live'
    else:
        ribbon, tone = (f"Starts {_day(timezone.localtime(s['starts_at']))}" if s['starts_at'] else 'Soon'), 'new'
    return {
        'kind': 'special', 'eyebrow': 'Tournament', 'big': f"R{cr['number']}" if cr else 'CUP',
        'title': s['title'], 'sub': s['for_grade'] or f"{s['curriculum']} syllabus",
        'meta': f"{s['rounds']} round{'s' if s['rounds'] != 1 else ''} · {s['entrants']} joined",
        'ribbon': ribbon, 'tone': tone, 'name': s['title'],
        'line': s['my_status'] or (cr['name'] if cr else s['prize'] or 'Knockout rounds'),
        'url': reverse('web:tournament', args=[s['id']]),
    }


def _next_exam(request, cur):
    """The monthly exam to point at: the one open now, or else the next one (they open on the 1st)."""
    from . import home
    now = _challenge_card(request, challenges.MONTHLY)
    if now and now['open'] and not (now['attempt'] and now['attempt']['submitted']):
        return {'open': True, 'card': now, 'closes': _day(_last_day(now))}
    own = CLASS_OF.get(request.profile.grade)
    ch = home.scheduled_monthly(cur, own[1] if cur and own and own[0] == cur.code else None)
    first = challenges.period_start(challenges.MONTHLY)
    opens = ch.week_start if ch else (first + timedelta(days=32)).replace(day=1)
    return {'open': False, 'card': now, 'opens': opens, 'scheduled': ch}


def _monthly_scores(profile, months=6):
    """Average % per month over exams long enough to be graded, oldest first."""
    by_month = {}
    for e in profile.exams.filter(submitted_at__isnull=False, total__gte=grades.MIN_QUESTIONS).order_by('submitted_at'):
        month = timezone.localtime(e.submitted_at).date().replace(day=1)
        by_month.setdefault(month, []).append(100 * e.score / e.total)
    bars = [{'month': m, 'pct': round(sum(v) / len(v)), 'n': len(v)} for m, v in list(by_month.items())[-months:]]
    for bar in bars:
        bar['height'] = round(2.2 * bar['pct'])
    return {'bars': bars, 'since': bars[0]['month'] if bars else None,
            'up': bars[-1]['pct'] - bars[0]['pct'] if len(bars) > 1 else 0}


@profile_required
def exams(request):
    from . import home
    profile = request.profile
    cur = _curriculum_obj(request, profile)
    open_now = [_challenge_cover(c) for c in (_challenge_card(request, challenges.MONTHLY),
                                              _challenge_card(request, challenges.WEEKLY)) if c]
    open_now += [_tournament_cover(s) for s in
                 (tournaments.summary(t, profile) for t in tournaments.visible(profile))
                 if s['status'] != 'finished'][:3]
    practice = []
    if cur:
        past = WeeklyChallenge.objects.filter(
            curriculum=cur, kind=challenges.MONTHLY,
            week_start__lt=challenges.period_start(challenges.MONTHLY)).select_related('curriculum')[:2]
        for ch in past:
            cover = _challenge_cover(challenges.payload(ch, profile))
            cover.update(ribbon='Practise again', tone='new', line='Unranked practice copy')
            practice.append(cover)
    papers = [{'kind': 'paper', 'eyebrow': 'Past paper', 'big': str(p.published_date.year), 'title': p.title,
               'sub': f'{p.get_grade_display()} · {p.subject}', 'meta': 'Read the paper', 'ribbon': '',
               'tone': 'new', 'name': p.title, 'line': p.subject, 'url': reverse('web:reader', args=['papers', p.id])}
              for p in PastPapaer.objects.order_by('-published_date', '-id')[:3]]
    paid = is_paid(request.user)
    history = list(profile.exams.order_by('-started_at')[:10])
    for e in history:
        e.pct = _pct(e.score, e.total)
    return render(request, 'web/exams.html', {
        'next_exam': _next_exam(request, cur), 'scores': _monthly_scores(profile),
        'weak': [t for t in services.weak_topics(profile, cur.code, limit=4, practice_only=not paid)
                 if t.accuracy < 80] if cur else [],
        'paid': paid, 'redo': home.to_redo(profile),
        'nav': 'exams', 'open_now': open_now, 'practice': practice + papers,
        'papers_soon': not papers, 'history': history,
        'build_your_own': {'kind': 'custom', 'eyebrow': 'Custom exam', 'big': 'Mix', 'title': 'Build your own',
                           'sub': 'Pick topics and a length', 'meta': 'Any length · timer optional', 'ribbon': '' if paid else 'Paid plan',
                           'name': 'Custom exam', 'line': 'Shuffled from the question bank',
                           'url': reverse('web:exam_new')},
        'papers_coming': {'kind': 'paper', 'eyebrow': 'Past papers', 'big': 'KCSE', 'title': 'KCSE and KCPE papers',
                          'sub': 'Mathematics', 'meta': 'Being added now', 'ribbon': 'Coming soon', 'tone': 'soon',
                          'name': 'Past papers', 'line': 'Coming soon'},
    })


@profile_required
def challenge_detail(request, challenge_id):
    ch = get_object_or_404(WeeklyChallenge.objects.select_related('curriculum'), id=challenge_id)
    c = challenges.payload(ch, request.profile)
    for row in c['top']:
        row['time'] = _minutes_seconds(row['seconds'])
    topics = list(Topic.objects.filter(questions__id__in=ch.question_ids).distinct()
                  .order_by('grade__order', 'order'))
    return render(request, 'web/challenge.html', {
        'nav': 'exams', 'c': c, 'cover': _challenge_cover(c), 'topics': topics,
        'last_day': _day(_last_day(c)), 'paid': is_paid(request.user),
    })


@profile_required
@require_POST
def challenge_practice(request, challenge_id):
    ch = get_object_or_404(WeeklyChallenge, id=challenge_id)
    if challenges.is_open(ch):
        messages.error(request, 'You can practise this paper once it has closed.')
        return redirect('web:challenge', challenge_id=ch.id)
    if ch.kind == challenges.MONTHLY and not is_paid(request.user):
        return _plan_needed(request, 'Practising old monthly exams, with the answers, is part of a paid plan.')
    try:
        exam = services.exam_from_questions(
            request.profile, ch.question_ids, f'Practice: {ch.title}', ch.time_limit_minutes)
    except LearningError as exc:
        messages.error(request, str(exc))
        return redirect('web:challenge', challenge_id=ch.id)
    return redirect('web:exam', exam_id=exam.id)


@profile_required
def exam_new(request):
    if not is_paid(request.user):
        return _plan_needed(request, 'Building your own test is part of a paid plan.')
    code = _curriculum(request, request.profile)
    topics = [t for t in services.topics_with_progress(request.profile, code) if t.question_count]
    if request.method == 'POST':
        try:
            exam = services.create_exam(
                request.profile, request.POST.getlist('topics'), request.POST.get('count', 10),
                request.POST.get('minutes') or None)
            return redirect('web:exam', exam_id=exam.id)
        except (LearningError, ValueError) as exc:
            messages.error(request, str(exc) if isinstance(exc, LearningError) else 'Check the numbers you entered.')
    return render(request, 'web/exam_new.html', {
        'nav': 'exams', 'topics': topics, 'timers': [('', 'No timer'), ('10', '10 min'), ('20', '20 min'),
                                                      ('30', '30 min'), ('60', '60 min')],
    })


def _owned_exam(request, exam_id):
    return get_object_or_404(Exam, id=exam_id, profile=request.profile)


def _by_topic(items):
    """Right answers per topic in a finished paper, weakest first."""
    rows = {}
    for it in items:
        r = rows.setdefault(it.question.topic_id, {'topic': it.question.topic, 'right': 0, 'total': 0})
        r['right'] += bool(it.is_correct)
        r['total'] += 1
    return sorted(rows.values(), key=lambda r: (r['right'] / r['total'], -r['total']))


@profile_required
def exam(request, exam_id):
    exam = _owned_exam(request, exam_id)
    items = list(exam.items.select_related('question__topic'))
    if exam.submitted_at:
        pct = round(100 * exam.score / exam.total) if exam.total else 0
        rank, players = tournaments.exam_rank(exam)
        review = access.Access(request.profile).can_review(exam)
        feedback.mark_liked(request.profile, [it.question for it in items])
        return render(request, 'web/exam_results.html', {
            'fb': feedback.feedback_of(exam), 'feels': ExamFeedback.Feel.choices,
            'grade': grades.info(exam.grade),
            'nav': 'exams' if exam.kind == Exam.Kind.CUSTOM else 'compete', 'exam': exam, 'pct': pct,
            'review': review, 'items': items if review else [],
            'by_topic': _by_topic(items) if review and exam.kind == Exam.Kind.MONTHLY else [],
            'rank': rank, 'players': players,
            'verdict': ('Excellent work!' if pct >= 70 else
                        'Good effort. Keep practising!' if pct >= 40 else "Let's revise and try again."),
            'tone': 'good' if pct >= 70 else ('ok' if pct >= 40 else 'bad'),
        })
    for it in items:
        it.cname, it.aname, it.label = f'q{it.order}', f'a{it.order}', f'Question {it.order} of {len(items)}'
    deadline = services.exam_deadline(exam)
    return render(request, 'web/exam_take.html', {
        'nav': 'exams' if exam.kind == Exam.Kind.CUSTOM else 'compete', 'exam': exam, 'items': items,
        'deadline_ms': int(deadline.timestamp() * 1000) if deadline else None,
    })


@profile_required
@require_POST
def exam_save(request, exam_id):
    exam = _owned_exam(request, exam_id)
    try:
        data = json.loads(request.body or b'{}')
        services.save_exam_answer(exam, data.get('order'), data.get('selected_index'), data.get('answer', ''))
    except (LearningError, ValueError) as exc:
        return JsonResponse({'detail': str(exc)}, status=400)
    return JsonResponse({'saved': True})


@profile_required
@require_POST
def exam_submit(request, exam_id):
    exam = _owned_exam(request, exam_id)
    if not exam.submitted_at:
        for item in exam.items.all():
            choice = request.POST.get(f'q{item.order}')
            typed = request.POST.get(f'a{item.order}', '')
            if choice is None and not typed:
                continue
            try:
                services.save_exam_answer(exam, item.order, choice, typed)
            except LearningError:
                break  # past the deadline: keep what autosave already stored
        services.submit_exam(exam)
        _celebrate(request, exam.celebrations)
    return redirect('web:exam', exam_id=exam.id)


# ---------------------------------------------------------------- likes, reports and paper feedback

@profile_required
@require_POST
def question_like(request, question_id):
    question = get_object_or_404(engine.approved(), id=question_id)
    want = request.POST.get('liked')
    liked = feedback.toggle_like(request.profile, question, None if want is None else want == '1')
    return JsonResponse({'liked': liked})


@profile_required
@require_POST
def question_report(request, question_id):
    question = get_object_or_404(engine.approved(), id=question_id)
    try:
        feedback.report(request.profile, question, request.POST.get('reason', ''), request.POST.get('note', ''))
    except feedback.FeedbackError as exc:
        return JsonResponse({'detail': str(exc)}, status=400)
    return JsonResponse({'sent': True})


@profile_required
@require_POST
def exam_feedback(request, exam_id):
    exam = _owned_exam(request, exam_id)
    liked = request.POST.get('liked')
    try:
        fb = feedback.exam_feedback(exam, None if liked is None else liked == '1', request.POST.get('feel'))
    except feedback.FeedbackError as exc:
        return JsonResponse({'detail': str(exc)}, status=400)
    return JsonResponse({'liked': fb.liked, 'feel': fb.feel})


# ---------------------------------------------------------------- compete and trophies

def _minutes_seconds(seconds):
    if seconds is None:
        return ''
    return f'{seconds // 60}:{seconds % 60:02d}'


def _podium(card):
    """The top three in podium order (2nd, 1st, 3rd), once three learners have finished."""
    top = card['top'][:3] if card else []
    return [top[1], top[0], top[2]] if len(top) == 3 else []


def _podium_gap(card):
    """How many more right answers would have matched 3rd place, for a learner below it."""
    if not card or not card['my_rank'] or card['my_rank'] <= 3 or len(card['top']) < 3:
        return 0
    return card['top'][2]['score'] - card['attempt']['score']


@profile_required
def compete(request):
    weekly = _challenge_card(request)
    monthly = _challenge_card(request, challenges.MONTHLY)
    which = request.GET.get('ranking', 'weekly')
    ranked = monthly if which == 'monthly' else weekly
    period, scope = request.GET.get('period', 'week'), request.GET.get('scope', 'all')
    board = challenges.xp_board(request.profile, period, scope)
    me_shown = any(r['is_me'] for r in board['rows'])
    cups = [tournaments.summary(t, request.profile) for t in tournaments.visible(request.profile)
            if tournaments.status(t) != 'finished'][:3]
    from . import home
    own = CLASS_OF.get(request.profile.grade)
    cur = _curriculum_obj(request, request.profile)
    code = own[1] if cur and own and own[0] == cur.code else None
    scheduled = home.scheduled_monthly(cur, code)
    schools = home.school_board(request.profile)
    return render(request, 'web/compete.html', {
        'slides': home.slides(request.profile, cur, code, weekly, cups[:2], services.stats_payload(request.profile),
                              _tournament_cover, schools),
        'schools': schools, 'rank': home.rank_neighbours(request.profile),
        'podium': _podium(weekly), 'gap': _podium_gap(weekly),
        'upcoming': home.upcoming(request.profile, weekly, monthly, cups, scheduled),
        'nav': 'compete', 'weekly': weekly, 'monthly': monthly, 'ranked': ranked, 'which': which,
        'board': board, 'me_shown': me_shown, 'cups': cups,
        'periods': challenges.PERIODS.items(), 'scopes': challenges.SCOPES.items(),
    })


@profile_required
@require_POST
def challenge_start(request, challenge_id):
    challenge = get_object_or_404(WeeklyChallenge, id=challenge_id)
    try:
        exam = challenges.start(request.profile, challenge)
    except challenges.ChallengeError as exc:
        messages.error(request, str(exc))
        return redirect('web:compete')
    return redirect('web:exam', exam_id=exam.id)


@profile_required
def tournament_list(request):
    items = [tournaments.summary(t, request.profile) for t in tournaments.visible(request.profile)]
    return render(request, 'web/tournaments.html', {
        'nav': 'compete',
        'live': [i for i in items if i['status'] == 'live'],
        'upcoming': [i for i in items if i['status'] == 'upcoming'],
        'finished': [i for i in items if i['status'] == 'finished'][:12],
    })


def _published_tournament(tournament_id):
    return get_object_or_404(Tournament, id=tournament_id, is_published=True)


@profile_required
def tournament(request, tournament_id):
    t = _published_tournament(tournament_id)
    data = tournaments.detail(t, request.profile)
    _celebrate(request, services.trophy_celebrations(achievements.pop_unseen(request.profile)))
    for r in data['round_list']:
        if r['attempt']:
            r['attempt']['time'] = _minutes_seconds(r['attempt']['seconds'])
    if data['board']:
        for row in data['board']['rows']:
            row['time'] = _minutes_seconds(row['seconds'])
    return render(request, 'web/tournament.html', {'nav': 'compete', 't': data})


@profile_required
@require_POST
def tournament_join(request, tournament_id):
    t = _published_tournament(tournament_id)
    try:
        tournaments.join(t, request.profile)
        messages.success(request, f"You're in! Good luck in {t.title}.")
    except tournaments.TournamentError as exc:
        messages.error(request, str(exc))
    return redirect('web:tournament', tournament_id=t.id)


@profile_required
@require_POST
def tournament_round_start(request, tournament_id, number):
    t = _published_tournament(tournament_id)
    rnd = get_object_or_404(TournamentRound, tournament=t, number=number)
    try:
        exam = tournaments.start_round(rnd, request.profile)
    except tournaments.TournamentError as exc:
        messages.error(request, str(exc))
        return redirect('web:tournament', tournament_id=t.id)
    return redirect('web:exam', exam_id=exam.id)


@profile_required
def trophies(request):
    _celebrate(request, services.trophy_celebrations(achievements.check(request.profile)))  # earned before trophies existed
    items = achievements.catalogue(request.profile)
    groups = {}
    for t in items:
        t['pct'] = round(100 * (t['progress'] or 0) / t['target']) if t['target'] else 0
        groups.setdefault(t['group'], []).append(t)
    earned = sum(1 for t in items if t['earned'])
    return render(request, 'web/trophies.html', {
        'nav': 'compete', 'groups': groups.items(), 'earned': earned, 'total': len(items),
        'shelf': achievements.grade_shelf(request.profile), 'next_trophy': _next_trophy(request.profile),
        'pct': round(100 * earned / len(items)) if items else 0,
    })


# ---------------------------------------------------------------- library

CATALOG = {'books': Book, 'papers': PastPapaer}


@profile_required
def library(request, kind='books'):
    model = CATALOG.get(kind) or Book
    items = model.objects.all().order_by('-published_date', '-id') if model is PastPapaer else \
        model.objects.all().order_by('-id')
    grade = request.GET.get('grade') or ''
    term = request.GET.get('q', '').strip()
    if grade:
        items = items.filter(grade=grade)
    if term:
        query = Q(title__icontains=term) | Q(subject__icontains=term)
        if model is Book:
            query |= Q(author__icontains=term)
        items = items.filter(query)
    saved = set(UserBook.objects.filter(profile=request.profile).values_list('book_id', flat=True))
    return render(request, 'web/library.html', {
        'nav': 'library', 'kind': kind, 'items': items, 'grades': GRADE_CHOICES,
        'grade': grade, 'term': term, 'saved': saved,
    })


@profile_required
def shelf(request):
    items = UserBook.objects.filter(profile=request.profile).select_related('book').order_by('-id')
    return render(request, 'web/shelf.html', {
        'nav': 'library', 'items': items, 'saved': {i.book_id for i in items}})


@profile_required
@require_POST
def toggle_shelf(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    item = UserBook.objects.filter(profile=request.profile, book=book).first()
    if item:
        item.delete()
        messages.success(request, f'Removed "{book.title}" from your shelf.')
    else:
        UserBook.objects.create(profile=request.profile, user=request.user, book=book)
        messages.success(request, f'Saved "{book.title}" to your shelf.')
    return redirect(_safe_next(request, reverse('web:library')))


@profile_required
def reader(request, kind, item_id):
    model = CATALOG.get(kind)
    if model is None:
        raise Http404
    item = get_object_or_404(model, id=item_id)
    can_read, shapes, broken = _can_read(request.user), [], False
    if can_read:
        try:
            shapes = [round(1000 * ratio) for ratio in pages.shapes(item)]
        except Http404:
            broken = True
    return render(request, 'web/reader.html', {
        'nav': 'library', 'kind': kind, 'item': item, 'can_read': can_read, 'pages': shapes, 'broken': broken,
    })


SAVER = 'data_saver'


def _saves_data(request):
    """The Settings switch; until it is touched, the browser's own data saver decides."""
    choice = request.COOKIES.get(SAVER)
    return choice == 'on' if choice else request.headers.get('Save-Data', '').lower() == 'on'


@signed_in
@require_POST
def set_data_saver(request):
    res = redirect(reverse('web:account') + '#data')
    res.set_cookie(SAVER, 'on' if request.POST.get('saver') == 'on' else 'off', max_age=365 * 24 * 3600,
                   samesite='Lax', secure=not settings.DEBUG, httponly=True)
    return res


@profile_required
def book_page(request, kind, item_id, number):
    """One page as a picture. The PDF itself is never sent, so there is nothing to download."""
    model = CATALOG.get(kind)
    if model is None or not _can_read(request.user):
        raise Http404
    return pages.response(get_object_or_404(model, id=item_id), number, request.user, small=_saves_data(request))


# ---------------------------------------------------------------- community (Q&A)

@profile_required
def community(request):
    form = AskForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        q = form.save(commit=False)
        q.inquirer = request.profile
        q.save()
        messages.success(request, 'Your question is posted.')
        return redirect('web:question', question_id=q.id)
    questions = (AskQuestion.objects.select_related('inquirer').annotate(answer_count=Count('answers'))
                 .order_by('-created_at'))
    subject = request.GET.get('subject', '')
    if subject:
        questions = questions.filter(subject__iexact=subject)
    subjects = AskQuestion.objects.values_list('subject', flat=True).distinct().order_by('subject')
    return render(request, 'web/community.html', {
        'nav': 'community', 'questions': questions[:100], 'form': form,
        'subjects': subjects, 'subject': subject,
    })


@profile_required
def question(request, question_id):
    q = get_object_or_404(AskQuestion.objects.select_related('inquirer'), id=question_id)
    form = AnswerForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        a = form.save(commit=False)
        a.question, a.responder = q, request.profile
        a.save()
        messages.success(request, 'Thanks for answering!')
        return redirect('web:question', question_id=q.id)
    return render(request, 'web/question.html', {
        'nav': 'community', 'q': q, 'answers': q.answers.select_related('responder').order_by('created_at'),
        'form': form,
    })


# ---------------------------------------------------------------- account and plans

@profile_required
def account(request):
    return render(request, 'web/account.html', {
        'nav': 'account', 'payment': active_payment(request.user), 'access': access.Access(request.profile),
        'profiles': request.user.user_profiles.all().order_by('id'),
        'stats': services.stats_payload(request.profile),
        'goals': [(5, 'Casual'), (10, 'Regular'), (20, 'Serious'), (40, 'Intense')],
        'curricula': Curriculum.objects.filter(is_active=True),
        'syllabus': _curriculum(request, request.profile), 'saves_data': _saves_data(request),
    })


@signed_in
def plans(request):
    if request.method == 'POST':
        plan = get_object_or_404(SubscriptionPlan, id=request.POST.get('plan'))
        payment = Payment.objects.create(user=request.user, plan=plan, amount=plan.price,
                                         reference=new_reference())
        url, error = paystack_initialize(request.user.email, plan.price, payment.reference,
                                         request.build_absolute_uri(reverse('web:plans_verify')))
        if error:
            payment.delete()
            messages.error(request, error)
        else:
            return redirect(url)
    return render(request, 'web/plans.html', {
        'nav': 'account', 'plans': SubscriptionPlan.objects.all().order_by('price'),
        'payment': active_payment(request.user), 'profile': active_profile(request),
        'free_features': access.FREE_FEATURES, 'paid_features': access.PAID_FEATURES,
    })


@signed_in
def plans_verify(request):
    reference = request.GET.get('reference') or request.GET.get('trxref')
    payment = get_object_or_404(Payment, reference=reference, user=request.user)
    if payment.verified:
        messages.success(request, 'Your plan is active.')
    elif tx := paystack_verify(payment):
        activate(payment, tx)
        messages.success(request, f'Payment received. Your {payment.plan.name if payment.plan else ""} plan is active!')
    else:
        messages.error(request, 'We could not confirm that payment yet. If you were charged, try again in a minute.')
        return redirect('web:plans')
    return redirect('web:profiles' if active_profile(request) is None else 'web:account')


# ---------------------------------------------------------------- question review (staff)

def staff_required(view):
    @wraps(view)
    def inner(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(_signin_url(request))
        if not request.user.is_staff:
            raise Http404
        return view(request, *args, **kwargs)
    return inner


REVIEW_STATUSES = [('draft', 'To review'), ('approved', 'Approved'), ('rejected', 'Rejected')]


@staff_required
def review(request):
    """Read questions with the maths rendered, then approve or reject them."""
    status = request.GET.get('status', 'draft')
    status = status if status in dict(REVIEW_STATUSES) or status == 'reported' else 'draft'
    reported = status == 'reported'
    curriculum = request.GET.get('curriculum', '')
    topic_id = request.GET.get('topic', '')
    open_reports = Q(reports__status=QuestionReport.Status.OPEN)
    base = (Question.objects.filter(open_reports).annotate(n_reports=Count('reports', filter=open_reports))
            if reported else Question.objects.filter(status=status))
    qs = (base
          .select_related('topic__grade', 'topic__curriculum', 'step').order_by('topic__curriculum', 'topic__grade__order', 'topic__order', 'step__order', 'id'))
    if curriculum:
        qs = qs.filter(topic__curriculum__code=curriculum)
    if topic_id.isdigit():
        qs = qs.filter(topic_id=topic_id)
    if reported:
        qs = qs.order_by('-n_reports', 'id')
    page = Paginator(qs, 15).get_page(request.GET.get('page'))
    if reported:
        mine = {}
        for r in QuestionReport.objects.filter(question__in=page.object_list, status=QuestionReport.Status.OPEN):
            mine.setdefault(r.question_id, []).append(r)
        for q in page.object_list:
            q.open_reports = mine.get(q.id, [])
    counts = dict(Question.objects.values_list('status').annotate(n=Count('id')).values_list('status', 'n'))
    counts['reported'] = Question.objects.filter(open_reports).distinct().count()
    in_tab = Q(questions__reports__status=QuestionReport.Status.OPEN) if reported else Q(questions__status=status)
    topics = (Topic.objects.filter(in_tab).select_related('grade', 'curriculum')
              .annotate(n=Count('questions', filter=in_tab, distinct=True)).order_by('curriculum', 'grade__order', 'order'))
    if curriculum:
        topics = topics.filter(curriculum__code=curriculum)
    return render(request, 'web/review.html', {
        'nav': 'review', 'page': page, 'status': status, 'curriculum': curriculum, 'topic_id': topic_id,
        'statuses': [(k, label, counts.get(k, 0)) for k, label in REVIEW_STATUSES + [('reported', 'Reported')]],
        'curricula': Curriculum.objects.filter(is_active=True), 'topics': topics.distinct(),
        'query': request.GET.urlencode(), 'levels': thinking.CHOICES,
    })


@staff_required
@require_POST
def review_level(request):
    """Change one question's thinking level (from the review page, without reloading)."""
    level = request.POST.get('level')
    if level not in thinking.LEVELS:
        return JsonResponse({'detail': 'Unknown thinking level.'}, status=400)
    n = Question.objects.filter(id=request.POST.get('id')).update(thinking_level=level)
    return JsonResponse({'saved': bool(n)})


@staff_required
@require_POST
def review_decide(request):
    decision = request.POST.get('decision')
    new = {'approve': Question.Status.APPROVED, 'reject': Question.Status.REJECTED,
           'draft': Question.Status.DRAFT}.get(decision)
    ids = [i for i in request.POST.getlist('ids') if i.isdigit()]
    if decision in ('fixed', 'dismiss') and ids:
        status = QuestionReport.Status.FIXED if decision == 'fixed' else QuestionReport.Status.DISMISSED
        n = feedback.resolve(ids, status, request.user)
        messages.success(request, f'{n} report{"s" if n != 1 else ""} closed.')
    elif new and ids:
        n = Question.objects.filter(id__in=ids).update(status=new, reviewed_by=request.user,
                                                         reviewed_at=timezone.now())
        word = {'approve': 'approved', 'reject': 'rejected', 'draft': 'moved back to review'}[decision]
        messages.success(request, f'{n} question{"s" if n != 1 else ""} {word}.')
    back = request.POST.get('back', '')
    return redirect(f"{reverse('web:review')}?{back}" if back else reverse('web:review'))
