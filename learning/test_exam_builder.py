"""Tests for the exam builder, publishing plans and class-specific exams."""
from collections import Counter
from datetime import date
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from userauths.models import Profile

from . import challenges, exam_builder, plans, thinking
from .models import Exam, ExamPlan, GradeLevel, Question, Topic, WeeklyChallenge

User = get_user_model()


class ThinkingTests(TestCase):
    def test_guess(self):
        self.assertEqual(thinking.guess('State the law of indices for multiplication.', 1), 'recall')
        self.assertEqual(thinking.guess('Simplify $2^3 \\times 2^4$.', 2), 'understand')
        self.assertEqual(thinking.guess('Solve $x^2 - 5x + 6 = 0$.', 3), 'apply')
        self.assertEqual(thinking.guess('Show that the sum of the first n odd numbers is $n^2$.', 3), 'analyse')
        self.assertEqual(thinking.guess('Who led the Mau Mau?', 1, 'history'), 'recall')


class MathsTests(TestCase):
    def test_apportion_adds_up(self):
        self.assertEqual(sum(exam_builder.apportion(40, {'a': 30, 'b': 50, 'c': 20}).values()), 40)
        self.assertEqual(exam_builder.apportion(7, {'a': 1, 'b': 1, 'c': 1}), {'a': 3, 'b': 2, 'c': 2})
        self.assertEqual(exam_builder.apportion(0, {'a': 1}), {'a': 0})

    def test_capped_apportion_moves_the_extra(self):
        out = exam_builder._capped_apportion(10, {'a': 10, 'b': 1, 'c': 1}, {'a': 4, 'b': 5, 'c': 5})
        self.assertEqual(out['a'], 4)
        self.assertEqual(sum(out.values()), 10)

    def test_band_learns_from_results(self):
        self.assertEqual(exam_builder.band_of(2)[0], 'easy')
        self.assertEqual(exam_builder.band_of(4)[0], 'hard')
        # labelled easy, but learners keep getting it wrong: it becomes hard
        self.assertEqual(exam_builder.band_of(2, answered=200, correct=40)[0], 'hard')
        # a handful of answers barely moves it
        self.assertEqual(exam_builder.band_of(2, answered=2, correct=1)[0], 'easy')


class BuilderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_kenya_maths', stdout=mock.MagicMock())
        Question.objects.filter(topic__subject__slug='mathematics').update(status=Question.Status.APPROVED)
        cls.form3 = GradeLevel.objects.get(curriculum__code='ke-844', code='form-3')

    def blueprint(self, **kw):
        return {'curriculum': 'ke-844', 'count': 30, 'seed': 7, 'avoid_recent_days': 0, **kw}

    def test_paper_meets_the_targets(self):
        built = exam_builder.build(self.blueprint(difficulty={'easy': 30, 'medium': 50, 'hard': 20}))
        ids = built['question_ids']
        self.assertEqual(len(ids), 30)
        self.assertEqual(len(set(ids)), 30)
        r = built['report']
        for row in r['bands']:
            self.assertLessEqual(abs(row['actual'] - row['target']), 1, row)
        # no topic over the 35% cap
        self.assertTrue(all(row['actual'] <= 11 for row in r['topics']))
        self.assertGreater(r['minutes'], 0)

    def test_same_seed_same_paper(self):
        a = exam_builder.build(self.blueprint())['question_ids']
        b = exam_builder.build(self.blueprint())['question_ids']
        self.assertEqual(a, b)

    def test_class_and_topics_limit_the_pool(self):
        built = exam_builder.build(self.blueprint(grades=['form-3'], count=20))
        topics = set(Question.objects.filter(id__in=built['question_ids']).values_list('topic__grade__code', flat=True))
        self.assertEqual(topics, {'form-3'})
        matrices = Topic.objects.get(name='Matrices', curriculum__code='ke-844')
        built = exam_builder.build(self.blueprint(topics=[matrices.id], count=10, max_topic_share=100))
        self.assertEqual(set(Question.objects.filter(id__in=built['question_ids']).values_list('topic', flat=True)),
                         {matrices.id})

    def test_easy_first_and_topics_mixed(self):
        built = exam_builder.build(self.blueprint())
        qs = Question.objects.in_bulk(built['question_ids'])
        bands = [exam_builder.band_of(qs[i].difficulty)[0] for i in built['question_ids']]
        rank = {'easy': 0, 'medium': 1, 'hard': 2}
        self.assertEqual(bands, sorted(bands, key=rank.get))

    def test_recent_questions_left_out(self):
        first = exam_builder.build(self.blueprint(grades=['form-3'], count=15))['question_ids']
        WeeklyChallenge.objects.create(curriculum_id=Topic.objects.get(name='Matrices', curriculum__code='ke-844').curriculum_id,
                                       kind='weekly', week_start=timezone.localdate(), title='x', question_ids=first)
        second = exam_builder.build(self.blueprint(grades=['form-3'], count=15, avoid_recent_days=60, seed=8))
        self.assertFalse(set(first) & set(second['question_ids']))

    def test_too_few_questions_is_reported(self):
        matrices = Topic.objects.get(name='Matrices', curriculum__code='ke-844')
        built = exam_builder.build(self.blueprint(topics=[matrices.id], count=60, max_topic_share=100))
        self.assertLess(len(built['question_ids']), 60)
        self.assertTrue(any('instead of 60' in w for w in built['report']['warnings']))

    def test_no_questions_is_an_error(self):
        with self.assertRaises(exam_builder.BuildError):
            exam_builder.build(self.blueprint(subject='history'))

    def test_swap_replaces_one_question(self):
        built = exam_builder.build(self.blueprint())
        ids = built['question_ids']
        new = exam_builder.swap(self.blueprint(), ids, ids[3])
        self.assertEqual(len(new), len(ids))
        self.assertNotIn(ids[3], new)
        self.assertEqual(sum(a != b for a, b in zip(ids, new)), 1)

    def test_thinking_targets(self):
        built = exam_builder.build(self.blueprint(thinking={'understand': 50, 'apply': 50}, count=20))
        levels = Counter(Question.objects.filter(id__in=built['question_ids']).values_list('thinking_level', flat=True))
        self.assertGreaterEqual(levels['understand'] + levels['apply'], 18)

    # ------------------------------------------------------------ publishing

    def make_plan(self, grade=None, opens=None):
        built = exam_builder.build(self.blueprint(count=10))
        return ExamPlan.objects.create(
            title='Test mock', kind='monthly', curriculum_id=self.form3.curriculum_id, grade=grade,
            opens_on=opens or challenges.period_start('monthly'), blueprint=self.blueprint(count=10),
            report=built['report'], question_ids=built['question_ids'], time_limit_minutes=30)

    def test_publish_replaces_the_automatic_exam(self):
        auto = challenges.current(self.form3.curriculum, 'monthly')
        plan = self.make_plan()
        challenge = plans.publish(plan)
        self.assertEqual(challenge.id, auto.id)
        self.assertEqual(challenge.question_ids, plan.question_ids)
        self.assertEqual(plans.state(plan), 'live')
        self.assertEqual(challenges.current(self.form3.curriculum, 'monthly').title, 'Test mock')

    def test_cannot_replace_an_exam_already_started(self):
        user = User.objects.create_user(email='a@example.com', username='a', password='x')
        profile = Profile.objects.create(user=user, name='A', grade='Form 3')
        challenges.start(profile, challenges.current(self.form3.curriculum, 'monthly'))
        with self.assertRaises(plans.PlanError):
            plans.publish(self.make_plan())

    def test_class_paper_only_for_that_class(self):
        plan = self.make_plan(grade=self.form3)
        plans.publish(plan)
        cur = self.form3.curriculum
        self.assertEqual(challenges.current(cur, 'monthly', 'form-3').id, plan.challenge_id)
        self.assertNotEqual(challenges.current(cur, 'monthly', 'form-2').id, plan.challenge_id)
        self.assertNotEqual(challenges.current(cur, 'monthly').id, plan.challenge_id)

    def test_scheduled_then_unpublished(self):
        today = timezone.localdate()
        nxt = date(today.year + (today.month == 12), today.month % 12 + 1, 1)
        plan = self.make_plan(opens=nxt)
        plans.publish(plan)
        self.assertEqual(plans.state(plan), 'scheduled')
        self.assertNotEqual(challenges.current(self.form3.curriculum, 'monthly').id, plan.challenge_id)
        plans.unpublish(plan)
        self.assertEqual(plan.status, 'draft')
        self.assertFalse(WeeklyChallenge.objects.filter(week_start=nxt).exists())

    def test_past_period_refused(self):
        plan = self.make_plan(opens=date(2020, 1, 1))
        with self.assertRaises(plans.PlanError):
            plans.publish(plan)
        self.assertFalse(Exam.objects.exists())
