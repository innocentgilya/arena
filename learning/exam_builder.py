"""The exam builder: turns a blueprint (the admin's settings) into a balanced paper.

How a paper is built
1. Pool. Approved questions from the chosen topics (or every topic of the chosen
   classes). Questions used in recent set papers are left out, unless there are
   too few without them.
2. Targets. How many questions each topic, difficulty band and thinking level
   should get, from the admin's percentages (largest-remainder rounding, so the
   counts always add up to the paper length). A topic never takes more than its
   share cap, and never more than it has questions.
3. Difficulty that learns. Each question's band comes from its 1-5 label, blended
   with how learners actually did on it (a Bayesian average: a few answers barely
   move it, hundreds of answers mostly decide it).
4. Search. A greedy build picks one question at a time, always the one that
   closes the biggest gap. Then a local search swaps questions in and out while
   the paper keeps getting better. This runs from several random starts and the
   best paper wins. "Better" means: closer to every target, questions spread over
   each topic's levels, fewer recently used or over-exposed questions, and the
   right MCQ answers spread over A, B, C and D.
5. Order. Easier questions first, with the same topic never twice in a row.

The result carries a report (targets against what was achieved, time estimate,
expected average score and warnings) so the admin can see why the paper is
good, and swap any single question for its best alternative.
"""
import math
import random
from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta

from django.utils import timezone

from . import engine, thinking
from .models import Question, Topic, TournamentRound, WeeklyChallenge

BANDS = ['easy', 'medium', 'hard']
BAND_LABELS = {'easy': 'Easy', 'medium': 'Medium', 'hard': 'Hard'}

DIFFICULTY_PRESETS = {
    'gentle': ('Gentle', {'easy': 50, 'medium': 40, 'hard': 10}),
    'balanced': ('Balanced', {'easy': 30, 'medium': 50, 'hard': 20}),
    'kcse': ('KCSE style', {'easy': 25, 'medium': 45, 'hard': 30}),
    'challenging': ('Challenging', {'easy': 15, 'medium': 45, 'hard': 40}),
}
THINKING_PRESETS = {
    'any': ('Any mix', {}),
    'foundation': ('Foundation', {'recall': 30, 'understand': 40, 'apply': 25, 'analyse': 5}),
    'balanced': ('Balanced', {'recall': 15, 'understand': 30, 'apply': 40, 'analyse': 15}),
    'higher': ('Higher order', {'recall': 5, 'understand': 20, 'apply': 45, 'analyse': 30}),
}

# What a learner is expected to get right, by difficulty label, before anyone has answered.
PRIOR_CORRECT = {1: 0.9, 2: 0.78, 3: 0.62, 4: 0.45, 5: 0.3}
PRIOR_WEIGHT = 15            # a label counts as much as 15 real answers
MINUTES = {'easy': 1.0, 'medium': 1.5, 'hard': 2.5}

# How much each kind of imperfection costs when comparing papers.
W_TOPIC, W_BAND, W_LEVEL = 3.0, 2.0, 1.5
W_STEP, W_RECENT, W_EXPOSURE, W_ANSWERS = 0.6, 2.5, 0.15, 0.4

RESTARTS = 6
SWAP_ROUNDS = 600


class BuildError(Exception):
    """Settings the question bank can't satisfy, with a message for the admin."""


@dataclass
class Blueprint:
    curriculum: str
    count: int = 40
    grades: list = field(default_factory=list)       # class codes; empty = every class
    topics: list = field(default_factory=list)       # topic ids; empty = every topic of the classes
    subject: str = 'mathematics'
    difficulty: dict = field(default_factory=lambda: dict(DIFFICULTY_PRESETS['balanced'][1]))
    thinking: dict = field(default_factory=dict)     # empty = any mix
    topic_weights: dict = field(default_factory=dict)  # topic id -> weight; default by topic size
    avoid_recent_days: int = 120
    max_topic_share: int = 35                        # percent of the paper one topic may take
    seed: int = None

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in (data or {}).items() if k in cls.__dataclass_fields__}
        bp = cls(**known)
        bp.count = max(1, min(int(bp.count), 100))
        bp.grades = [str(g) for g in bp.grades]
        bp.topics = [int(t) for t in bp.topics]
        bp.topic_weights = {int(k): float(v) for k, v in bp.topic_weights.items()}
        bp.difficulty = _clean_mix(bp.difficulty, BANDS) or dict(DIFFICULTY_PRESETS['balanced'][1])
        bp.thinking = _clean_mix(bp.thinking, thinking.LEVELS)
        return bp

    def to_dict(self):
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


def _clean_mix(mix, keys):
    """Keep known keys with positive numbers; empty if nothing is asked for."""
    out = {}
    for k in keys:
        try:
            v = float((mix or {}).get(k, 0) or 0)
        except (TypeError, ValueError):
            v = 0
        if v > 0:
            out[k] = v
    return out


@dataclass
class Candidate:
    id: int
    topic_id: int
    step_id: int
    band: str
    level: str
    kind: str
    correct_index: int
    p_correct: float
    answered: int
    recent: bool


def band_of(difficulty, answered=0, correct=0):
    """(band, expected share correct) from the label blended with real results."""
    prior = PRIOR_CORRECT.get(int(difficulty or 2), 0.62)
    p = (prior * PRIOR_WEIGHT + (correct or 0)) / (PRIOR_WEIGHT + (answered or 0))
    return ('easy' if p >= 0.72 else 'medium' if p >= 0.5 else 'hard'), p


def apportion(total, weights):
    """Split `total` into whole numbers in proportion to `weights` (largest remainder)."""
    weights = {k: w for k, w in weights.items() if w > 0}
    if total <= 0 or not weights:
        return {k: 0 for k in weights}
    s = sum(weights.values())
    raw = {k: total * w / s for k, w in weights.items()}
    out = {k: int(math.floor(v)) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[:total - sum(out.values())]:
        out[k] += 1
    return out


def recent_question_ids(days, today=None):
    """Questions used in set papers (challenges, monthly exams, tournament rounds) in the last `days` days."""
    if not days:
        return set()
    since = (today or timezone.localdate()) - timedelta(days=days)
    used = set()
    for ids in WeeklyChallenge.objects.filter(week_start__gte=since).values_list('question_ids', flat=True):
        used.update(ids or [])
    for ids in TournamentRound.objects.filter(opens_at__date__gte=since).values_list('question_ids', flat=True):
        used.update(ids or [])
    return used


def scope_topics(bp):
    qs = Topic.objects.filter(curriculum__code=bp.curriculum, subject__slug=bp.subject)
    if bp.topics:
        qs = qs.filter(id__in=bp.topics)
    elif bp.grades:
        qs = qs.filter(grade__code__in=bp.grades)
    return list(qs.select_related('grade').order_by('grade__order', 'order'))


def load_pool(bp, exclude_recent=None):
    topics = scope_topics(bp)
    recent = recent_question_ids(bp.avoid_recent_days) if exclude_recent is None else exclude_recent
    rows = (engine.approved().filter(topic__in=topics)
            .values_list('id', 'topic_id', 'step_id', 'difficulty', 'thinking_level', 'kind', 'correct_index',
                         'times_answered', 'times_correct'))
    pool = []
    for qid, tid, sid, diff, level, kind, ci, answered, correct in rows:
        band, p = band_of(diff, answered, correct)
        pool.append(Candidate(qid, tid, sid or 0, band, level or thinking.APPLY, kind, ci, p,
                              answered or 0, qid in recent))
    return topics, pool


class Targets:
    def __init__(self, bp, pool):
        n = bp.count
        avail = Counter(c.topic_id for c in pool)
        weights = {t: bp.topic_weights.get(t, math.sqrt(k)) for t, k in avail.items()}
        cap = max(1, math.ceil(n * bp.max_topic_share / 100))
        self.topic = _capped_apportion(n, weights, {t: min(cap, k) for t, k in avail.items()})
        self.band = apportion(n, bp.difficulty)
        self.level = apportion(n, bp.thinking) if bp.thinking else {}
        self.steps = Counter(c.step_id for c in pool)


def _capped_apportion(total, weights, caps):
    """Apportion, then hand anything above a cap to the topics that still have room."""
    out = {k: 0 for k in weights}
    left, open_ = total, dict(weights)
    while left > 0 and open_:
        share = apportion(left, open_)
        moved = 0
        for k, v in share.items():
            take = min(v, caps[k] - out[k])
            out[k] += take
            moved += take
        left -= moved
        open_ = {k: w for k, w in open_.items() if out[k] < caps[k]}
        if moved == 0:
            break
    return out


class Paper:
    """A selection with running counts, so the cost of a change is cheap to work out."""

    def __init__(self, targets, pool_size):
        self.t = targets
        self.items = []
        self.topic, self.band, self.level = Counter(), Counter(), Counter()
        self.step, self.answer = Counter(), Counter()
        self.recent = 0
        self.exposure = 0.0
        self.pool_size = pool_size

    def add(self, c, sign=1):
        self.topic[c.topic_id] += sign
        self.band[c.band] += sign
        self.level[c.level] += sign
        self.step[c.step_id] += sign
        if c.kind == Question.Kind.MCQ and c.correct_index is not None:
            self.answer[c.correct_index] += sign
        self.recent += sign * int(c.recent)
        self.exposure += sign * math.log1p(c.answered)

    def delta(self, c, sign=1):
        """How much the cost changes if `c` is added (sign 1) or removed (sign -1), without changing anything."""
        t = self.t
        d = 0.0
        x, g = self.topic[c.topic_id], t.topic.get(c.topic_id, 0)
        d += W_TOPIC * (abs(x + sign - g) - abs(x - g))
        x, g = self.band[c.band], t.band.get(c.band, 0)
        d += W_BAND * (abs(x + sign - g) - abs(x - g))
        if t.level:
            x, g = self.level[c.level], t.level.get(c.level, 0)
            d += W_LEVEL * (abs(x + sign - g) - abs(x - g))
        s = self.step[c.step_id]
        d += W_STEP * (max(0, s + sign - 2) - max(0, s - 2))
        d += sign * (W_RECENT * int(c.recent) + W_EXPOSURE * math.log1p(c.answered))
        if c.kind == Question.Kind.MCQ and c.correct_index is not None and c.correct_index < 4:
            counts = [self.answer[i] for i in range(4)]
            before = (max(counts) - min(counts)) if sum(counts) >= 4 else 0
            counts[c.correct_index] += sign
            after = (max(counts) - min(counts)) if sum(counts) >= 4 else 0
            d += W_ANSWERS * (after - before)
        return d

    def cost(self):
        t = self.t
        cost = W_TOPIC * sum(abs(self.topic[k] - v) for k, v in t.topic.items())
        cost += W_TOPIC * sum(v for k, v in self.topic.items() if k not in t.topic)
        cost += W_BAND * sum(abs(self.band[k] - v) for k, v in t.band.items())
        if t.level:
            cost += W_LEVEL * sum(abs(self.level[k] - v) for k, v in t.level.items())
        # each level of a topic should get its share, not one level all the questions
        cost += W_STEP * sum(max(0, n - 2) for n in self.step.values())
        cost += W_RECENT * self.recent + W_EXPOSURE * self.exposure
        if sum(self.answer.values()) >= 4:
            counts = [self.answer[i] for i in range(4)]
            cost += W_ANSWERS * (max(counts) - min(counts))
        return cost


def _build_once(pool, targets, n, rng):
    paper = Paper(targets, len(pool))
    chosen, free = [], list(pool)
    rng.shuffle(free)
    # greedy: always add the question that lowers the cost most (ties broken at random)
    for _ in range(min(n, len(free))):
        best, best_d = 0, None
        for i, c in enumerate(free):
            d = paper.delta(c) + rng.random() * 0.05
            if best_d is None or d < best_d:
                best, best_d = i, d
        c = free.pop(best)
        paper.add(c)
        chosen.append(c)
    # local search: swap one chosen question for one left out, and keep the swap if the paper improves
    by_topic = {}
    for j, c in enumerate(free):
        by_topic.setdefault(c.topic_id, []).append(j)
    for _ in range(SWAP_ROUNDS if free and chosen else 0):
        i = rng.randrange(len(chosen))
        out = chosen[i]
        same = by_topic.get(out.topic_id)
        j = rng.choice(same) if same and rng.random() < 0.6 else rng.randrange(len(free))
        inn = free[j]
        d_out = paper.delta(out, -1)
        paper.add(out, -1)
        d_in = paper.delta(inn)
        if d_out + d_in < -1e-9:
            paper.add(inn)
            chosen[i], free[j] = inn, out
            if inn.topic_id != out.topic_id:
                by_topic[inn.topic_id].remove(j)
                by_topic.setdefault(out.topic_id, []).append(j)
        else:
            paper.add(out)
    return chosen, paper.cost(), paper


def order_paper(chosen, rng=None):
    """Easier first; never the same topic twice in a row when it can be avoided."""
    rank = {b: i for i, b in enumerate(BANDS)}
    left = sorted(chosen, key=lambda c: (rank[c.band], -c.p_correct, c.id))
    out = []
    while left:
        band = left[0].band  # stay in the easiest band left; only the topic order changes
        pick = next((i for i, c in enumerate(left)
                     if c.band == band and (not out or c.topic_id != out[-1].topic_id)), 0)
        out.append(left.pop(pick))
    return out


def estimate_minutes(chosen):
    m = sum(MINUTES[c.band] + (0.5 if c.kind == Question.Kind.NUMERIC else 0)
            + (0.5 if c.level == thinking.ANALYSE else 0) for c in chosen)
    return max(5, int(math.ceil(m / 5) * 5))


def build(blueprint):
    """Build a paper. Returns {'question_ids', 'report', 'seed'}."""
    bp = Blueprint.from_dict(blueprint) if isinstance(blueprint, dict) else blueprint
    seed = bp.seed if bp.seed is not None else random.randrange(1, 10 ** 9)
    topics, pool = load_pool(bp)
    if not topics:
        raise BuildError('No topics match these settings.')
    warnings = []
    fresh = [c for c in pool if not c.recent]
    if len(fresh) < bp.count and len(pool) > len(fresh):
        warnings.append(f'Only {len(fresh)} questions have not been used in the last {bp.avoid_recent_days} days, '
                        'so some recently used ones are included.')
    if not pool:
        raise BuildError('There are no approved questions in these topics yet. Approve some on the review page first.')
    if len(pool) < bp.count:
        warnings.append(f'Only {len(pool)} approved questions match, so the paper has {len(pool)} instead of {bp.count}.')
    targets = Targets(bp, pool)
    best = None
    for r in range(RESTARTS):
        rng = random.Random(seed + r)
        chosen, cost, paper = _build_once(pool, targets, bp.count, rng)
        if best is None or cost < best[1]:
            best = (chosen, cost, paper)
    chosen = order_paper(best[0])
    return {'question_ids': [c.id for c in chosen], 'seed': seed,
            'report': report(bp, topics, pool, targets, chosen, warnings)}


def report(bp, topics, pool, targets, chosen, warnings=()):
    """Targets against what the paper achieved, plus estimates and warnings."""
    n = len(chosen)
    names = {t.id: f'{t.name} ({t.grade.name})' for t in topics}
    got_t, got_b, got_l = (Counter(c.topic_id for c in chosen), Counter(c.band for c in chosen),
                           Counter(c.level for c in chosen))
    avail = Counter(c.topic_id for c in pool)
    rows = lambda keys, target, got, label: [  # noqa: E731
        {'key': k, 'label': label(k), 'target': target.get(k, 0), 'actual': got.get(k, 0),
         'pct': round(100 * got.get(k, 0) / n) if n else 0} for k in keys]
    warn = list(warnings)
    for k in BANDS:
        if abs(got_b[k] - targets.band.get(k, 0)) >= 2:
            have = sum(1 for c in pool if c.band == k)
            warn.append(f'Wanted {targets.band.get(k, 0)} {k} questions but got {got_b[k]}: '
                        f'the bank has {have} {k} questions in these topics.')
    for k, v in (targets.level or {}).items():
        if abs(got_l[k] - v) >= 2:
            warn.append(f'Wanted {v} "{thinking.LABELS[k]}" questions but got {got_l[k]}. '
                        'Tag more questions with this thinking level on the review page.')
    answers = Counter(c.correct_index for c in chosen if c.kind == Question.Kind.MCQ and c.correct_index is not None)
    return {
        'count': n, 'asked': bp.count, 'pool': len(pool),
        'topics': [r for r in rows([t.id for t in topics if avail[t.id]], targets.topic, got_t,
                                   lambda k: names.get(k, str(k))) if r['target'] or r['actual']],
        'bands': rows(BANDS, targets.band, got_b, lambda k: BAND_LABELS[k]),
        'levels': rows(thinking.LEVELS, targets.level, got_l, lambda k: thinking.LABELS[k]),
        'levels_set': bool(targets.level),
        'minutes': estimate_minutes(chosen),
        'expected_pct': round(100 * sum(c.p_correct for c in chosen) / n) if n else 0,
        'recent_used': sum(1 for c in chosen if c.recent),
        'answer_spread': [answers.get(i, 0) for i in range(4)],
        'warnings': warn,
    }


def candidates_for(bp, ids):
    """The pool, plus any chosen questions that dropped out of it (e.g. no longer recent-safe)."""
    topics, pool = load_pool(bp)
    by_id = {c.id: c for c in pool}
    missing = [i for i in ids if i not in by_id]
    if missing:
        for c in load_pool(bp, exclude_recent=set())[1]:
            if c.id in missing:
                by_id[c.id] = c
    return topics, pool, by_id


def evaluate(blueprint, ids):
    """The report for a paper as it stands (after swaps)."""
    bp = Blueprint.from_dict(blueprint) if isinstance(blueprint, dict) else blueprint
    topics, pool, by_id = candidates_for(bp, ids)
    chosen = [by_id[i] for i in ids if i in by_id]
    return report(bp, topics, pool, Targets(bp, pool), chosen)


def alternatives(blueprint, ids, question_id, limit=5, rng=None):
    """The best replacements for one question, best first: the ones that keep the paper closest to its targets."""
    bp = Blueprint.from_dict(blueprint) if isinstance(blueprint, dict) else blueprint
    topics, pool, by_id = candidates_for(bp, ids)
    targets = Targets(bp, pool)
    paper = Paper(targets, len(pool))
    for i in ids:
        if i in by_id and i != question_id:
            paper.add(by_id[i])
    rng = rng or random.Random()
    taken = set(ids)
    scored = []
    for c in pool:
        if c.id in taken:
            continue
        scored.append((paper.delta(c) + rng.random() * 0.05, c.id))
    scored.sort()
    return [qid for _, qid in scored[:limit]]


def swap(blueprint, ids, question_id):
    """Replace one question with its best alternative, in the same place in the paper."""
    alts = alternatives(blueprint, ids, question_id, limit=3)
    if not alts:
        raise BuildError('There is no other question that fits here.')
    new = random.choice(alts[:2]) if len(alts) > 1 else alts[0]
    return [new if i == question_id else i for i in ids]


def suggested_title(kind, opens_on, grade_name=''):
    if kind == WeeklyChallenge.Kind.MONTHLY:
        return f'{opens_on:%B %Y} {grade_name + " " if grade_name else ""}Mock'.replace('  ', ' ')
    return f'Week {opens_on.isocalendar()[1]} challenge{" · " + grade_name if grade_name else ""}'
