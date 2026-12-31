"""What the Free plan opens, and what needs a paid plan. Shared by the website and the phone app.

Free: level 1 of every topic, every level of one topic the learner picks, and all competitions.
Paid: every level, tests they build themselves, monthly exam answers, books and past papers.
When a paid plan ends the learner is on Free again; XP, streaks, trophies and mastered levels stay.
"""
from api.subscriptions import is_paid

from . import engine
from .models import Attempt, Exam

FREE_FEATURES = ['Level 1 of every topic', 'Every level of one topic you choose',
                 'Weekly challenges and tournaments', 'The monthly exam, with your score']
PAID_FEATURES = ['Every level of every topic', 'Monthly exam answers and topics to fix',
                 'Tests you build yourself', 'Books and past papers']


class Access:
    """One learner's access, looked up once and then asked about many levels."""

    def __init__(self, profile):
        self.profile = profile
        self.paid = is_paid(profile.user)
        self.free_topic = None if self.paid else engine.stats_for(profile).free_topic

    def allows(self, step, first=None):
        """`first` is the topic's first level, if the caller already knows it."""
        if self.paid or (self.free_topic and step.topic_id == self.free_topic.id):
            return True
        if first is not None:
            return step.id == first.id
        return not step.topic.steps.filter(order__lt=step.order).exists()

    @property
    def can_pick(self):
        """The free topic can be chosen, and changed until its second level has been tried."""
        if self.paid:
            return False
        if self.free_topic is None:
            return True
        first = self.free_topic.steps.order_by('order').first()
        tried = Attempt.objects.filter(profile=self.profile, step__topic=self.free_topic)
        return not (tried.exclude(step=first) if first else tried).exists()

    def can_review(self, exam):
        """Whether the answers to a finished exam may be shown."""
        return self.paid or exam.kind != Exam.Kind.MONTHLY


def pick_free_topic(profile, topic):
    """Make this the learner's free topic. False when they can no longer choose."""
    if not Access(profile).can_pick or not topic.steps.exists():
        return False
    stats = engine.stats_for(profile)
    stats.free_topic = topic
    stats.save(update_fields=['free_topic'])
    return True
