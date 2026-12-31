"""Practising without internet: what the app keeps, and sending the answers later."""
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from userauths.models import Profile

from .models import Attempt, DailyActivity, LearnerStats, Question, StepProgress, Topic, WeeklyChallenge


class OfflineTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_kenya_maths', stdout=mock.MagicMock())
        cls.topic = Topic.objects.get(slug='indices-and-logarithms', grade__code='form-2')
        cls.step1, cls.step2 = cls.topic.steps.order_by('order')[:2]
        Question.objects.update(status=Question.Status.APPROVED)

    def setUp(self):
        user = get_user_model().objects.create_user(email='s@example.com', username='s', password='pw-123456789')
        self.profile = Profile.objects.create(user=user, name='Amani', grade='Grade 10')
        self.client.force_authenticate(user)

    def saved(self, q, key, right=True, days_ago=0, minutes=0):
        a = {'id': key, 'question': q.id, 'step': q.step_id, 'time_ms': 4000,
             'at': (timezone.now() - timedelta(days=days_ago) + timedelta(minutes=minutes)).isoformat()}
        if q.kind == Question.Kind.MCQ:
            a['selected_index'] = q.correct_index if right else (q.correct_index + 1) % len(q.choices)
        else:
            a['answer'] = q.answer if right else '999999'
        return a

    def sync(self, *answers):
        return self.client.post('/api/learn/offline/sync/', {'profile': self.profile.id, 'answers': answers},
                                format='json')

    def pack(self):
        data = self.client.get(f'/api/learn/offline/?profile={self.profile.id}&curriculum=ke-844').data
        return next(t for t in data['topics'] if t['id'] == self.topic.id)

    def test_pack_has_the_levels_the_plan_opens(self):
        topic = self.pack()
        q = topic['questions'][str(self.step1.id)][0]
        self.assertIn('explanation', q)
        self.assertIn('tolerance', q)
        self.assertEqual(topic['questions'][str(self.step2.id)], [])  # level 2 needs a plan
        self.assertEqual(topic['detail']['steps'][0]['recent'], [])

    def test_open_competition_questions_are_left_out(self):
        ids = list(Question.objects.filter(step=self.step1).values_list('id', flat=True))
        WeeklyChallenge.objects.create(curriculum=self.topic.curriculum, week_start=timezone.localdate(),
                                       title='Week', question_ids=ids)
        self.assertEqual(self.pack()['questions'][str(self.step1.id)], [])

    def test_answers_count_once_on_the_day_they_were_given(self):
        qs = list(Question.objects.filter(step=self.step1)[:3])
        # sent newest first: the server sorts them
        answers = [self.saved(qs[2], 'c'), self.saved(qs[1], 'b', right=False, days_ago=1), self.saved(qs[0], 'a', days_ago=2)]
        res = self.sync(*answers)
        self.assertEqual((res.status_code, res.data['saved'], res.data['refused']), (200, 3, []))
        self.assertCountEqual(res.data['done'], ['a', 'b', 'c'])
        self.assertEqual(self.sync(*answers).data['saved'], 0)
        self.assertEqual(Attempt.objects.count(), 3)
        self.assertEqual(Attempt.objects.filter(is_correct=True).count(), 2)
        self.assertEqual(DailyActivity.objects.filter(answered=1).count(), 3)
        self.assertEqual(LearnerStats.objects.get().current_streak, 3)

    def test_an_answer_sent_online_first_is_not_counted_again(self):
        q = Question.objects.filter(step=self.step1).first()
        a = self.saved(q, 'x1')
        self.client.post(f'/api/learn/questions/{q.id}/answer/', {**a, 'profile': self.profile.id}, format='json')
        self.assertEqual(self.sync(a).data, {'done': ['x1'], 'saved': 0, 'refused': []})
        self.assertEqual(Attempt.objects.count(), 1)

    def test_a_late_sync_does_not_break_a_streak(self):
        qs = list(Question.objects.filter(step=self.step1)[:2])
        self.sync(self.saved(qs[0], 'now'))
        self.sync(self.saved(qs[1], 'older', days_ago=5))
        self.assertEqual(LearnerStats.objects.get().current_streak, 1)
        self.assertEqual(LearnerStats.objects.get().last_active, timezone.localdate())

    def test_levels_can_be_mastered_offline(self):
        qs = list(Question.objects.filter(step=self.step1))
        n = self.step1.mastery_questions
        self.sync(*[self.saved(qs[i % len(qs)], f'm{i}', days_ago=1, minutes=i) for i in range(n)])
        self.assertTrue(StepProgress.objects.filter(step=self.step1, mastered_at__isnull=False).exists())

    def test_locked_levels_and_nonsense_are_refused(self):
        q2 = Question.objects.filter(step=self.step2).first()
        future = {**self.saved(Question.objects.filter(step=self.step1).first(), 'f'),
                  'at': (timezone.now() + timedelta(days=9)).isoformat()}
        res = self.sync(self.saved(q2, 'z'), {'id': 'bad', 'question': 'x'}, 'rubbish', future)
        self.assertEqual(res.data['saved'], 1)
        self.assertEqual(len(res.data['refused']), 2)
        self.assertLessEqual(Attempt.objects.get().created_at, timezone.now())

    def test_only_your_own_profile(self):
        other = get_user_model().objects.create_user(email='o@example.com', username='o', password='pw-123456789')
        self.client.force_authenticate(other)
        self.assertEqual(self.sync().status_code, 404)
