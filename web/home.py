"""What the home screen shows: the billboard slides, what's coming up, where the learner
ranks this week, and how their school is doing. Everything here comes from real data."""
from datetime import timedelta

from django.db.models import Count, Min, Q, Sum
from django.urls import reverse
from django.utils import timezone

from learning import access, challenges, engine, services
from learning.models import Announcement, BillboardReaction, DailyActivity, ExamReminder, Question, Step, StepProgress, Topic, WeeklyChallenge
from userauths.models import Profile

MIN_SCHOOL = 5          # a school shows on boards once this many of its learners took part
MAX_SLIDES = 6
REACTIONS = [('clap', 'Clap'), ('fire', 'Fire'), ('heart', 'Heart')]


def _days(d):
    n = (d - timezone.localdate()).days
    return 'today' if n <= 0 else 'tomorrow' if n == 1 else f'in {n} days'


# ---------------------------------------------------------------- hero and topics

NUMBERS = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten']


def _ready_steps(cur):
    """Maths levels that have questions to answer, in syllabus order."""
    return (Step.objects.filter(topic__curriculum=cur, topic__subject__slug='mathematics',
                                questions__status=Question.Status.APPROVED)
            .select_related('topic__grade').distinct().order_by('topic__grade__order', 'topic__order', 'topic_id', 'order'))


def study_class(cur, grade_code):
    """The class whose topics to show: the learner's own once it has levels, else the closest one below
    it to revise, else the closest above. None shows every class."""
    if not cur or not grade_code:
        return None
    grades = {g.code: g for g in cur.grades.all()}
    own = grades.get(grade_code)
    ready = {s.topic.grade_id for s in _ready_steps(cur)}
    ready = [g for g in grades.values() if g.id in ready]
    if own is None or not ready or own in ready:
        return own
    return min(ready, key=lambda g: (g.order > own.order, abs(g.order - own.order)))


def next_up(profile, cur, grade_code):
    """The one level to do next: carry on with the last topic, else the first open level not yet mastered.
    'choose' marks a level that opens once its topic is picked as the free one. None when nothing is left."""
    if not cur:
        return None
    allowed = access.Access(profile)
    point = services.continue_point(profile, 'mathematics', cur.code)
    if point and point['step'].questions.filter(status=Question.Status.APPROVED).exists():
        if allowed.allows(point['step']):
            return {**point, 'choose': False}
        if allowed.free_topic is None:
            return {**point, 'choose': True}
    mastered = set(StepProgress.objects.filter(profile=profile, mastered_at__isnull=False).values_list('step_id', flat=True))
    here = study_class(cur, grade_code)
    steps, topics = list(_ready_steps(cur)), {}
    if here:
        steps = [s for s in steps if s.topic.grade_id == here.id]
    for s in steps:
        topics.setdefault(s.topic_id, []).append(s)
    ordered = list(topics.values())
    if allowed.free_topic:  # finish the chosen topic before starting others
        ordered.sort(key=lambda group: group[0].topic_id != allowed.free_topic.id)
    for group in ordered:
        step = next((s for s in group if s.id not in mastered), None)
        if step is None or not allowed.allows(step):
            continue
        status = engine.step_status(profile, step, mastered)
        if status['state'] == 'locked':
            continue
        every = list(step.topic.steps.order_by('order'))
        return {'topic': step.topic, 'step': step, 'number': every.index(step) + 1, 'total': len(every),
                'mastered': sum(1 for s in every if s.id in mastered), 'choose': False,
                'answered': min(status['answered'], status['required']), 'required': status['required']}
    return None


def hero(profile, point):
    """The headline: how far the learner is from the next level (see next_up)."""
    if point is None:
        return None
    st = engine.step_status(profile, point['step'])
    left = point['required'] - point['answered']
    right = round(st['accuracy'] * st['answered'] / 100)
    # "2 questions from level 4" only when getting the rest right really would do it
    reachable = left > 0 and 100 * (right + left) >= st['target_accuracy'] * point['required']
    last = point['number'] == point['total']
    return {
        'step': point['step'], 'topic': point['topic'], 'number': point['number'], 'total': point['total'],
        'choose': point['choose'], 'answered': point['answered'], 'required': point['required'],
        'accuracy': st['accuracy'], 'target': st['target_accuracy'],
        'count': (NUMBERS[left] if left < len(NUMBERS) else str(left)) if reachable else '', 'left': left,
        'goal': 'mastery' if last else f"level {point['number'] + 1}", 'last': last,
        'segs': [i < point['answered'] for i in range(point['required'])],
    }


# ---------------------------------------------------------------- rank and schools

def _week_points(grade):
    """XP this week for every learner in a class: {profile_id: xp}."""
    rows = (DailyActivity.objects.filter(date__gte=challenges.week_start(), profile__grade=grade)
            .values('profile_id').annotate(xp=Sum('xp')).filter(xp__gt=0))
    return {r['profile_id']: r['xp'] for r in rows}


def rank_neighbours(profile):
    """The learner's place this week among their class, with the people just above and below."""
    points = _week_points(profile.grade)
    order = sorted(points.items(), key=lambda kv: (-kv[1], kv[0]))
    pos = next((i for i, (pid, _) in enumerate(order) if pid == profile.id), None)
    if pos is None:
        return {'rank': None, 'players': len(order), 'rows': [], 'gap': None}
    window = order[max(0, pos - 1):pos + 2]
    people = Profile.objects.select_related('school_ref').in_bulk([pid for pid, _ in window])
    rows = [{'rank': order.index((pid, xp)) + 1, 'name': challenges.display_name(people[pid]),
             'school': people[pid].public_school, 'xp': xp, 'is_me': pid == profile.id} for pid, xp in window]
    above = order[pos - 1] if pos else None
    gap = {'name': challenges.display_name(people[above[0]]), 'xp': above[1] - order[pos][1] + 1} if above else None
    return {'rank': pos + 1, 'players': len(order), 'rows': rows, 'gap': gap}


def school_board(profile, limit=5):
    """Schools in the learner's class this week, by average XP per learner (fair to small schools).
    Only approved schools with MIN_SCHOOL or more learners taking part are ranked."""
    points = _week_points(profile.grade)
    people = (Profile.objects.filter(id__in=points, school_ref__approved=True)
              .values_list('id', 'school_ref_id', 'school_ref__name'))
    totals = {}
    for pid, sid, name in people:
        t = totals.setdefault(sid, {'id': sid, 'name': name, 'xp': 0, 'n': 0})
        t['xp'] += points[pid]
        t['n'] += 1
    ranked = [t for t in totals.values() if t['n'] >= MIN_SCHOOL]
    for t in ranked:
        t['avg'] = round(t['xp'] / t['n'])
    ranked.sort(key=lambda t: (-t['avg'], t['name']))
    for i, t in enumerate(ranked, start=1):
        t['rank'] = i
        t['mine'] = t['id'] == profile.school_ref_id
    rows = ranked[:limit]
    mine = next((t for t in ranked if t['mine']), None)
    if mine and mine not in rows:
        rows.append(mine)
    return {'rows': rows, 'mine': mine, 'schools': len(ranked)}


# ---------------------------------------------------------------- coming up

def upcoming(profile, weekly, monthly, cups, scheduled):
    """The next few dated events, soonest first."""
    today = timezone.localdate()
    out = []
    for c in (weekly, monthly):
        if c and c['open']:
            last = timezone.localtime(c['closes_at']).date() - timedelta(days=1)
            done = c['attempt'] and c['attempt']['submitted']
            sub = f"You scored {c['attempt']['score']}/{c['attempt']['total']}" if done else \
                f"{c['question_count']} questions · not taken yet"
            out.append({'date': last, 'title': f"{c['title']} closes", 'sub': sub, 'tone': c['kind']})
    nxt = challenges.week_start() + timedelta(days=7)
    out.append({'date': nxt, 'title': 'Next weekly challenge opens', 'sub': 'Monday', 'tone': 'weekly'})
    if scheduled:
        out.append({'date': scheduled.week_start, 'title': f'{scheduled.title} opens',
                    'sub': f'{len(scheduled.question_ids)} questions · {scheduled.time_limit_minutes} min',
                    'tone': 'monthly'})
    for s in cups:
        r = s['current_round']
        if r and r['state'] == 'upcoming':
            out.append({'date': timezone.localtime(r['opens_at']).date(), 'title': f"{s['title']}: {r['name']}",
                        'sub': f"Tournament · {s['entrants']} players", 'tone': 'special'})
    out = [e for e in out if e['date'] >= today]
    out.sort(key=lambda e: e['date'])
    return out[:4]


# ---------------------------------------------------------------- the exam board

def exam_board(profile, cur, monthly, scheduled):
    """The next monthly exam: the open one until the learner finishes it, then the one coming.
    `remind_on` is the day a reminder email would go out, None when it is too late for one."""
    today = timezone.localdate()
    done = monthly and monthly['attempt'] and monthly['attempt']['submitted']
    if monthly and monthly['open'] and not done:
        last = timezone.localtime(monthly['closes_at']).date() - timedelta(days=1)
        started = bool(monthly['attempt'])
        # the day before it closes; on that day, the last morning
        remind_on = next((d for d in (last - timedelta(days=1), last) if d > today), None)
        board = {'moment': ExamReminder.Moment.CLOSES, 'open': True, 'started': started, 'title': monthly['title'],
                 'date': last, 'when': _closes(monthly), 'questions': monthly['question_count'],
                 'minutes': monthly['time_limit_minutes'], 'challenge_id': monthly['id'],
                 'exam_id': monthly['attempt']['exam_id'] if started else None,
                 'remind_on': None if started else remind_on}
    elif scheduled or monthly:
        # with no paper set by staff, the app makes one on the 1st of next month
        first = challenges.period_end(challenges.MONTHLY, challenges.period_start(challenges.MONTHLY))
        paper = scheduled if scheduled and scheduled.week_start == first else None
        size, minutes, _ = challenges.FORMAT[challenges.MONTHLY]
        board = {'moment': ExamReminder.Moment.OPENS, 'open': False, 'started': False,
                 'title': paper.title if paper else f'{first:%B %Y} exam', 'date': first, 'when': f'opens {_days(first)}',
                 'questions': len(paper.question_ids) if paper else size,
                 'minutes': paper.time_limit_minutes if paper else minutes,
                 'challenge_id': paper.id if paper else None, 'exam_id': None, 'remind_on': first}
    else:
        return None
    board['reminder'] = ExamReminder.objects.filter(profile=profile, moment=board['moment'],
                                                    event_on=board['date']).first()
    return board


def toggle_reminder(profile, board):
    """Set or remove the reminder for the exam on the board. Returns the new one, or None if removed."""
    if board['reminder']:
        board['reminder'].delete()
        return None
    return ExamReminder.objects.get_or_create(
        profile=profile, moment=board['moment'], event_on=board['date'],
        defaults={'title': board['title'], 'remind_on': board['remind_on'], 'challenge_id': board['challenge_id']})[0]


# ---------------------------------------------------------------- the billboard

def reactions_for(key, profile):
    counts = dict(BillboardReaction.objects.filter(key=key).values('emoji').annotate(n=Count('id'))
                  .values_list('emoji', 'n'))
    mine = set(BillboardReaction.objects.filter(key=key, profile=profile).values_list('emoji', flat=True))
    return [{'emoji': e, 'label': label, 'n': counts.get(e, 0), 'on': e in mine} for e, label in REACTIONS]


def toggle_reaction(profile, key, emoji):
    if emoji not in dict(REACTIONS) or not key.startswith('winners:'):
        raise ValueError('Unknown reaction')
    mine = BillboardReaction.objects.filter(profile=profile, key=key, emoji=emoji)
    if mine.exists():
        mine.delete()
    else:
        BillboardReaction.objects.get_or_create(profile=profile, key=key, emoji=emoji)
    return reactions_for(key, profile)


def slides(profile, cur, grade_code, weekly, cups, stats, cup_cover_of, schools):
    """Billboard slides: news, most important first. Exams have their own board (exam_board)."""
    out = []
    today = timezone.localdate()
    # 1. last week's winners, with reactions
    if cur and weekly:
        prev = (WeeklyChallenge.objects.filter(curriculum=cur, kind=challenges.WEEKLY, grade__isnull=True,
                                               week_start__lt=weekly['week_start'])
                .order_by('-week_start').first())
        if prev:
            board = challenges.challenge_board(prev, profile, limit=3)
            top = [r for r in board['rows'] if r['score']]
            if len(top) >= 3:
                key = f'winners:{prev.id}'
                order = [top[1], top[0], top[2]]  # podium: 2nd, 1st, 3rd
                out.append({'kind': 'winners', 'theme': 'yellow', 'badge': f'{prev.title} · {cur.short_name}',
                            'title': 'Top of the class', 'podium': order, 'key': key,
                            'reactions': reactions_for(key, profile)})
    # 2. schools battle
    rows = schools['rows']
    if len(rows) >= 2:
        lead, mine = rows[0], schools['mine']
        if mine and mine['rank'] == 1:
            title = f"{mine['name']} leads. That's your school!"
        elif mine:
            title = f"{lead['name']} leads. Your school is {_ordinal(mine['rank'])}."
        else:
            title = f"{lead['name']} leads this week."
        top = max(r['avg'] for r in rows) or 1
        out.append({'kind': 'schools', 'theme': 'coral', 'badge': f'{profile.grade} · this week', 'title': title,
                    'text': 'Schools are ranked by average XP per learner, so every question you answer counts.',
                    'bars': [{**r, 'pct': round(100 * r['avg'] / top)} for r in rows[:3]]})
    # 3. tournaments
    for s in cups[:1]:
        r = s['current_round']
        badge = f"{r['name']} · {'open now' if r['state'] == 'open' else _days(timezone.localtime(r['opens_at']).date())}" \
            if r else 'Tournament'
        out.append({'kind': 'exam', 'theme': 'purple', 'badge': badge, 'title': s['title'],
                    'text': f"{s['entrants']} players. {s['prize'] or 'Win trophies and XP.'}",
                    'button': {'label': 'See the draw' if s['joined'] else 'Join', 'url': reverse('web:tournament', args=[s['id']])},
                    'cover': cup_cover_of(s)})
    # 4. staff announcements
    ann = Announcement.objects.filter(is_active=True, starts_on__lte=today, ends_on__gte=today)
    ann = ann.filter(Q(curriculum=cur) | Q(curriculum__isnull=True)) if cur else ann.filter(curriculum__isnull=True)
    for a in ann[:2]:
        out.append({'kind': 'announcement', 'theme': a.colour, 'badge': 'From the StudyArena team', 'title': a.title,
                    'text': a.text, 'image': a.image.url if a.image else None,
                    'button': {'label': a.button_label, 'url': a.url} if a.button_label and a.url else None})
    # 5. just for you
    if stats['streak'] >= 2 and not stats['active_today'] and timezone.localtime().hour >= 15:
        out.append({'kind': 'personal', 'theme': 'lilac', 'badge': 'Your streak',
                    'title': f"Your {stats['streak']}-day streak ends tonight",
                    'text': 'Answer one question to keep it going.',
                    'button': {'label': 'Answer 1 question', 'url': reverse('web:learn')}})
    if cur:
        mine = Question.objects.filter(topic__curriculum=cur, status='approved')
        if grade_code:
            mine = mine.filter(topic__grade__code=grade_code)
        fresh = (mine.values('topic')
                 .annotate(first=Min('created_at')).filter(first__date__gte=today - timedelta(days=14))
                 .order_by('-first').values_list('topic', flat=True)[:1])
        new = Topic.objects.select_related('grade', 'subject').filter(id__in=list(fresh)).first()
        if new and grade_code and new.grade.code != grade_code:
            new = None  # only news for the learner's own class
        if new:
            out.append({'kind': 'personal', 'theme': 'mint', 'badge': 'New on StudyArena',
                        'title': f'{new.name} is here for {new.grade.name}',
                        'text': f'Short notes and levels to climb, in {new.subject.name}.',
                        'button': {'label': 'Open the topic', 'url': reverse('web:topic', args=[new.id])}})
    return out[:MAX_SLIDES]


def _closes(c):
    last = timezone.localtime(c['closes_at']).date() - timedelta(days=1)
    n = (last - timezone.localdate()).days
    return 'closes tonight' if n <= 0 else 'closes tomorrow' if n == 1 else f'closes in {n} days'


def _ordinal(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def scheduled_monthly(cur, grade_code):
    """A monthly exam an admin set for a later month, if any."""
    if not cur:
        return None
    qs = WeeklyChallenge.objects.filter(curriculum=cur, kind=challenges.MONTHLY,
                                        week_start__gt=challenges.period_start(challenges.MONTHLY))
    qs = qs.filter(Q(grade__code=grade_code) | Q(grade__isnull=True)) if grade_code else qs.filter(grade__isnull=True)
    return qs.order_by('week_start').first()


def to_redo(profile):
    """Questions answered wrong lately and not put right since: at most five, from levels the plan opens."""
    allowed = access.Access(profile)
    since = timezone.now() - timedelta(days=14)
    wrong = dict.fromkeys(profile.attempts.filter(created_at__gte=since, is_correct=False, question__status='approved')
                          .order_by('-created_at').values_list('question_id', flat=True))
    right_later = set(profile.attempts.filter(created_at__gte=since, is_correct=True).values_list('question_id', flat=True))
    ids = [q for q in wrong if q not in right_later]
    if not allowed.paid:
        found = Question.objects.select_related('step').in_bulk(ids)
        ids = [q for q in ids if found[q].step and allowed.allows(found[q].step)]
    return ids[:5]
