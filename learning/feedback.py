"""Likes, problem reports and "How was this paper?" feedback from learners."""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Exam, ExamFeedback, Question, QuestionLike, QuestionReport

REPORTS_PER_DAY = 20


class FeedbackError(Exception):
    pass


def liked_ids(profile, question_ids):
    return set(QuestionLike.objects.filter(profile=profile, question_id__in=question_ids)
               .values_list('question_id', flat=True))


def mark_liked(profile, questions):
    """Set q.liked on each question, for the heart button."""
    questions = [q for q in questions if q is not None]
    mine = liked_ids(profile, [q.id for q in questions])
    for q in questions:
        q.liked = q.id in mine
    return questions


def toggle_like(profile, question, liked=None):
    """Like or unlike. liked=None flips the current state. Returns the new state."""
    existing = QuestionLike.objects.filter(profile=profile, question=question)
    want = (not existing.exists()) if liked is None else bool(liked)
    if want:
        try:
            with transaction.atomic():
                QuestionLike.objects.get_or_create(profile=profile, question=question)
        except IntegrityError:
            pass
    else:
        existing.delete()
    return want


def report(profile, question, reason, note=''):
    if reason not in QuestionReport.Reason.values:
        raise FeedbackError('Choose what is wrong.')
    note = (note or '').strip()[:300]
    open_mine = QuestionReport.objects.filter(profile=profile, question=question, status=QuestionReport.Status.OPEN)
    current = open_mine.first()
    if current:  # one open report per learner and question: update it
        current.reason, current.note = reason, note
        current.save(update_fields=['reason', 'note'])
        return current
    since = timezone.now() - timedelta(days=1)
    if QuestionReport.objects.filter(profile=profile, created_at__gte=since).count() >= REPORTS_PER_DAY:
        raise FeedbackError('Thanks! You have sent a lot of reports today. Please try again tomorrow.')
    return QuestionReport.objects.create(profile=profile, question=question, reason=reason, note=note)


def resolve(question_ids, status, user):
    """Close every open report on these questions (fixed or dismissed)."""
    return QuestionReport.objects.filter(question_id__in=question_ids, status=QuestionReport.Status.OPEN).update(
        status=status, resolved_by=user, resolved_at=timezone.now())


def exam_feedback(exam, liked=None, feel=None):
    """Save a learner's feedback on a finished paper. Either part can be sent alone."""
    if not exam.submitted_at:
        raise FeedbackError('Finish the paper first.')
    fb, _ = ExamFeedback.objects.get_or_create(exam=exam)
    if liked is not None:
        fb.liked = bool(liked)
    if feel is not None:
        if feel not in ExamFeedback.Feel.values and feel != '':
            raise FeedbackError('Unknown choice.')
        fb.feel = feel
    fb.save()
    return fb


def feedback_of(exam):
    return ExamFeedback.objects.filter(exam=exam).first()
