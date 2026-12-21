"""What the home screen shows: the billboard slides, what's coming up, where the learner
ranks this week, and how their school is doing. Everything here comes from real data."""
from datetime import timedelta

from django.db.models import Count, Min, Q, Sum
from django.urls import reverse
from django.utils import timezone

from learning import challenges, services, tournaments
from learning.models import Announcement, BillboardReaction, DailyActivity, Question, Topic, WeeklyChallenge
from userauths.models import Profile

MIN_SCHOOL = 5          # a school shows on boards once this many of its learners took part
MAX_SLIDES = 6
REACTIONS = [('clap', 'Clap'), ('fire', 'Fire'), ('heart', 'Heart')]


def _days(d):
    n = (d - timezone.localdate()).days
    return 'today' if n <= 0 else 'tomorrow' if n == 1 else f'in {n} days'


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


def slides(profile, cur, grade_code, weekly, monthly, scheduled, cups, stats, cover_of, cup_cover_of, schools):
    """Billboard slides, most important first. cover_of / cup_cover_of draw exam covers."""
    out = []
    today = timezone.localdate()
    # 1. the monthly exam: open now, or set for a later date
    if monthly and monthly['open'] and not (monthly['attempt'] and monthly['attempt']['submitted']):
        out.append({'kind': 'exam', 'theme': 'navy', 'badge': 'Monthly exam · ' + _closes(monthly),
                    'title': monthly['title'],
                    'text': f"{monthly['question_count']} questions · {monthly['time_limit_minutes']} minutes · "
                            f"the same paper for every learner in your class.",
                    'note': _players(monthly['players'], 'taken it'),
                    'button': {'label': 'Continue' if monthly['attempt'] else 'See the paper',
                               'url': reverse('web:challenge', args=[monthly['id']])},
                    'cover': cover_of(monthly)})
    elif scheduled:
        out.append({'kind': 'exam', 'theme': 'navy', 'badge': f'Monthly exam · opens {_days(scheduled.week_start)}',
                    'title': scheduled.title,
                    'text': f'{len(scheduled.question_ids)} questions · {scheduled.time_limit_minutes} minutes. '
                            f'Opens {scheduled.week_start:%A} {scheduled.week_start.day} {scheduled.week_start:%B}.',
                    'note': 'Same paper for every learner in your class',
                    'button': None, 'cover': {'kind': 'monthly', 'eyebrow': 'Monthly exam',
                                              'big': scheduled.week_start.strftime('%b').upper(),
                                              'title': scheduled.title, 'sub': cur.short_name if cur else '',
                                              'meta': f'{len(scheduled.question_ids)} questions',
                                              'ribbon': 'Coming soon', 'tone': 'soon'}})
    # 2. this week's challenge, if not done
    if weekly and weekly['open'] and not (weekly['attempt'] and weekly['attempt']['submitted']):
        out.append({'kind': 'exam', 'theme': 'teal', 'badge': 'Weekly challenge · ' + _closes(weekly),
                    'title': weekly['title'],
                    'text': f"{weekly['question_count']} questions · {weekly['time_limit_minutes']} minutes · one try, ranked.",
                    'note': _players(weekly['players'], 'taken it'),
                    'button': {'label': 'Continue' if weekly['attempt'] else 'Start now',
                               'url': reverse('web:challenge', args=[weekly['id']])},
                    'cover': cover_of(weekly)})
    # 3. last week's winners, with reactions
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
                for r, h in zip(order, ('62px', '80px', '46px')):
                    r['height'] = h
                    r['initial'] = r['name'][1:2].upper()
                out.append({'kind': 'winners', 'theme': 'yellow', 'badge': f'{prev.title} · {cur.short_name}',
                            'title': 'Top of the class', 'podium': order, 'key': key,
                            'reactions': reactions_for(key, profile)})
    # 4. schools battle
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
    # 5. tournaments
    for s in cups[:1]:
        r = s['current_round']
        badge = f"{r['name']} · {'open now' if r['state'] == 'open' else _days(timezone.localtime(r['opens_at']).date())}" \
            if r else 'Tournament'
        out.append({'kind': 'exam', 'theme': 'purple', 'badge': badge, 'title': s['title'],
                    'text': f"{s['entrants']} players. {s['prize'] or 'Win trophies and XP.'}",
                    'button': {'label': 'See the draw' if s['joined'] else 'Join', 'url': reverse('web:tournament', args=[s['id']])},
                    'cover': cup_cover_of(s)})
    # 6. staff announcements
    ann = Announcement.objects.filter(is_active=True, starts_on__lte=today, ends_on__gte=today)
    ann = ann.filter(Q(curriculum=cur) | Q(curriculum__isnull=True)) if cur else ann.filter(curriculum__isnull=True)
    for a in ann[:2]:
        out.append({'kind': 'announcement', 'theme': a.colour, 'badge': 'From the StudyArena team', 'title': a.title,
                    'text': a.text, 'image': a.image.url if a.image else None,
                    'button': {'label': a.button_label, 'url': a.url} if a.button_label and a.url else None})
    # 7. just for you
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


def _players(n, what):
    return f'{n:,} learner{"s" if n != 1 else ""} {"have" if n != 1 else "has"} {what}' if n else 'Be the first to take it'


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


def recommended(profile, cur):
    """A short test on the weakest topic, and wrong answers to redo."""
    out = {}
    weak = services.weak_topics(profile, cur, limit=1)
    if weak:
        out['weak'] = weak[0]
    since = timezone.now() - timedelta(days=14)
    wrong = dict.fromkeys(profile.attempts.filter(created_at__gte=since, is_correct=False, question__status='approved')
                          .order_by('-created_at').values_list('question_id', flat=True))
    right_later = set(profile.attempts.filter(created_at__gte=since, is_correct=True).values_list('question_id', flat=True))
    out['redo'] = [q for q in wrong if q not in right_later][:5]
    return out
