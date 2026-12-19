"""Tournaments: knockout competitions in rounds.

An admin creates a tournament with its rounds (or uses `manage.py
create_tournament`). Learners join until the first round closes, then sit each
round once, inside its window. When a round closes, the best `advance`
learners go through and everyone else is out. The final decides the winner.

Nothing runs in the background: rounds are settled the first time anyone
looks at the tournament after a round has closed.
"""
from django.db import IntegrityError, transaction
from django.utils import timezone

from . import achievements, engine
from .challenges import board_row, pick_questions
from .models import DailyActivity, Exam, ExamQuestion, LearnerStats, Tournament, TournamentEntry


class TournamentError(Exception):
    """A request the rules refuse, with a message for the learner."""


# ---------------------------------------------------------------- state

def rounds(tournament):
    return list(tournament.rounds.all())


def round_state(rnd, now=None):
    now = now or timezone.now()
    if now < rnd.opens_at:
        return 'upcoming'
    return 'open' if now < rnd.closes_at else 'closed'


def status(tournament, now=None):
    """upcoming (joining open), live, or finished."""
    now = now or timezone.now()
    rs = rounds(tournament)
    if not rs:
        return 'upcoming'
    if now < rs[0].opens_at:
        return 'upcoming'
    if now >= rs[-1].closes_at:
        return 'finished'
    return 'live'


def joining_open(tournament, now=None):
    rs = rounds(tournament)
    return bool(rs) and (now or timezone.now()) < rs[0].closes_at


def entry_for(tournament, profile):
    return TournamentEntry.objects.filter(tournament=tournament, profile=profile).first()


def can_join(tournament, profile):
    """(True, '') or (False, the reason)."""
    if entry_for(tournament, profile):
        return False, 'You have already joined.'
    if not joining_open(tournament):
        return False, 'Joining has closed.'
    if tournament.for_grade and profile.grade != tournament.for_grade:
        return False, f'This tournament is for {tournament.for_grade} learners.'
    return True, ''


def join(tournament, profile):
    ok, reason = can_join(tournament, profile)
    if not ok:
        raise TournamentError(reason)
    try:
        entry = TournamentEntry.objects.create(tournament=tournament, profile=profile)
    except IntegrityError:
        return entry_for(tournament, profile)
    achievements.grant(profile, 'tournament-join', seen=False)
    return entry


def still_in(entry, rnd):
    """Can this entrant sit this round?"""
    if entry is None:
        return False
    if entry.out_in_round is not None and entry.out_in_round < rnd.number:
        return False
    if rnd.number == 1:
        return True
    prev = rnd.tournament.rounds.filter(number=rnd.number - 1).first()
    if prev is None or not prev.finalized:
        return False
    return entry.out_in_round is None


# ---------------------------------------------------------------- questions and attempts

def ensure_questions(rnd):
    """Pick the round's questions the first time they are needed.
    Later rounds lean towards harder questions."""
    if rnd.question_ids:
        return rnd.question_ids
    t = rnd.tournament
    qs = engine.approved().filter(topic__curriculum=t.curriculum)
    topic_ids = list(t.topics.values_list('id', flat=True))
    if topic_ids:
        qs = qs.filter(topic_id__in=topic_ids)
    harder = qs.filter(difficulty__gte=min(rnd.number, 3))
    if harder.count() >= rnd.question_count:
        qs = harder
    pool = list(qs.values_list('id', 'topic_id', 'difficulty'))
    if not pool:
        raise TournamentError('This round has no questions yet.')
    rnd.question_ids = pick_questions(pool, rnd.question_count)
    rnd.save(update_fields=['question_ids'])
    return rnd.question_ids


def attempt_for(rnd, profile):
    return Exam.objects.filter(round=rnd, profile=profile).first()


def start_round(rnd, profile):
    existing = attempt_for(rnd, profile)
    if existing:
        return existing
    refresh(rnd.tournament)
    entry = entry_for(rnd.tournament, profile)
    if entry is None:
        raise TournamentError('Join the tournament first.')
    state = round_state(rnd)
    if state == 'upcoming':
        raise TournamentError(f'{rnd.name} opens on {timezone.localtime(rnd.opens_at):%A %d %B at %H:%M}.')
    if state == 'closed':
        raise TournamentError(f'{rnd.name} has closed.')
    if not still_in(entry, rnd):
        raise TournamentError('You did not go through to this round. Better luck next time!')
    with transaction.atomic():
        ids = ensure_questions(rnd)
        try:
            with transaction.atomic():
                exam = Exam.objects.create(
                    profile=profile, kind=Exam.Kind.TOURNAMENT, round=rnd,
                    title=f'{rnd.tournament.title}: {rnd.name}', curriculum=rnd.tournament.curriculum,
                    time_limit_minutes=rnd.time_limit_minutes, config={'round': rnd.id}, total=len(ids))
                ExamQuestion.objects.bulk_create(
                    [ExamQuestion(exam=exam, question_id=qid, order=i + 1) for i, qid in enumerate(ids)])
        except IntegrityError:
            return attempt_for(rnd, profile)
    return exam


def ranking(rnd):
    done = list(Exam.objects.filter(round=rnd, submitted_at__isnull=False).select_related('profile'))
    done.sort(key=lambda e: (-e.score, e.duration_seconds or 0, e.submitted_at))
    return done


def round_board(rnd, profile, limit=50):
    ranked = ranking(rnd)
    rows = [board_row(i + 1, e, profile) for i, e in enumerate(ranked[:limit])]
    cut = rnd.advance
    for r in rows:
        r['through'] = bool(cut) and r['rank'] <= cut and r['score'] > 0
    mine = next((board_row(i + 1, e, profile) for i, e in enumerate(ranked) if e.profile_id == profile.id), None)
    return {'rows': rows, 'me': mine, 'players': len(ranked)}


# ---------------------------------------------------------------- settling rounds

def _give_xp(profile, xp):
    """Prize XP: counts for levels and leaderboards, but not for streaks or goals."""
    stats = LearnerStats.objects.get_or_create(profile=profile)[0]
    stats.xp += xp
    stats.save(update_fields=['xp'])
    day, _ = DailyActivity.objects.get_or_create(profile=profile, date=timezone.localdate())
    day.xp += xp
    day.save(update_fields=['xp'])


def finalize_round(rnd):
    """Once a round has closed: who goes through, or who won."""
    if rnd.finalized or round_state(rnd) != 'closed':
        return False
    t = rnd.tournament
    ranked = [e for e in ranking(rnd) if e.score > 0]
    entries = {e.profile_id: e for e in t.entries.all()}
    is_final = rnd.number == max(r.number for r in rounds(t))
    with transaction.atomic():
        if is_final or not rnd.advance:
            for rank, exam in enumerate(ranked, start=1):
                entry = entries.get(exam.profile_id)
                if entry:
                    entry.final_rank = rank
                    entry.save(update_fields=['final_rank'])
                if rank <= 3:
                    achievements.grant(exam.profile, 'tournament-podium', seen=False)
                    _give_xp(exam.profile, t.winner_xp // (1, 2, 4)[rank - 1])
                if rank == 1:
                    achievements.grant(exam.profile, 'tournament-win', seen=False)
        else:
            through = {e.profile_id for e in ranked[:rnd.advance]}
            next_is_final = rnd.number + 1 == max(r.number for r in rounds(t))
            for pid, entry in entries.items():
                if entry.out_in_round is not None:
                    continue
                if pid in through:
                    achievements.grant(entry.profile, 'tournament-advance', seen=False)
                    if next_is_final:
                        achievements.grant(entry.profile, 'tournament-final', seen=False)
                else:
                    entry.out_in_round = rnd.number
                    entry.save(update_fields=['out_in_round'])
        rnd.finalized = True
        rnd.save(update_fields=['finalized'])
    return True


def refresh(tournament):
    """Settle every closed round, in order."""
    for rnd in rounds(tournament):
        if round_state(rnd) != 'closed':
            break
        finalize_round(rnd)


# ---------------------------------------------------------------- what the apps show

def visible(profile=None):
    """Published tournaments: live first, then upcoming, then recently finished."""
    items = list(Tournament.objects.filter(is_published=True).prefetch_related('rounds')
                 .select_related('curriculum'))
    order = {'live': 0, 'upcoming': 1, 'finished': 2}
    items.sort(key=lambda t: (order[status(t)], -(t.id)))
    return items


def summary(tournament, profile):
    """A short card: enough for a list."""
    rs = rounds(tournament)
    st = status(tournament)
    entry = entry_for(tournament, profile)
    now = timezone.now()
    current = next((r for r in rs if round_state(r, now) == 'open'), None) or \
        next((r for r in rs if round_state(r, now) == 'upcoming'), None)
    ok, reason = can_join(tournament, profile)
    return {
        'id': tournament.id, 'title': tournament.title, 'curriculum': tournament.curriculum.short_name,
        'for_grade': tournament.for_grade, 'prize': tournament.prize, 'status': st,
        'starts_at': rs[0].opens_at if rs else None, 'ends_at': rs[-1].closes_at if rs else None,
        'rounds': len(rs), 'entrants': tournament.entries.count(),
        'joined': entry is not None, 'can_join': ok, 'join_reason': reason,
        'my_status': _my_status(tournament, entry, rs),
        'current_round': None if current is None else {
            'number': current.number, 'name': current.name, 'state': round_state(current, now),
            'opens_at': current.opens_at, 'closes_at': current.closes_at},
    }


def _my_status(tournament, entry, rs):
    if entry is None:
        return ''
    if entry.final_rank:
        return {1: 'Champion', 2: 'Runner-up', 3: 'Third place'}.get(entry.final_rank, f'Finished #{entry.final_rank}')
    if entry.out_in_round:
        name = next((r.name for r in rs if r.number == entry.out_in_round), f'round {entry.out_in_round}')
        return f'Out in the {name}'
    if status(tournament) == 'finished':
        return 'Took part'
    return 'Still in'


def detail(tournament, profile):
    """Everything for the tournament page."""
    refresh(tournament)
    data = summary(tournament, profile)
    entry = entry_for(tournament, profile)
    now = timezone.now()
    data['description'] = tournament.description
    data['winner_xp'] = tournament.winner_xp
    data['round_list'] = []
    for rnd in rounds(tournament):
        exam = attempt_for(rnd, profile)
        board = round_board(rnd, profile, limit=0) if exam and exam.submitted_at else None
        state = round_state(rnd, now)
        data['round_list'].append({
            'id': rnd.id, 'number': rnd.number, 'name': rnd.name, 'state': state,
            'opens_at': rnd.opens_at, 'closes_at': rnd.closes_at, 'question_count': rnd.question_count,
            'time_limit_minutes': rnd.time_limit_minutes, 'advance': rnd.advance, 'finalized': rnd.finalized,
            'players': Exam.objects.filter(round=rnd, submitted_at__isnull=False).count(),
            'can_start': state == 'open' and exam is None and still_in(entry, rnd),
            'attempt': None if exam is None else {
                'exam_id': exam.id, 'submitted': exam.submitted_at is not None, 'score': exam.score,
                'total': exam.total, 'seconds': exam.duration_seconds,
                'rank': board['me']['rank'] if board and board['me'] else None,
            },
        })
    shown = next((r for r in reversed(rounds(tournament)) if round_state(r, now) != 'upcoming'), None)
    data['board'] = None
    if shown is not None:
        b = round_board(shown, profile, limit=20)
        data['board'] = {'round': shown.name, 'number': shown.number, 'advance': shown.advance, **b}
    return data


def exam_rank(exam):
    """(rank, players) for a challenge, monthly exam or tournament round attempt; (None, None) otherwise."""
    from .challenges import challenge_board
    if exam.challenge_id:
        board = challenge_board(exam.challenge, exam.profile, limit=0)
    elif exam.round_id:
        board = round_board(exam.round, exam.profile, limit=0)
    else:
        return None, None
    return (board['me']['rank'] if board['me'] else None), board['players']
