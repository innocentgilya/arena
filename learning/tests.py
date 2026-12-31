from datetime import date, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from payments.models import Payment, SubscriptionPlan
from userauths.models import Profile

from . import engine
from .models import Curriculum, EarnedAchievement, Exam, ExamQuestion, LearnerStats, Question, Step, Topic, WeeklyChallenge

User = get_user_model()


class LearningTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_kenya_maths', stdout=mock.MagicMock())
        cls.topic = Topic.objects.get(slug='indices-and-logarithms', grade__code='form-2')
        cls.step1, cls.step2 = cls.topic.steps.order_by('order')[:2]

    def setUp(self):
        self.user = User.objects.create_user(email='s@example.com', username='s', password='pw-123456789')
        self.profile = Profile.objects.create(user=self.user, name='Amani', school='Hill', grade='Grade 9')
        self.client.force_authenticate(self.user)
        Question.objects.update(status=Question.Status.APPROVED)

    def subscribe(self):
        plan = SubscriptionPlan.objects.create(name='Oak', price=550, max_profiles=2, duration_days=30)
        Payment.objects.create(user=self.user, plan=plan, amount=550, reference='T1', verified=True,
                               valid_until=timezone.localdate() + timedelta(days=30))

    def answer(self, q, right=True, step=None):
        data = {'profile': self.profile.id, 'step': (step or q.step).id}
        if q.kind == Question.Kind.MCQ:
            data['selected_index'] = q.correct_index if right else (q.correct_index + 1) % len(q.choices)
        else:
            data['answer'] = q.answer if right else '999999'
        return self.client.post(f'/api/learn/questions/{q.id}/answer/', data, format='json')

    # ------------------------------------------------------------ seed data

    def test_seed_loads_both_curricula_as_drafts_and_is_repeatable(self):
        self.assertEqual(Topic.objects.filter(curriculum__code='ke-844', subject__slug='mathematics').count(), 67)
        self.assertEqual(Topic.objects.filter(curriculum__code='ke-844', subject__slug='history').count(), 9)
        self.assertTrue(Topic.objects.filter(curriculum__code='ke-cbc', strand='Numbers').exists())
        before = Question.objects.count()
        call_command('seed_kenya_maths', stdout=mock.MagicMock())
        self.assertEqual(Question.objects.count(), before)
        for q in Question.objects.all():
            q.full_clean()  # every starter question is internally consistent

    def test_learners_only_see_approved_questions(self):
        Question.objects.update(status=Question.Status.DRAFT)
        res = self.client.get(f'/api/learn/steps/{self.step1.id}/next/?profile={self.profile.id}')
        self.assertEqual(res.status_code, 404)

    # ------------------------------------------------------------ rules

    def test_marking(self):
        q = Question(kind=Question.Kind.NUMERIC, answer='2/3', tolerance=0.001)
        self.assertTrue(engine.is_correct(q, answer_text='0.667'))
        self.assertTrue(engine.is_correct(q, answer_text=' 2/3 '))
        self.assertFalse(engine.is_correct(q, answer_text='0.6'))
        self.assertFalse(engine.is_correct(q, answer_text='abc'))
        mcq = Question(kind=Question.Kind.MCQ, choices=['a', 'b'], correct_index=1)
        self.assertTrue(engine.is_correct(mcq, selected_index=1))
        self.assertFalse(engine.is_correct(mcq, selected_index=None))

    def test_levels(self):
        self.assertEqual(engine.level_for(0)['level'], 1)
        self.assertEqual(engine.level_for(49)['level'], 1)
        self.assertEqual(engine.level_for(50)['level'], 2)
        self.assertEqual(engine.level_for(150)['level'], 3)

    def test_streak_grows_daily_uses_freeze_then_resets(self):
        stats = LearnerStats.objects.create(profile=self.profile, streak_freezes=1)
        today = date(2026, 12, 10)
        for i in range(3):
            engine._touch_streak(stats, today + timedelta(days=i))
        self.assertEqual(stats.current_streak, 3)
        engine._touch_streak(stats, today + timedelta(days=4))  # missed one day: freeze saves it
        self.assertEqual((stats.current_streak, stats.streak_freezes), (4, 0))
        engine._touch_streak(stats, today + timedelta(days=6))  # missed again, no freeze
        self.assertEqual(stats.current_streak, 1)
        self.assertEqual(stats.longest_streak, 4)

    # ------------------------------------------------------------ practice flow

    def test_level_two_is_locked_until_level_one_is_mastered(self):
        self.subscribe()
        url = f'/api/learn/steps/{self.step2.id}/next/?profile={self.profile.id}'
        self.assertEqual(self.client.get(url).status_code, 403)

        questions = list(self.step1.questions.all())
        res = None
        for i in range(self.step1.mastery_questions):
            res = self.answer(questions[i % len(questions)])
            self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data['mastered_now'])
        self.assertEqual(res.data['progress']['state'], 'mastered')
        self.assertEqual(self.client.get(url).status_code, 200)

        stats = self.client.get(f'/api/learn/stats/?profile={self.profile.id}').data
        self.assertEqual(stats['answered_today'], self.step1.mastery_questions)
        self.assertEqual(stats['streak'], 1)
        self.assertGreater(stats['xp'], self.step1.xp_reward)
        self.assertEqual(stats['continue']['step_id'], self.step1.id)

    def test_stats_carry_what_home_shows(self):
        url = f'/api/learn/stats/?profile={self.profile.id}&curriculum={self.step1.topic.curriculum.code}'
        first = self.client.get(url).data
        self.assertEqual((first['next']['number'], first['next']['answered'], first['next']['choose']), (1, 0, False))
        self.assertIn('next_exam', first)
        self.answer(self.step1.questions.first())  # from now on, Home carries on with this level
        point = self.client.get(url).data['next']
        self.assertEqual((point['step_id'], point['answered']), (self.step1.id, 1))

    def test_free_topic_can_be_chosen_from_the_app(self):
        other = User.objects.create_user(email='o@example.com', username='o', password='S3cure-pass-99')
        theirs = Profile.objects.create(user=other, name='O', grade='Form 1')
        data = {'profile': self.profile.id, 'topic': self.step1.topic_id}
        self.assertEqual(self.client.post('/api/learn/free-topic/', {**data, 'profile': theirs.id}, format='json').status_code, 404)
        self.assertEqual(self.client.post('/api/learn/free-topic/', data, format='json').status_code, 200)
        self.assertEqual(LearnerStats.objects.get(profile=self.profile).free_topic_id, self.step1.topic_id)

    def test_low_accuracy_does_not_master(self):
        questions = list(self.step1.questions.all())
        for i in range(self.step1.mastery_questions):
            res = self.answer(questions[i % len(questions)], right=i % 2 == 0)
        self.assertFalse(res.data['mastered_now'])
        self.assertEqual(res.data['progress']['accuracy'], 50)

    def test_answer_is_hidden_until_answered(self):
        res = self.client.get(f'/api/learn/steps/{self.step1.id}/next/?profile={self.profile.id}')
        self.assertNotIn('correct_index', res.data['question'])
        self.assertNotIn('explanation', res.data['question'])

    def test_other_users_profile_is_refused(self):
        other = User.objects.create_user(email='o@example.com', username='o', password='pw-123456789')
        theirs = Profile.objects.create(user=other, name='X', school='Y', grade='Grade 9')
        res = self.client.get(f'/api/learn/stats/?profile={theirs.id}')
        self.assertEqual(res.status_code, 404)

    # ------------------------------------------------------------ exams

    def test_free_plan_rules_hold_in_the_api(self):
        paid = self.step2.questions.first()
        self.assertEqual(self.answer(paid, step=self.step1).status_code, 403)  # not through a free level
        res = self.client.post(f'/api/learn/questions/{paid.id}/answer/', {'profile': self.profile.id}, format='json')
        self.assertEqual(res.status_code, 403)
        self.assertEqual(self.answer(self.step1.questions.first()).status_code, 200)
        steps = self.client.get(f'/api/learn/topics/{self.topic.id}/?profile={self.profile.id}').data['steps']
        self.assertEqual([s['needs_plan'] for s in steps[:2]], [False, True])
        res = self.client.post('/api/learn/exams/', {'profile': self.profile.id, 'topics': [self.topic.id]}, format='json')
        self.assertEqual(res.status_code, 403)
        exam = Exam.objects.create(profile=self.profile, title='M', kind='monthly', total=1, submitted_at=timezone.now())
        ExamQuestion.objects.create(exam=exam, question=paid, order=1)
        url = f'/api/learn/exams/{exam.id}/?profile={self.profile.id}'
        data = self.client.get(url).data
        self.assertTrue(data['answers_need_plan'])
        self.assertNotIn('explanation', data['items'][0]['question'])
        self.subscribe()
        self.assertIn('explanation', self.client.get(url).data['items'][0]['question'])

    def test_custom_exam_hides_answers_until_submitted_and_grades(self):
        self.subscribe()
        res = self.client.post('/api/learn/exams/', {
            'profile': self.profile.id, 'topics': [self.topic.id], 'count': 5,
            'time_limit_minutes': 10}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(len(res.data['items']), 5)
        self.assertNotIn('correct_index', res.data['items'][0]['question'])
        exam = Exam.objects.get(id=res.data['id'])

        items = list(exam.items.select_related('question'))
        for it in items[:3]:  # answer 3 correctly, leave 2 blank
            q = it.question
            payload = {'profile': self.profile.id, 'order': it.order}
            payload.update({'selected_index': q.correct_index} if q.kind == 'mcq' else {'answer': q.answer})
            self.client.post(f'/api/learn/exams/{exam.id}/answer/', payload, format='json')

        res = self.client.post(f'/api/learn/exams/{exam.id}/submit/', {'profile': self.profile.id},
                               format='json')
        self.assertEqual((res.data['score'], res.data['total']), (3, 5))
        self.assertIn('explanation', res.data['items'][0]['question'])
        self.assertEqual(res.data['stats']['answered_today'], 3)

        again = self.client.post(f'/api/learn/exams/{exam.id}/submit/', {'profile': self.profile.id},
                                 format='json')
        self.assertEqual(again.data['stats']['answered_today'], 3)  # no double counting

    def test_exam_needs_questions(self):
        self.subscribe()
        empty = Topic.objects.get(slug='natural-numbers')
        res = self.client.post('/api/learn/exams/', {'profile': self.profile.id, 'topics': [empty.id]},
                               format='json')
        self.assertEqual(res.status_code, 400)


class DraftCommandTests(APITestCase):
    def test_drafts_are_saved_for_review_and_bad_ones_skipped(self):
        from io import StringIO

        from .management.commands.draft_questions import DraftBatch, DraftQuestion
        call_command('seed_kenya_maths', stdout=StringIO())
        topic = Topic.objects.get(slug='surds')
        good = DraftQuestion(kind='mcq', difficulty=2, stem=r'Simplify $\sqrt{50}$.',
                             choices=[r'$5\sqrt{2}$', r'$2\sqrt{5}$', r'$25\sqrt{2}$', '$10$'],
                             correct_index=0, answer='', explanation=r'$\sqrt{25 \times 2} = 5\sqrt{2}$.',
                             hint='Find a square factor.')
        bad = good.model_copy(update={'stem': 'Broken', 'choices': ['a', 'b']})
        final = mock.Mock(stop_reason='end_turn', parsed_output=DraftBatch(questions=[good, bad]),
                          usage=mock.Mock(input_tokens=10, output_tokens=20))
        client = mock.MagicMock()
        client.beta.messages.stream.return_value.__enter__.return_value.get_final_message.return_value = final

        before = set(Question.objects.filter(topic=topic).values_list('id', flat=True))
        with mock.patch('anthropic.Anthropic', return_value=client):
            call_command('draft_questions', topic=topic.id, count=2, stdout=StringIO())

        saved = Question.objects.filter(topic=topic).exclude(id__in=before).get()  # the broken one is skipped
        self.assertEqual((saved.status, saved.source), (Question.Status.DRAFT, Question.Source.AI))
        saved.full_clean()
        kwargs = client.beta.messages.stream.call_args.kwargs
        self.assertEqual(kwargs['model'], 'claude-opus-5-5')
        self.assertIn('Form 3', kwargs['messages'][0]['content'])


class CompeteTests(APITestCase):
    """Weekly challenges, leaderboards, trophies and celebrations."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_kenya_maths', stdout=mock.MagicMock())
        Question.objects.update(status=Question.Status.APPROVED)
        cls.topic = Topic.objects.get(slug='indices-and-logarithms', grade__code='form-2')
        cls.step1 = cls.topic.steps.order_by('order').first()

    def setUp(self):
        self.user = User.objects.create_user(email='c@example.com', username='c', password='pw-123456789')
        self.me = Profile.objects.create(user=self.user, name='Amani Kiptoo', school='Hill', grade='Form 2')
        other = User.objects.create_user(email='o@example.com', username='o', password='pw-123456789')
        self.rival = Profile.objects.create(user=other, name='Zawadi', school='Hill', grade='Form 2')
        self.client.force_authenticate(self.user)

    def take(self, profile, right):
        """Take this week's 8-4-4 challenge, answering `right` questions correctly."""
        from . import challenges, services
        ch = challenges.current(Curriculum.objects.get(code='ke-844'))
        exam = challenges.start(profile, ch)
        for it in exam.items.select_related('question'):
            q = it.question
            good = it.order <= right
            if q.kind == Question.Kind.MCQ:
                services.save_exam_answer(exam, it.order, q.correct_index if good else (q.correct_index + 1) % len(q.choices))
            else:
                services.save_exam_answer(exam, it.order, answer_text=q.answer if good else '999999')
        services.submit_exam(exam)
        return ch, exam

    def test_challenge_is_shared_one_attempt_and_ranked(self):
        res = self.client.get(f'/api/learn/challenges/current/?profile={self.me.id}&curriculum=ke-844')
        self.assertEqual(res.status_code, 200)
        cid = res.data['id']
        self.assertEqual(res.data['question_count'], 15)
        self.assertIsNone(res.data['attempt'])

        start = self.client.post(f'/api/learn/challenges/{cid}/start/', {'profile': self.me.id}, format='json')
        self.assertEqual(start.status_code, 201)
        again = self.client.post(f'/api/learn/challenges/{cid}/start/', {'profile': self.me.id}, format='json')
        self.assertEqual(again.data['id'], start.data['id'])  # one attempt only
        self.assertNotIn('correct_index', start.data['items'][0]['question'])

        ch, rival_exam = self.take(self.rival, right=12)
        self.assertEqual(sorted(rival_exam.config), ['challenge'])
        self.assertEqual([i.question_id for i in rival_exam.items.order_by('order')], ch.question_ids)

        submit = self.client.post(f'/api/learn/exams/{start.data["id"]}/submit/', {'profile': self.me.id},
                                  format='json')
        self.assertEqual(submit.data['rank'], 2)  # no answers: behind the rival
        self.assertEqual(submit.data['xp_earned'], ch.bonus_xp)
        board = self.client.get(f'/api/learn/challenges/{cid}/leaderboard/?profile={self.me.id}').data
        self.assertEqual([r['name'] for r in board['rows']], ['@zawadi', '@amani.k'])
        self.assertTrue(board['rows'][1]['is_me'])

    def test_closed_week_gives_placing_trophies_once_and_celebrates_them(self):
        from . import challenges
        ch, _ = self.take(self.me, right=10)
        self.take(self.rival, right=5)
        WeeklyChallenge.objects.filter(id=ch.id).update(week_start=ch.week_start - timedelta(days=7))
        challenges.current(ch.curriculum)  # opening the new week closes the old one
        self.assertTrue(WeeklyChallenge.objects.get(id=ch.id).finalized)
        codes = set(EarnedAchievement.objects.filter(profile=self.me).values_list('code', flat=True))
        self.assertTrue({'challenge-win', 'challenge-podium', 'challenge-top10', 'challenge-1'} <= codes)
        self.assertNotIn('challenge-win', set(self.rival.achievements.values_list('code', flat=True)))

        stats = self.client.get(f'/api/learn/stats/?profile={self.me.id}').data
        self.assertIn('Trophy unlocked: Champion', [c['title'] for c in stats['celebrations']])
        again = self.client.get(f'/api/learn/stats/?profile={self.me.id}').data
        self.assertEqual(again['celebrations'], [])  # shown once

    def test_xp_leaderboard_by_period_and_scope(self):
        engine.award(self.me, answered=1, correct=1, xp=40)
        engine.award(self.rival, answered=1, correct=1, xp=90)
        far = Profile.objects.create(user=self.rival.user, name='Baraka', school='Lake', grade='Form 4')
        engine.award(far, answered=1, correct=1, xp=500)
        LearnerStats.objects.filter(profile=self.rival).update(xp=1000)  # old XP from earlier weeks

        week = self.client.get(f'/api/learn/leaderboard/?profile={self.me.id}&period=week').data
        self.assertEqual([r['name'] for r in week['rows']], ['@baraka', '@zawadi', '@amani.k'])
        self.assertEqual(week['me']['rank'], 3)
        school = self.client.get(f'/api/learn/leaderboard/?profile={self.me.id}&period=week&scope=school').data
        self.assertEqual([r['name'] for r in school['rows']], ['@zawadi', '@amani.k'])
        alltime = self.client.get(f'/api/learn/leaderboard/?profile={self.me.id}&period=all').data
        self.assertEqual(alltime['rows'][0]['name'], '@zawadi')

    def test_trophies_and_celebrations_from_practice(self):
        q = self.step1.questions.filter(kind=Question.Kind.MCQ).first()
        res = self.client.post(f'/api/learn/questions/{q.id}/answer/', {
            'profile': self.me.id, 'step': self.step1.id, 'selected_index': q.correct_index}, format='json')
        titles = [c['title'] for c in res.data['celebrations']]
        self.assertIn('Trophy unlocked: First step', titles)
        res = self.client.post(f'/api/learn/questions/{q.id}/answer/', {
            'profile': self.me.id, 'step': self.step1.id, 'selected_index': q.correct_index}, format='json')
        self.assertNotIn('Trophy unlocked: First step', [c['title'] for c in res.data['celebrations']])

        data = self.client.get(f'/api/learn/trophies/?profile={self.me.id}').data
        self.assertEqual(data['earned'], 1)
        century = next(t for t in data['trophies'] if t['code'] == 'answers-100')
        self.assertEqual((century['earned'], century['progress'], century['target']), (False, 2, 100))

    def test_fast_and_perfect_exam_trophies(self):
        from . import services
        User.objects.filter(id=self.user.id).update(is_staff=True)  # building a test needs full access
        self.me.refresh_from_db()
        self.me.user.refresh_from_db()
        exam = services.create_exam(self.me, [self.topic.id], count=10, time_limit_minutes=30)
        for it in exam.items.select_related('question'):
            q = it.question
            if q.kind == Question.Kind.MCQ:
                services.save_exam_answer(exam, it.order, q.correct_index)
            else:
                services.save_exam_answer(exam, it.order, answer_text=q.answer)
        services.submit_exam(exam)
        titles = [c['title'] for c in exam.celebrations]
        self.assertIn('Perfect score!', titles)
        self.assertIn('Trophy unlocked: Speed runner', titles)
        self.assertIn('Trophy unlocked: Flawless', titles)

    def test_daily_goal_celebration(self):
        from . import services
        services.set_daily_goal(self.me, 1)
        q = self.step1.questions.first()
        result = services.answer(self.me, q, self.step1, selected_index=q.correct_index, answer_text=q.answer)
        self.assertIn('goal', [c['kind'] for c in result['celebrations']])


def sit(exam, right):
    """Answer an exam, getting the first `right` questions correct, and submit it."""
    from . import services
    for it in exam.items.select_related('question'):
        q, good = it.question, it.order <= right
        if q.kind == Question.Kind.MCQ:
            services.save_exam_answer(exam, it.order, q.correct_index if good else (q.correct_index + 1) % len(q.choices))
        else:
            services.save_exam_answer(exam, it.order, answer_text=q.answer if good else '999999')
    services.submit_exam(exam)
    return exam


class MonthlyAndTournamentTests(APITestCase):
    """Phase 3: monthly exams and knockout tournaments."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_kenya_maths', stdout=mock.MagicMock())
        Question.objects.update(status=Question.Status.APPROVED)
        cls.curriculum = Curriculum.objects.get(code='ke-844')

    def setUp(self):
        self.user = User.objects.create_user(email='m@example.com', username='m', password='pw-123456789')
        self.me = Profile.objects.create(user=self.user, name='Amani Kiptoo', school='Hill', grade='Grade 10')
        other = User.objects.create_user(email='r@example.com', username='r', password='pw-123456789')
        self.rival = Profile.objects.create(user=other, name='Zawadi Otieno', school='Hill', grade='Grade 10')
        self.client.force_authenticate(self.user)

    # ------------------------------------------------------------ monthly exams

    def test_monthly_exam_is_separate_longer_and_awards_placings(self):
        from django.utils import timezone

        from . import achievements, challenges
        res = self.client.get(f'/api/learn/challenges/current/?profile={self.me.id}&curriculum=ke-844&kind=monthly')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['kind'], 'monthly')
        self.assertEqual(res.data['time_limit_minutes'], 60)
        pool = Question.objects.filter(topic__curriculum=self.curriculum).count()
        self.assertEqual(res.data['question_count'], min(40, pool))
        self.assertEqual(res.data['title'], f'{timezone.localdate():%B %Y} exam')
        weekly = challenges.current(self.curriculum)
        self.assertNotEqual(weekly.id, res.data['id'])

        monthly = WeeklyChallenge.objects.get(id=res.data['id'])
        start = self.client.post(f'/api/learn/challenges/{monthly.id}/start/', {'profile': self.me.id}, format='json')
        exam = Exam.objects.get(id=start.data['id'])
        self.assertEqual(exam.kind, Exam.Kind.MONTHLY)
        sit(exam, right=8)
        self.assertGreaterEqual(exam.xp_earned, 75)  # taking-part bonus
        sit(challenges.start(self.rival, monthly), right=3)
        done = self.client.post(f'/api/learn/exams/{exam.id}/submit/', {'profile': self.me.id}, format='json')
        self.assertEqual((done.data['rank'], done.data['players']), (1, 2))
        self.assertIn('monthly-1', {t['code'] for t in achievements.check(self.me)} |
                      set(EarnedAchievement.objects.filter(profile=self.me).values_list('code', flat=True)))

        # once the month is over, the winner gets their trophies
        WeeklyChallenge.objects.filter(id=monthly.id).update(week_start=monthly.week_start - timedelta(days=62))
        challenges.current(self.curriculum, challenges.MONTHLY)
        mine = set(EarnedAchievement.objects.filter(profile=self.me).values_list('code', flat=True))
        self.assertTrue({'monthly-top10', 'monthly-podium', 'monthly-win'} <= mine)
        self.assertNotIn('monthly-win', set(EarnedAchievement.objects.filter(profile=self.rival).values_list('code', flat=True)))

    # ------------------------------------------------------------ tournaments

    def make_tournament(self, grade=''):
        from django.utils import timezone

        from .models import Tournament, TournamentRound
        now = timezone.now()
        t = Tournament.objects.create(title='Form 2 Maths Cup', curriculum=self.curriculum, for_grade=grade,
                                      prize='Certificate', winner_xp=300)
        TournamentRound.objects.create(tournament=t, number=1, name='Qualifier', opens_at=now - timedelta(hours=1),
                                       closes_at=now + timedelta(hours=1), question_count=10,
                                       time_limit_minutes=15, advance=1)
        TournamentRound.objects.create(tournament=t, number=2, name='Final', opens_at=now + timedelta(hours=1),
                                       closes_at=now + timedelta(hours=2), question_count=10, time_limit_minutes=15)
        return t

    def close_round(self, t, number):
        """Move the clock: round `number` has closed and the next one is open."""
        from django.utils import timezone
        now = timezone.now()
        t.rounds.filter(number=number).update(opens_at=now - timedelta(hours=3), closes_at=now - timedelta(hours=2))
        t.rounds.filter(number=number + 1).update(opens_at=now - timedelta(hours=1), closes_at=now + timedelta(hours=1))

    def test_knockout_tournament_from_join_to_champion(self):
        from . import tournaments
        from .models import TournamentEntry
        t = self.make_tournament()
        listed = self.client.get(f'/api/learn/tournaments/?profile={self.me.id}')
        self.assertEqual(listed.data[0]['status'], 'live')
        self.assertTrue(listed.data[0]['can_join'])

        # must join before playing
        no = self.client.post(f'/api/learn/tournaments/{t.id}/rounds/1/start/', {'profile': self.me.id}, format='json')
        self.assertEqual(no.status_code, 400)
        self.assertEqual(self.client.post(f'/api/learn/tournaments/{t.id}/join/', {'profile': self.me.id},
                                          format='json').status_code, 201)
        tournaments.join(t, self.rival)

        r1 = self.client.post(f'/api/learn/tournaments/{t.id}/rounds/1/start/', {'profile': self.me.id}, format='json')
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r1.data['kind'], 'tournament')
        sit(Exam.objects.get(id=r1.data['id']), right=9)
        rnd1 = t.rounds.get(number=1)
        sit(tournaments.start_round(rnd1, self.rival), right=4)
        # the final is not open yet
        with self.assertRaises(tournaments.TournamentError):
            tournaments.start_round(t.rounds.get(number=2), self.me)

        self.close_round(t, 1)
        page = self.client.get(f'/api/learn/tournaments/{t.id}/?profile={self.me.id}')
        self.assertEqual(page.data['my_status'], 'Still in')
        self.assertTrue(page.data['round_list'][1]['can_start'])
        self.assertIn('tournament-final', {c.get('code') for c in page.data['celebrations']} |
                      set(EarnedAchievement.objects.filter(profile=self.me).values_list('code', flat=True)))
        self.assertEqual(TournamentEntry.objects.get(profile=self.rival).out_in_round, 1)
        with self.assertRaises(tournaments.TournamentError):  # knocked out
            tournaments.start_round(t.rounds.get(number=2), self.rival)

        xp_before = LearnerStats.objects.get(profile=self.me).xp
        final = tournaments.start_round(t.rounds.get(number=2), self.me)
        sit(final, right=7)
        t.rounds.filter(number=2).update(closes_at=final.submitted_at)  # the final is over
        tournaments.refresh(t)
        entry = TournamentEntry.objects.get(profile=self.me)
        self.assertEqual(entry.final_rank, 1)
        self.assertEqual(tournaments.summary(t, self.me)['my_status'], 'Champion')
        self.assertEqual(LearnerStats.objects.get(profile=self.me).xp, xp_before + final.xp_earned + 300)
        self.assertTrue({'tournament-join', 'tournament-advance', 'tournament-final', 'tournament-podium',
                         'tournament-win'} <= set(EarnedAchievement.objects.filter(profile=self.me)
                                                  .values_list('code', flat=True)))
        tournaments.refresh(t)  # settling twice changes nothing
        self.assertEqual(LearnerStats.objects.get(profile=self.me).xp, xp_before + final.xp_earned + 300)

    def test_joining_rules(self):
        from django.utils import timezone

        from . import tournaments
        t = self.make_tournament(grade='Grade 12')
        ok, reason = tournaments.can_join(t, self.me)
        self.assertFalse(ok)
        self.assertIn('Grade 12', reason)
        t.for_grade = ''
        t.save()
        t.rounds.filter(number=1).update(closes_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(tournaments.can_join(t, self.me), (False, 'Joining has closed.'))
        t.is_published = False
        t.save()
        self.assertEqual(self.client.get(f'/api/learn/tournaments/{t.id}/?profile={self.me.id}').status_code, 404)

    def test_create_tournament_command(self):
        from .models import Tournament
        call_command('create_tournament', '--title', 'Cup', '--curriculum', 'ke-844', '--starts', '2027-01-11',
                     '--rounds', '3', '--days', '7', stdout=mock.MagicMock())
        t = Tournament.objects.get(title='Cup')
        self.assertEqual([r.name for r in t.rounds.all()], ['Qualifier', 'Semi-final', 'Final'])
        self.assertEqual([r.advance for r in t.rounds.all()], [32, 8, None])
        self.assertEqual((t.rounds.last().closes_at - t.rounds.first().opens_at).days, 21)


class SyllabusDataTests(SimpleTestCase):
    """The drafted question banks stay well formed: one right answer, numbers that parse, closed maths."""

    def test_question_banks_are_well_formed(self):
        from fractions import Fraction

        from learning.syllabus.notes import NOTES
        from learning.syllabus.subjects import PATHS

        for path in PATHS:
            notes = NOTES.get(path['topic'])
            self.assertIsNotNone(notes, f"{path['topic']} has no notes")
            self.assertEqual(len(notes['levels']), len(path['steps']), path['topic'])
            self.assertNotIn('$', path['description'], path['topic'])
            for step in path['steps']:
                where = f"{path['topic']} / {step['title']}"
                self.assertNotIn('$', step['title'] + step['objective'], where)
                for q in step['questions']:
                    if isinstance(q, dict):
                        Fraction(q['answer'])
                        texts = [q['stem'], q['explanation']]
                    else:
                        _, stem, choices, correct, explanation = q
                        self.assertEqual(len(set(choices)), 4, stem)
                        self.assertIn(correct, range(4), stem)
                        self.assertTrue(explanation, stem)
                        texts = [stem, explanation, *choices]
                    for text in texts:
                        self.assertEqual(text.count('$') % 2, 0, f'{where}: {text}')
