import io
import json
import re
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from learning import achievements, services
from learning.models import Exam, LearnerStats, Question, Step, StepProgress, Subject, Topic
from library.test_files import pdf_bytes
from library.models import Book, UserBook
from payments.models import Payment, SubscriptionPlan
from social.models import AskQuestion
from userauths.models import Profile
from web import legal

User = get_user_model()
MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA,
                   STORAGES={'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class WebAppTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_kenya_maths', stdout=mock.MagicMock())
        Question.objects.update(status=Question.Status.APPROVED)
        cls.topic = Topic.objects.get(slug='indices-and-logarithms', grade__code='form-2')
        cls.step1, cls.step2 = cls.topic.steps.order_by('order')[:2]

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(email='amani@example.com', username='Amani', password='pw-123456789')
        self.profile = Profile.objects.create(user=self.user, name='Amani Wanjiku', school='Hill', grade='Grade 10')

    def sign_in(self):
        return self.client.post('/signin/', {'email': 'amani@example.com', 'password': 'pw-123456789'})

    def subscribe(self):
        plan = SubscriptionPlan.objects.create(name='Oak', price=550, max_profiles=2, duration_days=30)
        Payment.objects.create(user=self.user, plan=plan, amount=550, reference='T1', verified=True,
                               valid_until=timezone.localdate() + timedelta(days=30))

    # ------------------------------------------------------------ accounts

    def test_pages_need_sign_in(self):
        res = self.client.get('/dashboard/')
        self.assertRedirects(res, '/signin/?next=/dashboard/', fetch_redirect_response=False)
        self.assertContains(self.client.get('/'), 'Practice makes')

    def test_sign_in_with_one_profile_goes_straight_home(self):
        res = self.sign_in()
        self.assertRedirects(res, '/dashboard/', fetch_redirect_response=False)
        page = self.client.get('/dashboard/')
        self.assertContains(page, ', Amani</p>')  # real name for the learner themselves
        self.assertContains(page, '<span>Learn</span>')  # side bar with labels

    @override_settings(SITE_URL='https://arena.test')
    def test_forgotten_password_is_reset_by_email(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.assertContains(self.client.get('/signin/'), 'href="/password/forgot/"')
        old_app = self.client.post('/api/auth/login/', {'email': 'amani@example.com', 'password': 'pw-123456789'},
                                   content_type='application/json').json()
        bearer = {'Authorization': f"Bearer {old_app['access']}"}
        self.assertEqual(self.client.get('/api/auth/me/', headers=bearer).status_code, 200)

        def renew():
            return self.client.post('/api/auth/refresh/', {'refresh': old_app['refresh']},
                                    content_type='application/json').status_code
        self.assertEqual(renew(), 200)

        # an unknown email gets the same page and no message
        for email, sent in (('nobody@example.com', 0), ('Amani@example.com', 1), ('amani@example.com', 1)):
            res = self.client.post('/password/forgot/', {'email': email}, headers={'host': 'localhost'})
            self.assertRedirects(res, '/password/sent/')
            self.assertEqual(len(mail.outbox), sent)  # the third is too soon after the second
        self.assertEqual(mail.outbox[0].to, ['amani@example.com'])
        link = re.search(r'https://arena\.test(/password/new/\S+)', mail.outbox[0].body).group(1)

        form = self.client.get(link, follow=True)
        self.assertContains(form, 'Save new password')
        url = form.redirect_chain[-1][0]
        self.assertContains(self.client.post(url, {'new_password1': '12345678', 'new_password2': '12345678'}), 'too common')
        res = self.client.post(url, {'new_password1': 'mango-tree-42', 'new_password2': 'mango-tree-42'}, follow=True)
        self.assertContains(res, 'Your password is changed')
        self.assertContains(self.sign_in(), 'Wrong password')
        self.assertEqual(self.client.get('/api/auth/me/', headers=bearer).status_code, 401)
        self.assertEqual(renew(), 401)  # the app then shows its sign-in screen
        self.assertContains(self.client.get(link, follow=True), 'Send a new link')  # works once
        self.assertRedirects(self.client.post('/signin/', {'email': 'amani@example.com', 'password': 'mango-tree-42'}),
                             '/dashboard/', fetch_redirect_response=False)

    def test_a_mail_outage_does_not_break_the_forgotten_password_page(self):
        cache.clear()
        self.addCleanup(cache.clear)
        with mock.patch('web.password_reset.send_mail', side_effect=OSError), self.assertLogs('web.password_reset'):
            self.assertRedirects(self.client.post('/password/forgot/', {'email': 'amani@example.com'}), '/password/sent/')
        self.client.post('/password/forgot/', {'email': 'amani@example.com'})
        self.assertEqual(len(mail.outbox), 1)  # can try again straight away

    def sign_up(self, **extra):
        return self.client.post('/signup/', {'grade': 'Form 2', 'username': 'Baraka', 'email': 'b2@example.com',
                                             'password': 'a-long-pass-99', 'accept_terms': 'on',
                                             'adult_or_allowed': 'on', **extra})

    def test_student_goes_from_sign_up_to_the_first_question(self):
        self.assertContains(self.client.get('/signup/'), 'Which class are you in?')
        res = self.sign_up()
        profile = Profile.objects.get(user__email='b2@example.com')
        self.assertEqual((profile.name, profile.grade, profile.school), ('Baraka', 'Form 2', ''))
        self.assertEqual(profile.user.account_type, 'student')
        self.assertFalse(profile.user.weekly_report)
        step = Step.objects.get(id=int(res.url.strip('/').split('/')[-1]))
        self.assertEqual((step.order, step.topic.grade.code), (1, 'form-2'))
        page = self.client.get(res.url)
        self.assertContains(page, 'class="practice-form"')
        self.assertNotContains(page, 'level-notes" open')

    def test_class_without_levels_starts_with_revision(self):
        self.assertContains(self.client.get('/signup/'), 'You can start with Form 3 revision now.')
        res = self.sign_up(grade='Form 4')
        step = Step.objects.get(id=int(res.url.strip('/').split('/')[-1]))
        self.assertEqual(step.topic.grade.code, 'form-3')
        self.assertContains(self.client.get('/dashboard/'), 'here is Form 3 to revise')
        learn = self.client.get('/learn/')
        self.assertEqual(learn.context['grade'], 'form-3')
        self.assertContains(learn, 'Topics for Form 4 are being written')

    def test_parent_signs_up_and_sees_progress(self):
        self.assertContains(self.sign_up(who='parent'), 'Type your child')
        self.assertFalse(User.objects.filter(email='b2@example.com').exists())
        self.assertRedirects(self.sign_up(who='parent', child_name='Zuri'), '/parents/', fetch_redirect_response=False)
        user = User.objects.get(email='b2@example.com')
        self.assertEqual((user.account_type, user.weekly_report), ('parent', True))
        self.assertContains(self.client.get('/parents/'), "Zuri hasn't started yet")
        child = user.user_profiles.get()
        for q in self.step1.questions.all()[:5]:
            services.answer(child, q, self.step1, 99, 'wrong')
        page = self.client.get('/parents/')
        self.assertContains(page, '1 of 7')
        self.assertContains(page, 'Indices and Logarithms, 0% right')
        self.assertNotContains(page, 'Amani')  # only their own children
        self.client.get('/signout/')
        res = self.client.post('/signin/', {'email': 'b2@example.com', 'password': 'a-long-pass-99'})
        self.assertRedirects(res, '/parents/', fetch_redirect_response=False)
        self.client.post('/parents/report/', {'on': '0'})
        user.refresh_from_db()
        self.assertFalse(user.weekly_report)

    def test_weekly_parent_email_goes_once_on_sunday(self):
        from datetime import datetime
        from learning import engine

        def run(day):
            with mock.patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime(2027, 3, day, 9))):
                call_command('send_renewal_reminders', stdout=mock.MagicMock())
            return len(mail.outbox)
        User.objects.filter(id=self.user.id).update(weekly_report=True, date_joined=timezone.make_aware(datetime(2027, 3, 8)))
        with mock.patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime(2027, 3, 10, 9))):
            engine.award(self.profile, answered=8, correct=6, xp=80)
        self.assertEqual([run(13), run(14), run(14), run(15)], [0, 1, 1, 1])  # Saturday, Sunday twice, Monday
        message = mail.outbox[0]
        self.assertEqual(message.subject, "Amani's maths this week")
        self.assertIn('Practised on 1 of 7 days', message.body)
        self.assertIn('Answered 8 questions, 75% right', message.body)
        self.assertEqual(run(21), 2)
        self.assertEqual(run(28), 3)
        User.objects.filter(id=self.user.id).update(weekly_report=False)
        self.assertEqual(run(31), 3)
        User.objects.filter(id=self.user.id).update(weekly_report=True, report_sent_on=None)
        with mock.patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime(2027, 6, 6, 9))):
            call_command('send_parent_reports', stdout=mock.MagicMock())
        self.assertEqual(len(mail.outbox), 3)  # nobody has practised for months

    # ------------------------------------------------------------ the Free plan

    def master(self, step):
        StepProgress.objects.create(profile=self.profile, step=step, mastered_at=timezone.now())

    def test_free_plan_opens_level_one_and_one_chosen_topic(self):
        self.sign_in()
        self.assertContains(self.client.get(f'/learn/topic/{self.topic.id}/'), 'Paid plan')
        self.master(self.step1)
        url = f'/learn/level/{self.step2.id}/'
        page = self.client.get(url)
        self.assertContains(page, 'Free: make this your topic')
        self.assertNotContains(page, 'practice-form')
        q = self.step2.questions.first()
        self.assertNotContains(self.client.post(url, {'question': q.id, 'choice': 0}), 'The working')
        notes = self.client.get(f'/learn/topic/{self.topic.id}/notes/')
        self.assertContains(notes, 'id="level-1"')
        self.assertNotContains(notes, 'id="level-2"')

        self.client.post(f'/learn/topic/{self.topic.id}/free/')
        self.assertContains(self.client.get(url), 'practice-form')
        self.client.post(url, {'question': q.id, 'choice': 0, 'answer': '1'})
        other = Topic.objects.filter(steps__isnull=False).exclude(id=self.topic.id).first()
        res = self.client.post(f'/learn/topic/{other.id}/free/', follow=True)  # started, so it can't be swapped
        self.assertContains(res, 'can no longer be changed')
        first, second = other.steps.order_by('order')[:2]
        self.assertContains(self.client.get(f'/learn/level/{first.id}/'), 'practice-form')
        self.master(first)
        self.assertNotContains(self.client.get(f'/learn/level/{second.id}/'), 'practice-form')
        self.subscribe()
        self.assertContains(self.client.get(f'/learn/level/{second.id}/'), 'practice-form')

    def test_home_always_points_at_something_open(self):
        self.profile.grade = 'Form 2'
        self.profile.save()
        self.sign_in()
        hero = self.client.get('/dashboard/').context['hero']
        self.assertEqual(hero['number'], 1)
        LearnerStats.objects.update_or_create(profile=self.profile, defaults={'free_topic': self.topic})
        for step in self.topic.steps.all():
            self.master(step)
        for _ in range(30):  # walks through every free level, then says so
            page = self.client.get('/dashboard/')
            hero = page.context['hero']
            if hero is None:
                break
            self.assertContains(self.client.get(f"/learn/level/{hero['step'].id}/"), 'practice-form')
            self.master(hero['step'])
        self.assertContains(page, 'everything ready on the Free plan')

    def test_free_monthly_exam_shows_the_score_not_the_answers(self):
        from learning import challenges
        self.sign_in()
        paper = challenges.current(self.topic.curriculum, challenges.MONTHLY)
        self.client.post(f'/compete/challenge/{paper.id}/start/')
        exam = Exam.objects.get(profile=self.profile)
        self.client.post(f'/exams/{exam.id}/submit/')
        page = self.client.get(f'/exams/{exam.id}/')
        self.assertContains(page, 'See where you lost marks')
        self.assertNotContains(page, 'class="review"')
        self.subscribe()
        page = self.client.get(f'/exams/{exam.id}/')
        self.assertContains(page, 'class="review"')
        self.assertContains(page, 'Topics to fix first')

    def test_plans_page_starts_with_free(self):
        self.sign_in()
        self.assertContains(self.client.get('/plans/'), 'Your plan')
        for url in ('/exams/new/',):
            self.assertRedirects(self.client.get(url), '/plans/', fetch_redirect_response=False)
        self.subscribe()
        self.assertNotContains(self.client.get('/plans/'), 'class="your-plan"')

    def test_fan_lights_feathers_with_progress(self):
        from web.templatetags.brand import fan, lit
        self.assertEqual([lit(0, 8), lit(1, 8), lit(7, 8), lit(8, 8), lit(1, 20), lit(19, 20)], [0, 1, 7, 8, 1, 7])
        self.assertEqual(fan(3, 8).count('#d5e0f5'), 5)  # five feathers still to light
        self.assertEqual(fan(8, 8, mastered=False).count('#d5e0f5'), 1)  # all answered, not mastered

    def test_exam_scores_by_month(self):
        self.sign_in()
        self.assertContains(self.client.get('/exams/'), 'your score for each month shows here')
        for days, score in ((70, 4), (1, 9)):
            Exam.objects.create(profile=self.profile, title='Mock', total=10, score=score,
                                submitted_at=timezone.now() - timedelta(days=days))
        scores = self.client.get('/exams/').context['scores']
        self.assertEqual([b['pct'] for b in scores['bars']], [40, 90])
        self.assertEqual(scores['up'], 50)

    def test_wrong_password_is_refused(self):
        res = self.client.post('/signin/', {'email': 'amani@example.com', 'password': 'nope'})
        self.assertContains(res, 'Wrong password')
        self.assertNotIn('_auth_user_id', self.client.session)
        res = self.client.post('/signin/', {'email': 'nobody@example.com', 'password': 'nope'})
        self.assertContains(res, 'No account uses this email')

    def test_sign_up_without_a_class(self):
        res = self.client.post('/signup/', {'username': 'Baraka', 'email': 'B@Example.com',
                                            'password': 'long-pass-1234', 'accept_terms': 'on',
                                            'adult_or_allowed': 'on'})
        self.assertRedirects(res, '/profiles/new/', fetch_redirect_response=False)
        self.assertEqual(self.client.get('/profiles/new/').status_code, 200)  # no payment asked
        user = User.objects.get(email='b@example.com')
        self.assertEqual(user.terms_version, legal.VERSION)
        self.assertIsNotNone(user.terms_accepted_at)

    def test_no_account_without_accepting_the_terms(self):
        data = {'username': 'Baraka', 'email': 'b@example.com', 'password': 'long-pass-1234'}
        for extra, error in (({'adult_or_allowed': 'on'}, 'Please accept the terms'),
                             ({'accept_terms': 'on'}, 'ask your parent or guardian first')):
            self.assertContains(self.client.post('/signup/', {**data, **extra}), error)
        self.assertRedirects(self.client.post('/accounts/signup/', data), '/signup/')  # no way round it
        self.assertFalse(User.objects.filter(email='b@example.com').exists())

    def test_terms_and_privacy_pages(self):
        for url, text in (('/terms/', 'Cancellations and refunds'), ('/privacy/', 'Children and parents')):
            page = self.client.get(url)
            self.assertContains(page, text)
            self.assertContains(page, 'mailto:info@studyarena.co.ke')
        self.assertContains(self.client.get('/signup/'), 'href="/terms/"')

    def test_community_shows_usernames_not_real_names(self):
        self.sign_in()
        other = Profile.objects.create(user=User.objects.create_user(email='z@example.com', username='z', password='x'),
                                       name='Zuri Mwangi', school='Hill', grade='Form 2')
        q = AskQuestion.objects.create(inquirer=other, subject='Maths', topic='Surds', question_text='How?')
        for url in ('/community/', f'/community/{q.id}/'):
            page = self.client.get(url)
            self.assertContains(page, '@' + other.handle)
            self.assertNotContains(page, 'Zuri Mwangi')

    def test_a_second_profile_needs_a_plan(self):
        self.sign_in()
        self.assertRedirects(self.client.get('/profiles/new/'), '/plans/', fetch_redirect_response=False)
        self.subscribe()
        res = self.client.post('/profiles/new/', {'name': 'Zawadi', 'school': 'Hill', 'grade': 'Grade 8'})
        self.assertRedirects(res, '/dashboard/', fetch_redirect_response=False)
        self.assertEqual(self.client.session['profile_id'], Profile.objects.get(name='Zawadi').id)

    def test_cannot_use_someone_elses_profile(self):
        other = get_user_model().objects.create_user(email='o@example.com', username='o', password='pw-123456789')
        theirs = Profile.objects.create(user=other, name='Other', school='X', grade='Grade 9')
        self.sign_in()
        self.assertEqual(self.client.post(f'/profiles/{theirs.id}/use/').status_code, 404)

    def test_old_pages_redirect_to_the_new_web_app(self):
        self.assertRedirects(self.client.get('/user/sign-in/'), '/signin/', fetch_redirect_response=False)
        self.assertRedirects(self.client.get(f'/profile/{self.profile.id}/home/'), '/library/',
                             fetch_redirect_response=False)
        self.assertRedirects(self.client.get(f'/books/Grade 10/{self.profile.id}/'), '/library/?grade=Grade%2010',
                             fetch_redirect_response=False)

    # ------------------------------------------------------------ learning

    def test_learn_and_level_path(self):
        self.sign_in()
        self.assertContains(self.client.get('/learn/'), 'Indices and Logarithms')
        page = self.client.get(f'/learn/topic/{self.topic.id}/')
        self.assertContains(page, 'Level 1')
        self.assertContains(page, 'Locked')

    def test_learn_lists_subjects_and_coming_soon(self):
        self.sign_in()
        page = self.client.get('/learn/')
        for name in ('Mathematics', 'Physics', 'Chemistry', 'Biology', 'Geography', 'History', 'Social Studies', 'Music'):
            self.assertContains(page, name)
        self.assertContains(page, 'Indices and Logarithms')
        # The button shows the subject that is open.
        self.assertContains(page, '<summary title="Change subject">Mathematics</summary>', html=False)
        page = self.client.get('/learn/?subject=physics')
        self.assertContains(page, 'Physics is coming soon')
        self.assertContains(page, '<summary title="Change subject">Physics</summary>', html=False)
        self.assertNotContains(page, 'Indices and Logarithms')
        # The choice is remembered, and maths comes back when picked.
        self.assertContains(self.client.get('/learn/'), 'Physics is coming soon')
        self.assertContains(self.client.get('/learn/?subject=mathematics'), 'Indices and Logarithms')

    def test_learn_starts_on_own_class_and_continues(self):
        from learning.models import Attempt
        self.profile.grade = 'Form 2'
        self.profile.save()
        self.sign_in()
        page = self.client.get('/learn/?subject=mathematics')
        self.assertContains(page, '8-4-4 syllabus · Form 2')
        self.assertContains(page, 'Start here')
        self.assertNotContains(page, 'Natural Numbers')  # a Form 1 topic is not on the page
        self.assertContains(self.client.get('/learn/?grade=all'), 'Natural Numbers')
        self.client.get('/learn/?grade=form-2')
        q = self.step1.questions.first()
        Attempt.objects.create(profile=self.profile, question=q, step=self.step1, is_correct=True)
        page = self.client.get('/learn/')
        self.assertContains(page, 'Continue where you left off')
        self.assertContains(page, f'/learn/level/{self.step1.id}/')
        self.assertContains(page, 'In progress')
        self.assertContains(page, 'Not started')

    def test_syllabus_is_set_in_account(self):
        self.sign_in()
        self.assertContains(self.client.get('/account/'), 'Kenya CBC')
        self.client.post('/learn/syllabus/', {'curriculum': 'ke-cbc'})
        self.assertContains(self.client.get('/learn/'), 'CBC syllabus')
        self.client.post('/learn/syllabus/', {'curriculum': 'nope'})
        self.assertContains(self.client.get('/learn/'), 'CBC syllabus')

    def test_search_finds_topics(self):
        self.sign_in()
        page = self.client.get('/search/?q=logarith')
        self.assertContains(page, 'Indices and Logarithms')
        self.assertContains(page, f'/learn/topic/{self.topic.id}/')
        self.assertContains(self.client.get('/search/?q=zzzz'), 'No topics match')

    def test_history_is_open_and_kept_out_of_maths(self):
        from learning import engine
        from learning.models import Curriculum
        self.sign_in()
        page = self.client.get('/learn/?subject=history&curriculum=ke-844')
        self.assertContains(page, 'Introduction to History and Government')
        self.assertContains(page, 'Citizenship')  # in the Topics menu, as coming soon
        self.assertContains(page, 'See every topic')
        self.assertNotContains(page, 'More topics')
        self.assertNotContains(page, 'Indices and Logarithms')
        self.assertContains(self.client.get('/learn/?curriculum=ke-cbc'), 'History for CBC is coming soon')
        pool = engine.compete_pool(Curriculum.objects.get(code='ke-844'))
        self.assertTrue(pool.exists())
        self.assertFalse(pool.exclude(topic__subject__slug='mathematics').exists())

    def test_notes_before_the_levels(self):
        self.sign_in()
        self.subscribe()
        self.assertContains(self.client.get(f'/learn/topic/{self.topic.id}/'), 'Need help? Read the notes')
        page = self.client.get(f'/learn/topic/{self.topic.id}/notes/')
        self.assertContains(page, 'What this topic is about')
        self.assertContains(page, 'Laws of indices')
        self.assertContains(page, 'a^m \\times a^n = a^{m+n}')  # maths left for KaTeX
        self.assertContains(page, 'class="note-rule"')
        self.assertContains(page, 'Start level 1')
        self.assertContains(page, 'Master level 1 to unlock this level.')
        # The level's notes are one tap away, so the question comes first.
        page = self.client.get(f'/learn/level/{self.step1.id}/')
        self.assertContains(page, 'Open the notes for this level.')
        self.assertContains(page, '<details class="card level-notes">')

    def test_notes_markup_is_escaped(self):
        from web.templatetags.notes import notes
        html = notes('## Rules\n! $a^0 = 1$\n- **one** <b>two</b>\n- three\n> worked\n> still worked\nplain')
        self.assertIn('<h3>Rules</h3>', html)
        self.assertIn('<ul><li><strong>one</strong> &lt;b&gt;two&lt;/b&gt;</li><li>three</li></ul>', html)
        self.assertEqual(html.count('class="note-ex"'), 1)
        self.assertIn('<p>plain</p>', html)

    def test_practice_marks_answers_and_unlocks_the_next_level(self):
        self.sign_in()
        self.subscribe()
        self.assertRedirects(self.client.get(f'/learn/level/{self.step2.id}/'),
                             f'/learn/topic/{self.topic.id}/', fetch_redirect_response=False)
        self.assertContains(self.client.get(f'/learn/level/{self.step1.id}/'), 'Check')
        mastered = False
        for q in Question.objects.filter(step=self.step1)[:self.step1.mastery_questions]:
            data = {'question': q.id}
            if q.kind == Question.Kind.MCQ:
                data['choice'] = q.correct_index
            else:
                data['answer'] = q.answer
            res = self.client.post(f'/learn/level/{self.step1.id}/', data)
            self.assertContains(res, 'XP')
            mastered = mastered or 'Level mastered!' in res.content.decode()
        self.assertTrue(mastered)
        self.assertEqual(self.client.get(f'/learn/level/{self.step2.id}/').status_code, 200)
        home = self.client.get('/dashboard/')
        self.assertEqual(home.context['hero']['step'], self.step2)  # the headline points at the next level
        self.assertContains(home, 'from <span class="mark">level 3</span>')
        self.assertContains(self.client.get('/learn/'), 'Continue where you left off')

    def test_wrong_answer_shows_the_working(self):
        self.sign_in()
        q = Question.objects.filter(step=self.step1, kind=Question.Kind.MCQ).first()
        res = self.client.post(f'/learn/level/{self.step1.id}/',
                               {'question': q.id, 'choice': (q.correct_index + 1) % len(q.choices)})
        self.assertContains(res, 'Not quite')
        self.assertContains(res, 'option locked right')

    def test_daily_goal(self):
        self.sign_in()
        self.client.post('/dashboard/goal/', {'daily_goal': 20})
        self.assertContains(self.client.get('/dashboard/'), "Today's goal: 20 more questions")

    # ------------------------------------------------------------ exams

    def test_custom_exam_flow(self):
        self.sign_in()
        self.subscribe()
        self.assertContains(self.client.get('/exams/new/'), 'Indices and Logarithms')
        res = self.client.post('/exams/new/', {'topics': [self.topic.id], 'count': 4, 'minutes': '10'})
        exam = Exam.objects.get(profile=self.profile)
        self.assertRedirects(res, f'/exams/{exam.id}/', fetch_redirect_response=False)
        page = self.client.get(f'/exams/{exam.id}/')
        self.assertContains(page, 'data-deadline')
        first_kind = exam.items.get(order=1).question.kind
        self.assertContains(page, 'name="q1"' if first_kind == 'mcq' else 'name="a1"')

        items = list(exam.items.select_related('question'))
        first = items[0]
        # autosave (JSON), then the form submit carries the rest
        body = ({'order': 1, 'selected_index': first.question.correct_index} if first.question.kind == 'mcq'
                else {'order': 1, 'answer': first.question.answer})
        saved = self.client.post(f'/exams/{exam.id}/save/', json.dumps(body), content_type='application/json')
        self.assertEqual(saved.status_code, 200)
        form = {}
        for it in items[1:]:
            if it.question.kind == 'mcq':
                form[f'q{it.order}'] = it.question.correct_index
            else:
                form[f'a{it.order}'] = it.question.answer
        self.client.post(f'/exams/{exam.id}/submit/', form)
        exam.refresh_from_db()
        self.assertEqual(exam.score, exam.total)
        self.assertContains(self.client.get(f'/exams/{exam.id}/'), 'Excellent work!')

    # ------------------------------------------------------------ library and community

    def test_uploaded_pictures_are_made_small(self):
        big = io.BytesIO()
        photo = Image.effect_noise((2400, 3200), 60).convert('RGB')
        exif = Image.Exif()
        exif[0x010F] = 'SecretCamera'
        photo.save(big, 'JPEG', quality=95, exif=exif)
        book = Book.objects.create(title='Big', author='KLB', grade='10', subject='Maths', drive_file_id='big',
                                   published_date=timezone.localdate(), book_cover=ContentFile(big.getvalue(), 'My cover.JPG'))
        self.assertTrue(book.book_cover.name.endswith('.webp'), book.book_cover.name)
        self.assertLess(book.book_cover.size, big.tell() / 10)
        with book.book_cover.open('rb') as f:
            saved = f.read()
        self.assertEqual(Image.open(io.BytesIO(saved)).size, (480, 640))
        self.assertNotIn(b'SecretCamera', saved)
        name = book.book_cover.name
        book.title = 'Same picture'
        book.save()
        self.assertEqual(book.book_cover.name, name)  # not squeezed again

    def test_old_pictures_can_be_shrunk_and_originals_stay(self):
        big = io.BytesIO()
        Image.effect_noise((1500, 1500), 60).save(big, 'PNG')
        storage = Profile._meta.get_field('profile_picture').storage
        old = storage.save('profile_pictures/old.png', ContentFile(big.getvalue()))
        Profile.objects.filter(pk=self.profile.pk).update(profile_picture=old)
        call_command('shrink_pictures', dry_run=True, stdout=io.StringIO())
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.profile_picture.name, old)
        call_command('shrink_pictures', stdout=io.StringIO())
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.profile_picture.name.endswith('.webp'))
        self.assertLess(self.profile.profile_picture.size, 100_000)
        self.assertTrue(storage.exists(old))

    def test_pages_are_zipped_but_pictures_are_not(self):
        self.sign_in()
        res = self.client.get('/learn/', headers={'accept-encoding': 'gzip'})
        self.assertEqual(res['Content-Encoding'], 'gzip')

    def test_every_icon_is_in_our_own_font(self):
        folder = Path(__file__).parent
        css = (folder / 'static/web/icons/icons.css').read_text()
        names = {t.icon for t in achievements.TROPHIES} | set(Subject.objects.values_list('icon', flat=True))
        for f in [*folder.rglob('*.html'), *(folder / 'static/web').glob('*.js')]:
            names |= set(re.findall(r'\bph-([a-z][a-z0-9-]*)', f.read_text())) - {'fill', 'bold'}
            names |= set(re.findall(r"icon='([a-z-]+)'", f.read_text()))
        missing = sorted(n for n in names if f'.ph-{n}:before' not in css)
        self.assertEqual(missing, [], 'Run: python tools/make_icons.py')

    def test_data_saver_makes_book_pages_smaller(self):
        book = Book.objects.create(title='B', author='KLB', grade='10', subject='Maths', drive_file_id='s1',
                                   published_date=timezone.localdate())
        book.pdf_file.save('m.pdf', ContentFile(pdf_bytes()))
        self.sign_in()
        self.subscribe()

        def width(**headers):
            res = self.client.get(f'/library/books/{book.id}/page/1/', headers=headers)
            self.assertNotIn('Content-Encoding', res)
            return Image.open(io.BytesIO(res.content)).width
        self.assertEqual(width(**{'accept-encoding': 'gzip'}), 1200)
        self.assertEqual(width(**{'save-data': 'on'}), 800)  # the browser's own setting
        self.client.post('/settings/data-saver/', {'saver': 'off'})
        self.assertEqual(width(**{'save-data': 'on'}), 1200)
        self.client.post('/settings/data-saver/', {'saver': 'on'})
        self.assertEqual(width(), 800)

    def test_library_shelf_and_reader(self):
        book = Book.objects.create(title='Maths Form 2', author='KLB', grade='Grade 10', subject='Maths',
                                   published_date=timezone.localdate(), drive_file_id='x1')
        book.pdf_file.save('m.pdf', ContentFile(pdf_bytes()))
        self.sign_in()
        self.assertContains(self.client.get('/library/?grade=Grade 10'), 'Maths Form 2')
        self.client.post(f'/library/shelf/{book.id}/toggle/')
        self.assertTrue(UserBook.objects.filter(profile=self.profile, book=book).exists())
        self.assertContains(self.client.get('/library/shelf/'), 'Maths Form 2')
        self.assertContains(self.client.get(f'/library/books/{book.id}/'), 'Subscribe to read')
        self.assertEqual(self.client.get(f'/library/books/{book.id}/page/1/').status_code, 404)
        self.subscribe()
        self.assertContains(self.client.get(f'/library/books/{book.id}/'), f'/library/books/{book.id}/page/2/')
        self.assertEqual(self.client.get(f'/library/books/{book.id}/page/1/')['Content-Type'], 'image/webp')
        self.assertEqual(self.client.get(f'/library/books/{book.id}/pdf/').status_code, 404)  # never the file
        book.pdf_file.save('m.pdf', ContentFile(b'a picture, not a PDF'))
        self.assertContains(self.client.get(f'/library/books/{book.id}/'), "can't be opened yet", html=False)

    def test_community_ask_and_answer(self):
        self.sign_in()
        res = self.client.post('/community/', {'subject': 'Maths', 'topic': 'Logs',
                                               'question_text': 'What is $\\log_2 8$?'})
        q = AskQuestion.objects.get()
        self.assertRedirects(res, f'/community/{q.id}/', fetch_redirect_response=False)
        self.client.post(f'/community/{q.id}/', {'answer_text': '3'})
        self.assertContains(self.client.get(f'/community/{q.id}/'), '1 answer')

    # ------------------------------------------------------------ compete, trophies, celebrations

    def test_exams_page_shows_colour_coded_covers(self):
        from learning import challenges
        self.sign_in()
        page = self.client.get('/exams/')
        self.assertContains(page, 'xcover monthly')
        self.assertContains(page, 'xcover weekly')
        self.assertContains(page, 'Build your own')
        self.assertContains(page, 'Past papers')
        monthly = challenges.current(self.topic.curriculum, challenges.MONTHLY)
        detail = self.client.get(f'/exams/challenge/{monthly.id}/')
        self.assertContains(detail, 'Start the exam')
        # An open paper can't be practised: that would give the questions away.
        self.client.post(f'/exams/challenge/{monthly.id}/practise/')
        self.assertFalse(Exam.objects.filter(profile=self.profile).exists())

    def test_closed_paper_can_be_practised_unranked(self):
        from learning import challenges
        from learning.models import WeeklyChallenge
        self.sign_in()
        self.subscribe()
        old = challenges.current(self.topic.curriculum, challenges.MONTHLY)
        old.week_start = old.week_start.replace(year=old.week_start.year - 1)
        old.save()
        self.assertContains(self.client.get('/exams/'), 'Practise again')
        self.assertContains(self.client.get(f'/exams/challenge/{old.id}/'), 'Practise this paper')
        res = self.client.post(f'/exams/challenge/{old.id}/practise/')
        exam = Exam.objects.get(profile=self.profile)
        self.assertRedirects(res, f'/exams/{exam.id}/', fetch_redirect_response=False)
        self.assertEqual(exam.kind, Exam.Kind.CUSTOM)
        self.assertIsNone(exam.challenge)
        self.assertEqual(WeeklyChallenge.objects.get(id=old.id).attempts.count(), 0)

    def test_weak_topic_offered_as_a_topic_test(self):
        from learning.models import Attempt
        self.sign_in()
        for q in self.step1.questions.all()[:6]:
            Attempt.objects.create(profile=self.profile, question=q, step=self.step1, is_correct=False)
        page = self.client.get('/exams/')
        self.assertContains(page, 'aria-label="Practise Indices and Logarithms"')
        self.assertContains(page, '0% right')

    def test_exam_builder_is_staff_only(self):
        self.sign_in()
        self.assertEqual(self.client.get('/manage/exams/').status_code, 404)
        self.assertEqual(self.client.post('/manage/exams/new/', {}).status_code, 404)

    def test_build_swap_and_publish_an_exam(self):
        from learning.models import ExamPlan
        self.user.is_staff = True
        self.user.save()
        self.profile.grade = 'Form 2'
        self.profile.save()
        self.sign_in()
        self.assertContains(self.client.get('/manage/exams/new/'), 'Build the paper')
        self.assertContains(self.client.get('/manage/exams/count/?curriculum=ke-844&grade=form-2'), 'pool')
        res = self.client.post('/manage/exams/new/', {
            'kind': 'monthly', 'curriculum': 'ke-844', 'grade': 'form-2', 'count': 12,
            'opens_on': timezone.localdate().isoformat(), 'd_easy': 30, 'd_medium': 50, 'd_hard': 20,
            'avoid_recent_days': 0, 'max_topic_share': 50, 'title': 'Form 2 Mock'})
        plan = ExamPlan.objects.get()
        self.assertRedirects(res, f'/manage/exams/{plan.id}/', fetch_redirect_response=False)
        self.assertEqual(len(plan.question_ids), 12)
        page = self.client.get(f'/manage/exams/{plan.id}/')
        self.assertContains(page, 'Form 2 Mock')
        self.assertContains(page, 'expected average score')
        first = plan.question_ids[0]
        self.client.post(f'/manage/exams/{plan.id}/do/', {'action': 'swap', 'question': first})
        plan.refresh_from_db()
        self.assertNotIn(first, plan.question_ids)
        self.client.post(f'/manage/exams/{plan.id}/do/', {'action': 'publish'})
        plan.refresh_from_db()
        self.assertEqual(plan.status, 'published')
        # a Form 2 learner now gets this paper as the monthly exam
        exams = self.client.get('/exams/')
        self.assertContains(exams, 'Form 2 Mock')
        self.assertContains(self.client.get('/manage/exams/'), 'Live')

    def test_review_sets_thinking_level(self):
        self.user.is_staff = True
        self.user.save()
        self.sign_in()
        q = Question.objects.first()
        self.assertEqual(self.client.post('/review/level/', {'id': q.id, 'level': 'analyse'}).status_code, 200)
        q.refresh_from_db()
        self.assertEqual(q.thinking_level, 'analyse')
        self.assertEqual(self.client.post('/review/level/', {'id': q.id, 'level': 'iq'}).status_code, 400)

    def test_like_and_report_a_question(self):
        from learning.models import QuestionLike, QuestionReport
        self.sign_in()
        q = Question.objects.filter(status='approved').first()
        url = f'/questions/{q.id}/like/'
        self.assertEqual(self.client.post(url).json(), {'liked': True})
        self.assertEqual(QuestionLike.objects.count(), 1)
        self.assertEqual(self.client.post(url, {'liked': '1'}).json(), {'liked': True})
        self.assertEqual(QuestionLike.objects.count(), 1)
        self.assertEqual(self.client.post(url).json(), {'liked': False})
        self.assertEqual(QuestionLike.objects.count(), 0)
        rep = f'/questions/{q.id}/report/'
        self.assertEqual(self.client.post(rep, {'reason': 'nonsense'}).status_code, 400)
        self.client.post(rep, {'reason': 'typo', 'note': 'x' * 400})
        self.client.post(rep, {'reason': 'wrong_answer', 'note': 'Should be 12'})
        r = QuestionReport.objects.get()  # the second report updated the first
        self.assertEqual((r.reason, r.note), ('wrong_answer', 'Should be 12'))
        # staff see it on the Reported tab and close it
        self.user.is_staff = True
        self.user.save()
        page = self.client.get('/review/?status=reported')
        self.assertContains(page, 'Should be 12')
        self.client.post('/review/decide/', {'decision': 'fixed', 'ids': [q.id]})
        r.refresh_from_db()
        self.assertEqual(r.status, 'fixed')
        self.assertContains(self.client.get('/review/?status=reported'), 'No open reports')

    def test_paper_feedback(self):
        from learning.models import ExamFeedback
        self.sign_in()
        self.subscribe()
        self.client.post('/exams/new/', {'topics': [self.topic.id], 'count': 3, 'minutes': 10})
        exam = Exam.objects.get(profile=self.profile)
        url = f'/exams/{exam.id}/feedback/'
        self.assertEqual(self.client.post(url, {'liked': '1'}).status_code, 400)  # not finished yet
        self.client.post(f'/exams/{exam.id}/submit/')
        page = self.client.get(f'/exams/{exam.id}/')
        self.assertContains(page, 'How was this paper?')
        self.assertContains(page, 'Report a problem')
        self.assertEqual(self.client.post(url, {'liked': '1'}).json(), {'liked': True, 'feel': ''})
        self.assertEqual(self.client.post(url, {'feel': 'hard'}).json(), {'liked': True, 'feel': 'hard'})
        self.assertEqual(ExamFeedback.objects.get().feel, 'hard')
        other = get_user_model().objects.create_user(email='o@example.com', username='o', password='pass-12345')
        self.client.force_login(other)
        self.assertNotEqual(self.client.post(url, {'liked': '0'}).status_code, 200)

    def test_dashboard_is_staff_only_and_hides_small_groups(self):
        self.sign_in()
        self.assertEqual(self.client.get('/manage/').status_code, 404)
        self.user.is_staff = True
        self.user.save()
        # one learner practises: the topic shows, but its accuracy is hidden (fewer than 5 learners)
        step = self.topic.steps.order_by('order').first()
        q = Question.objects.filter(step=step, status='approved').first()
        self.client.post(f'/learn/level/{step.id}/', {'question': q.id, 'choice': q.correct_index})
        page = self.client.get('/manage/?period=7&sort=busy')
        self.assertContains(page, 'Learners active each day')
        self.assertContains(page, self.topic.name)
        self.assertContains(page, 'not enough yet')
        for f in ('?period=all', '?curriculum=ke-844&grade=form-2', '?sort=liked', '?period=bogus'):
            self.assertEqual(self.client.get('/manage/' + f).status_code, 200)

    # ------------------------------------------------------------ usernames, schools, home, grades

    def test_profile_photo_is_cropped_where_the_learner_put_it(self):
        import io
        from PIL import Image
        self.sign_in()
        url = f'/profiles/{self.profile.id}/edit/'
        base = {'name': 'Amani Wanjiku', 'handle': 'amani.w', 'school': 'Maseno School', 'grade': 'Form 2'}

        def photo():  # 900 x 300: red, green and blue thirds
            img = Image.new('RGB', (900, 300))
            for i, c in enumerate([(255, 0, 0), (0, 255, 0), (0, 0, 255)]):
                img.paste(c, (i * 300, 0, (i + 1) * 300, 300))
            out = io.BytesIO()
            img.save(out, 'PNG')
            return ContentFile(out.getvalue(), name='me.png')

        def saved():
            self.profile.refresh_from_db()
            img = Image.open(self.profile.profile_picture)
            r, g, b = img.getpixel((img.width // 2, img.height // 2))
            return img.size, 'red' if r > 200 else 'green' if g > 200 else 'blue' if b > 200 else '?'
        for crop, want in (('0.66667,0,1', ((300, 300), 'blue')), ('0,0,0.5', ((150, 150), 'red')),
                           ('', ((300, 300), 'green')), ('nan,0,1', ((300, 300), 'green')), ('9,9,9', ((300, 300), 'green'))):
            res = self.client.post(url, {**base, 'crop': crop, 'profile_picture': photo()})
            self.assertRedirects(res, '/account/', fetch_redirect_response=False)
            self.assertEqual(saved(), want, crop)
        # saving other details keeps the photo; a broken file is refused
        self.client.post(url, base)
        self.assertEqual(saved()[1], 'green')
        res = self.client.post(url, {**base, 'profile_picture': ContentFile(b'not a photo', name='x.png')})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.context['form'].errors['profile_picture'])
        # a colour instead: one of five
        self.client.post(url, {**base, 'profile_picture-clear': 'on', 'avatar_colour': 'purple'})
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.profile_picture)
        self.assertContains(self.client.get('/account/'), 'avatar lg c-purple')
        self.assertContains(self.client.get(url), 'name="avatar_colour"', count=5)
        self.assertEqual(self.client.post(url, {**base, 'avatar_colour': 'pink'}).status_code, 200)

    def test_profile_form_sets_username_and_school(self):
        from userauths.models import School
        self.sign_in()
        url = f'/profiles/{self.profile.id}/edit/'
        page = self.client.get(url)
        self.assertContains(page, 'Alliance Girls High School')  # in the school list
        other = Profile.objects.create(user=self.user, name='Kip', school='Hill', grade='Form 2', handle='kip.k')
        bad = self.client.post(url, {'name': 'Amani Wanjiku', 'handle': '@Kip.K', 'school': 'Kenya High School',
                                     'grade': 'Form 2', 'show_school': 'on'})
        self.assertContains(bad, '@kip.k is taken')
        self.client.post(url, {'name': 'Amani Wanjiku', 'handle': '@Amani_Maths', 'school': 'kenya high school',
                               'grade': 'Form 2', 'show_school': 'on'})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.handle, 'amani_maths')
        self.assertEqual(self.profile.school_ref.name, 'Kenya High School')  # matched the list
        self.assertEqual(self.profile.public_school, 'Kenya High School')
        self.client.post(url, {'name': 'Amani Wanjiku', 'handle': 'amani_maths', 'school': 'Tiny Hills Academy',
                               'grade': 'Form 2'})
        self.profile.refresh_from_db()
        self.assertFalse(School.objects.get(name='Tiny Hills Academy').approved)
        self.assertEqual(self.profile.public_school, '')  # not approved yet, and switched off
        other.delete()

    def test_boards_show_usernames_not_names(self):
        from learning import challenges
        rival_user = User.objects.create_user(email='z@example.com', username='z', password='pw-123456789')
        rival = Profile.objects.create(user=rival_user, name='Zawadi Otieno', school='Kenya High School',
                                       grade='Grade 10', handle='zee.solves')
        from learning import engine
        engine.award(rival, answered=1, correct=1, xp=50)
        rows = challenges.xp_board(self.profile, 'week')['rows']
        self.assertEqual(rows[0]['name'], '@zee.solves')
        self.assertEqual(rows[0]['school'], 'Kenya High School')
        self.assertNotIn('Zawadi', str(rows))

    def test_compete_billboard_rank_and_schools(self):
        from learning import engine
        from userauths.models import School
        school = School.objects.get(name='Maseno School')
        self.profile.grade, self.profile.school_ref = 'Form 2', school
        self.profile.save()
        for i in range(5):
            u = User.objects.create_user(email=f's{i}@example.com', username=f's{i}', password='pw-123456789')
            p = Profile.objects.create(user=u, name=f'S {i}', school='Maseno School', grade='Form 2')
            engine.award(p, answered=1, correct=1, xp=10 + i)
        engine.award(self.profile, answered=1, correct=1, xp=12)
        self.sign_in()
        self.assertNotContains(self.client.get('/dashboard/'), 'data-billboard')  # Home stays short
        page = self.client.get('/compete/')
        self.assertContains(page, 'data-billboard')
        self.assertContains(page, 'Weekly challenge')          # this week's challenge
        self.assertContains(page, 'XP to overtake')            # rank neighbours
        self.assertContains(page, 'Maseno School')              # 6 learners: the school is ranked
        self.assertContains(page, 'Coming up')

    def test_exam_board_reminder_is_set_emailed_once_and_removed(self):
        from datetime import datetime
        from django.core import mail
        from learning.models import ExamReminder
        self.sign_in()

        def on(y, m, d):
            return mock.patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime(y, m, d, 9)))
        with on(2027, 3, 10):
            self.sign_in()
            board = self.client.get('/dashboard/').context['exam']
            self.assertTrue(board['open'])
            self.assertEqual([str(board['date']), str(board['remind_on'])], ['2027-03-31', '2027-03-30'])
            self.assertContains(self.client.post('/exams/reminder/', follow=True), 'Tuesday 30 March')
            self.assertContains(self.client.get('/dashboard/'), 'Reminder set')
            call_command('send_renewal_reminders', stdout=mock.MagicMock())
            self.assertEqual(len(mail.outbox), 0)  # not yet
        with on(2027, 3, 30):
            call_command('send_renewal_reminders', stdout=mock.MagicMock())
            call_command('send_exam_reminders', stdout=mock.MagicMock())
            self.assertEqual([m.subject for m in mail.outbox], ['March 2027 exam closes soon'])
            self.assertIn(f"/exams/challenge/{board['challenge_id']}/", mail.outbox[0].body)
        # once the open paper is finished, the board shows the next exam
        with on(2027, 3, 31):
            self.sign_in()
            self.client.post(f"/compete/challenge/{board['challenge_id']}/start/")
            exam = Exam.objects.get(profile=self.profile, challenge_id=board['challenge_id'])
            self.client.post(f'/exams/{exam.id}/submit/')
            page = self.client.get('/dashboard/')
            self.assertContains(page, 'Exam coming, opens tomorrow')
            self.assertEqual(page.context['exam']['title'], 'April 2027 exam')
            self.client.post('/exams/reminder/')
            self.assertEqual(ExamReminder.objects.filter(moment='opens', emailed=False).count(), 1)
            self.client.post('/exams/reminder/')
            self.assertFalse(ExamReminder.objects.filter(moment='opens').exists())

    def test_no_exam_reminder_after_finishing_the_paper(self):
        from learning import exam_reminders
        from learning.models import ExamReminder, WeeklyChallenge
        self.sign_in()
        board = self.client.get('/dashboard/').context['exam']
        paper = WeeklyChallenge.objects.get(id=board['challenge_id'])
        today = timezone.localdate()
        ExamReminder.objects.create(profile=self.profile, moment='closes', title=paper.title, challenge=paper,
                                    event_on=today, remind_on=today)
        self.assertEqual(len(list(exam_reminders.due())), 1)
        Exam.objects.create(profile=self.profile, challenge=paper, title=paper.title, total=40, submitted_at=timezone.now())
        self.assertEqual(list(exam_reminders.due()), [])

    def test_winners_reactions_toggle(self):
        self.sign_in()
        url = '/billboard/react/'
        r = self.client.post(url, {'key': 'winners:1', 'emoji': 'fire'}).json()['reactions']
        self.assertEqual({x['emoji']: (x['n'], x['on']) for x in r}['fire'], (1, True))
        r = self.client.post(url, {'key': 'winners:1', 'emoji': 'fire'}).json()['reactions']
        self.assertEqual({x['emoji']: x['n'] for x in r}['fire'], 0)
        self.assertEqual(self.client.post(url, {'key': 'other', 'emoji': 'fire'}).status_code, 400)

    def test_exam_grade_bonus_and_grade_trophies(self):
        from learning import services
        self.sign_in()
        self.subscribe()
        self.client.post('/exams/new/', {'topics': [self.topic.id], 'count': 10, 'minutes': 20})
        exam = Exam.objects.get(profile=self.profile)
        for it in exam.items.select_related('question'):
            q = it.question
            if q.kind == Question.Kind.MCQ:
                services.save_exam_answer(exam, it.order, q.correct_index, '')
            else:
                services.save_exam_answer(exam, it.order, None, q.answer)
        self.client.post(f'/exams/{exam.id}/submit/')
        exam.refresh_from_db()
        self.assertEqual(exam.grade, 'A')
        self.assertGreaterEqual(exam.xp_earned, 60)  # includes the A bonus
        page = self.client.get(f'/exams/{exam.id}/')
        self.assertContains(page, '12 points')
        self.assertContains(page, '+60 XP grade bonus')
        trophies = self.client.get('/trophies/')
        self.assertContains(trophies, 'Your exam grades')
        self.assertContains(trophies, '×1')
        from learning.models import EarnedAchievement
        codes = set(EarnedAchievement.objects.filter(profile=self.profile).values_list('code', flat=True))
        self.assertTrue({'grade-c', 'grade-b', 'grade-a-minus', 'grade-a'} <= codes)

    def test_redo_wrong_answers(self):
        self.sign_in()
        q = Question.objects.filter(step=self.step1, kind=Question.Kind.MCQ).first()
        self.client.post(f'/learn/level/{self.step1.id}/', {'question': q.id, 'choice': (q.correct_index + 1) % 4})
        self.assertContains(self.client.get('/exams/'), 'you got wrong')
        res = self.client.post('/exams/redo/')
        exam = Exam.objects.get(profile=self.profile)
        self.assertRedirects(res, f'/exams/{exam.id}/', fetch_redirect_response=False)
        self.assertEqual(list(exam.items.values_list('question_id', flat=True)), [q.id])

    def test_weekly_challenge_from_start_to_leaderboard(self):
        self.sign_in()
        page = self.client.get('/compete/')
        self.assertContains(page, 'Start the challenge')
        self.assertContains(page, 'XP leaderboard')
        challenge_id = page.context['weekly']['id']
        res = self.client.post(f'/compete/challenge/{challenge_id}/start/')
        exam = Exam.objects.get(profile=self.profile, kind=Exam.Kind.CHALLENGE)
        self.assertRedirects(res, f'/exams/{exam.id}/', fetch_redirect_response=False)
        # a second start resumes the same attempt
        self.client.post(f'/compete/challenge/{challenge_id}/start/')
        self.assertEqual(Exam.objects.filter(profile=self.profile, kind=Exam.Kind.CHALLENGE).count(), 1)

        first = exam.items.select_related('question').first()
        q = first.question
        answer = {f'q{first.order}': q.correct_index} if q.kind == Question.Kind.MCQ else {f'a{first.order}': q.answer}
        self.client.post(f'/exams/{exam.id}/submit/', answer)
        results = self.client.get(f'/exams/{exam.id}/')
        self.assertContains(results, 'Rank 1 of 1')
        self.assertContains(results, 'Trophy unlocked: Challenger')  # celebrated once, on the results page
        self.assertNotContains(self.client.get(f'/exams/{exam.id}/'), 'Trophy unlocked: Challenger')
        board = self.client.get('/compete/')
        self.assertContains(board, '@amani.w (you)')
        self.assertContains(board, f'/exams/{exam.id}/')  # review link

    def test_practice_celebrates_first_trophy_and_trophies_page(self):
        self.sign_in()
        q = self.step1.questions.filter(kind=Question.Kind.MCQ).first()
        res = self.client.post(f'/learn/level/{self.step1.id}/', {'question': q.id, 'choice': q.correct_index})
        self.assertContains(res, 'data-result="correct"')
        data = json.loads(res.context['celebrate'] and json.dumps(res.context['celebrate']))
        self.assertIn('Trophy unlocked: First step', [c['title'] for c in data])
        page = self.client.get('/trophies/')
        self.assertContains(page, '1 of ')
        self.assertContains(page, 'Speed runner')
        self.assertContains(page, 'Next trophy')

    def test_landing_shows_every_device(self):
        page = self.client.get('/')
        for text in ('Start on your phone. Finish on the laptop.', 'device-tablet.webp', 'device-laptop.webp', 'iPhone'):
            self.assertContains(page, text)

    def test_landing_plans_come_from_the_database(self):
        SubscriptionPlan.objects.create(name='Maple', price=350, max_profiles=1, duration_days=30)
        SubscriptionPlan.objects.create(name='Oak', price=550, max_profiles=2, duration_days=30)
        SubscriptionPlan.objects.create(name='Redwood', price=900, max_profiles=4, duration_days=30)
        page = self.client.get('/')
        for text in ('Start free', 'KSh 0', 'Choose Maple', 'KSh 550', 'Best for two', 'Everything in Oak', 'Up to 4 children',
                     'From KSh 350 for 30 days', 'Example leaderboard'):
            self.assertContains(page, text)

    # ------------------------------------------------------------ question review

    def test_staff_review_page_approves_and_rejects(self):
        Question.objects.update(status=Question.Status.DRAFT)
        self.sign_in()
        self.assertEqual(self.client.get('/review/').status_code, 404)  # learners cannot see it
        self.user.is_staff = True
        self.user.save()
        page = self.client.get('/review/')
        self.assertContains(page, 'Review questions')
        first, second = [q.id for q in page.context['page'].object_list[:2]]
        res = self.client.post('/review/decide/', {'decision': 'approve', 'ids': [first], 'back': 'status=draft'})
        self.assertRedirects(res, '/review/?status=draft', fetch_redirect_response=False)
        self.client.post('/review/decide/', {'decision': 'reject', 'ids': [second]})
        self.assertEqual(Question.objects.get(id=first).status, Question.Status.APPROVED)
        self.assertEqual(Question.objects.get(id=first).reviewed_by, self.user)
        self.assertEqual(Question.objects.get(id=second).status, Question.Status.REJECTED)
        self.assertContains(self.client.get('/review/?status=approved'), 'Back to review')

    # ------------------------------------------------------------ monthly exams and tournaments

    def test_compete_shows_monthly_exam_and_tournaments(self):
        from datetime import timedelta

        from django.utils import timezone

        from learning.models import Curriculum, Tournament, TournamentRound
        Question.objects.update(status=Question.Status.APPROVED)
        now = timezone.now()
        t = Tournament.objects.create(title='Maths Cup', curriculum=Curriculum.objects.get(code='ke-844'),
                                      prize='Certificate')
        TournamentRound.objects.create(tournament=t, number=1, name='Qualifier', opens_at=now - timedelta(hours=1),
                                       closes_at=now + timedelta(days=2), question_count=10, advance=5)
        TournamentRound.objects.create(tournament=t, number=2, name='Final', opens_at=now + timedelta(days=2),
                                       closes_at=now + timedelta(days=3), question_count=10)
        self.sign_in()
        page = self.client.get('/compete/')
        self.assertContains(page, 'Monthly exam')
        self.assertContains(page, 'Start the exam')
        self.assertContains(page, 'Maths Cup')
        self.assertContains(self.client.get('/compete/?ranking=monthly'), "this month's exam")

        # join, then sit the qualifier
        detail = self.client.get(f'/compete/tournaments/{t.id}/')
        self.assertContains(detail, 'Join the tournament')
        self.client.post(f'/compete/tournaments/{t.id}/join/')
        self.assertContains(self.client.get(f'/compete/tournaments/{t.id}/'), 'Start Qualifier')
        res = self.client.post(f'/compete/tournaments/{t.id}/rounds/1/start/')
        exam = Exam.objects.get(profile=self.profile, kind=Exam.Kind.TOURNAMENT)
        self.assertRedirects(res, f'/exams/{exam.id}/')
        self.client.post(f'/exams/{exam.id}/submit/')
        results = self.client.get(f'/exams/{exam.id}/')
        self.assertContains(results, 'Rank 1 of 1')
        self.assertContains(self.client.get('/compete/tournaments/'), 'Live now')
        # the final is not open yet
        self.client.post(f'/compete/tournaments/{t.id}/rounds/2/start/')
        self.assertEqual(Exam.objects.filter(profile=self.profile, kind=Exam.Kind.TOURNAMENT).count(), 1)


class RetiredRoutesTests(TestCase):
    """Old pages that skipped the subscription or ownership checks stay switched off."""

    def test_old_unsafe_routes_are_gone(self):
        user = get_user_model().objects.create_user(email='old@example.com', username='old', password='pass-12345-x')
        self.client.force_login(user)
        for url in ('/serve-pdf/1/', '/cloudpdf-config/1/', f'/settings/account/{user.id}/',
                    '/settings/delete-account/', '/chat/questions/', '/payments/payment/create/1/abc/'):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        for url in ('/payments/payment/process-payment/', '/payments/payment/verify-with-paystack/'):
            self.assertEqual(self.client.post(url, '{"reference": "x"}', content_type='application/json').status_code,
                             404, url)
        self.assertRedirects(self.client.get('/payments/subscription-plans/'), '/plans/', fetch_redirect_response=False)


@override_settings(MEDIA_ROOT=MEDIA,
                   STORAGES={'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class QuestionUploadTests(TestCase):
    URL = '/manage/questions/'

    @classmethod
    def setUpTestData(cls):
        call_command('seed_kenya_maths', stdout=mock.MagicMock())

    def setUp(self):
        self.user = User.objects.create_user(email='staff@example.com', username='Staff', password='pw-123456789',
                                             is_staff=True)
        Profile.objects.create(user=self.user, name='Staff', grade='Form 4')
        self.client.force_login(self.user)

    def row(self, **changes):
        return {'syllabus': '8-4-4', 'grade': 'Form 4', 'topic': 'Differentiation', 'kind': 'Number', 'level': '1',
                'level_title': 'Gradient of a curve', 'stem': 'Find $x$ in the diagram.', 'answer': '2/3',
                'explanation': 'Divide: $2 \\div 3$.', **changes}

    def picture(self, name='curve.png', colour='red'):
        import io

        from PIL import Image
        out = io.BytesIO()
        Image.new('RGB', (40, 30), colour).save(out, 'PNG')
        return ContentFile(out.getvalue(), name=name)

    def send(self, rows, pictures=(), action='check'):
        from learning.question_import import workbook
        return self.client.post(self.URL, {'sheet': ContentFile(workbook(rows), name='q.xlsx'),
                                           'pictures': list(pictures), 'action': action})

    def test_staff_only(self):
        self.user.is_staff = False
        self.user.save()
        self.assertEqual(self.client.get(self.URL).status_code, 404)
        self.assertEqual(self.client.get(self.URL + 'template/').status_code, 404)
        self.assertEqual(self.send([self.row()], action='save').status_code, 404)

    def test_check_then_save_with_a_diagram(self):
        before = Question.objects.count()
        self.assertContains(self.client.get(self.URL), 'Download Excel template')
        rows = [self.row(diagram='Curve.PNG', note='Blurred scan'),
                self.row(stem='Pick $1+1$.', kind='Multiple choice', a='1', b='2', answer='b')]
        page = self.send(rows, [self.picture()])
        self.assertContains(page, '2 ready')
        self.assertContains(page, 'data-file="curve.png"')
        self.assertEqual(Question.objects.count(), before)
        saved = self.send(rows, [self.picture()], 'save').json()
        q = Question.objects.get(stem='Find $x$ in the diagram.')
        self.assertEqual(saved, {'next': f'/review/?topic={q.topic_id}'})
        self.assertEqual((q.status, q.answer, q.source, q.step.title), ('draft', '2/3', 'teacher', 'Gradient of a curve'))
        self.assertTrue(q.diagram.name.startswith('question_diagrams/'))
        mcq = Question.objects.get(stem='Pick $1+1$.')
        self.assertEqual((mcq.correct_index, mcq.step), (1, q.step))
        self.assertContains(self.client.get(f'/review/?topic={q.topic_id}'), 'Blurred scan')
        # the same file again adds nothing, but the same words about another picture are a new question
        self.assertContains(self.send(rows, [self.picture()]), '2 already added')
        self.assertContains(self.send(rows[:1], [self.picture(colour='blue')]), '1 ready')

    def test_mistakes_are_explained_and_left_out(self):
        page = self.send([
            self.row(topic='Diferentiation'), self.row(answer='2 1/2'), self.row(answer='5 cm'), self.row(diagram='no.png'),
            self.row(kind='Multiple choice', a='1', b='2', answer='C'), self.row(stem='Find $x'),
            self.row(level='3'), self.row(level='1', level_title=''), self.row(answer='1/0'), self.row(answer='nan'),
            self.row(stem='Good one')])
        for text in ('Did you mean &quot;Differentiation&quot;?', 'not &quot;2 1/2&quot;', 'not &quot;5 cm&quot;',
                     '&quot;no.png&quot; was not uploaded', 'letter of the right option', 'without a partner',
                     'created before level 2', 'has no level 1', 'not &quot;1/0&quot;', 'not &quot;nan&quot;', '1 ready', '10 to fix'):
            self.assertContains(page, text)
        before = Question.objects.count()
        self.send([self.row(answer='x'), self.row(stem='Good one')], action='save')
        self.assertEqual(Question.objects.count(), before + 1)

    def test_files_that_cannot_be_used(self):
        for name, data in (('q.xlsx', b'nope'), ('q.pdf', b'%PDF'), ('q.csv', b'Name,Age\nA,1'), ('q.csv', b'')):
            res = self.client.post(self.URL, {'sheet': ContentFile(data, name=name)}) if data else self.client.post(self.URL)
            self.assertEqual(res.status_code, 400, name)
            self.assertTrue(res.json()['detail'])
        self.assertContains(self.send([self.row(diagram='x.png')], [ContentFile(b'no', name='x.png')]),
                            'is not a PNG, JPG or WebP picture')

    def test_csv_and_template(self):
        import csv
        import io

        import openpyxl
        from learning.question_import import COLUMNS
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow([c[1] for c in COLUMNS])
        w.writerow([self.row().get(c[0], '') for c in COLUMNS])
        self.assertContains(self.client.post(self.URL, {'sheet': ContentFile(out.getvalue().encode(), name='q.csv')}), '1 ready')
        book = openpyxl.load_workbook(io.BytesIO(self.client.get(self.URL + 'template/').content))
        self.assertEqual(book.sheetnames, ['Questions', 'Examples', 'Topics', 'How to fill it in'])
        self.assertEqual(book['Questions']['N2'].number_format, '@')
