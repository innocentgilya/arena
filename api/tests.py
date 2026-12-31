from datetime import date, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.utils import timezone
from django.test import override_settings
from rest_framework.test import APITestCase

from library.models import Book, UserBook
from library.test_files import pdf_bytes
from payments.models import Payment, SubscriptionPlan
from userauths.models import Profile, SignInGuard

User = get_user_model()


@override_settings(MEDIA_ROOT='/private/tmp/studyarena-api-test-media')
class ApiFlowTests(APITestCase):
    def setUp(self):
        self.plan = SubscriptionPlan.objects.create(name='Oak', price=550, max_profiles=1, duration_days=30)
        self.book = Book.objects.create(title='Algebra Basics', author='A. Writer', grade='3',
                                        subject='Mathematics', published_date=date(2024, 1, 1))
        self.book.pdf_file.save('algebra.pdf', ContentFile(pdf_bytes()), save=True)

    def register(self, email='kid@example.com'):
        res = self.client.post('/api/auth/register/', {
            'email': email, 'username': 'kid', 'password': 'S3cure-pass-99',
            'accept_terms': True, 'adult_or_allowed': True}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + res.data['tokens']['access'])
        return User.objects.get(email=email)

    def subscribe(self, user):
        return Payment.objects.create(user=user, plan=self.plan, amount=550, reference='R1',
                                      verified=True, valid_until=date.today() + timedelta(days=5))

    def test_register_needs_the_terms(self):
        data = {'email': 'kid@example.com', 'username': 'kid', 'password': 'S3cure-pass-99'}
        for extra, missing in (({}, 'accept_terms'), ({'accept_terms': False, 'adult_or_allowed': True}, 'accept_terms'),
                               ({'accept_terms': True}, 'adult_or_allowed')):
            res = self.client.post('/api/auth/register/', {**data, **extra}, format='json')
            self.assertEqual(res.status_code, 400)
            self.assertIn(missing, res.data)
        self.assertFalse(User.objects.exists())
        self.assertTrue(self.register().terms_accepted_at)

    def test_a_parent_can_sign_up_in_the_app(self):
        res = self.client.post('/api/auth/register/', {
            'email': 'mum@example.com', 'username': 'Mum', 'password': 'S3cure-pass-99', 'account_type': 'parent',
            'accept_terms': True, 'adult_or_allowed': True}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        user = User.objects.get(email='mum@example.com')
        self.assertEqual((user.account_type, user.weekly_report), ('parent', True))
        self.assertFalse(self.register().weekly_report)

    def test_login_says_what_was_wrong(self):
        user = self.register()
        self.client.credentials()

        def login(email, password):
            res = self.client.post('/api/auth/login/', {'email': email, 'password': password}, format='json')
            return res.status_code, res.data.get('code', 'ok')
        self.assertEqual(login('nobody@example.com', 'S3cure-pass-99'), (401, 'no_account'))
        self.assertEqual(login('kid@example.com', 'nope'), (401, 'wrong_password'))
        self.assertEqual(login('kid@example.com', ''), (400, 'missing'))
        self.assertEqual(login(' KID@example.com ', 'S3cure-pass-99'), (200, 'ok'))
        user.is_active = False
        user.save()
        self.assertEqual(login('kid@example.com', 'S3cure-pass-99'), (401, 'account_off'))

    def test_register_login_and_me(self):
        self.register()
        self.client.credentials()
        res = self.client.post('/api/auth/login/', {'email': 'kid@example.com', 'password': 'S3cure-pass-99'},
                               format='json')
        self.assertEqual(res.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + res.data['access'])
        me = self.client.get('/api/auth/me/').data
        self.assertEqual(me['email'], 'kid@example.com')
        self.assertIsNone(me['subscription'])

    def test_catalog_requires_login_and_filters(self):
        self.assertEqual(self.client.get('/api/books/').status_code, 401)
        self.register()
        self.assertEqual(len(self.client.get('/api/books/?grade=3').data), 1)
        self.assertEqual(len(self.client.get('/api/books/?grade=5').data), 0)
        self.assertEqual(len(self.client.get('/api/books/?search=algeb').data), 1)

    def test_pdf_needs_active_subscription(self):
        user = self.register()
        for path in ('pages/', 'pages/1/'):
            self.assertEqual(self.client.get(f'/api/books/{self.book.id}/{path}').status_code, 403)
        self.subscribe(user)
        self.assertEqual(self.client.get(f'/api/books/{self.book.id}/pages/').data, {'pages': [1.3333, 1.3333]})
        res = self.client.get(f'/api/books/{self.book.id}/pages/2/')
        self.assertEqual((res.status_code, res['Content-Type']), (200, 'image/webp'))
        self.assertIn('no-store', res['Cache-Control'])
        self.assertEqual(self.client.get(f'/api/books/{self.book.id}/pages/3/').status_code, 404)
        # the PDF itself can't be fetched at all
        self.assertEqual(self.client.get(f'/api/books/{self.book.id}/pdf/').status_code, 404)
        self.assertNotIn('pdf', str(self.client.get(f'/api/books/{self.book.id}/').data))

    def test_five_wrong_passwords_mean_a_wait(self):
        self.register()
        self.client.credentials()

        def login(password):
            res = self.client.post('/api/auth/login/', {'email': 'kid@example.com', 'password': password}, format='json')
            return res.status_code, res.data.get('code'), res.data.get('detail', '')
        for _ in range(3):
            code = login('wrong')
        self.assertIn('2 tries left', code[2])
        self.assertIn('1 try left', login('wrong')[2])
        self.assertEqual(login('wrong')[1], 'too_many_tries')
        status, code, detail = login('S3cure-pass-99')  # even the right one waits
        self.assertEqual((status, code), (429, 'too_many_tries'))
        self.assertIn('15 minutes', detail)
        SignInGuard.objects.update(locked_until=timezone.now() - timedelta(seconds=1))
        self.assertEqual(login('S3cure-pass-99')[0], 200)
        self.assertIn('Try again', login('wrong')[2])  # a fresh start

    def test_non_pdf_upload_is_refused(self):
        self.subscribe(self.register())
        self.book.pdf_file.save('cover.png', ContentFile(b'\x89PNG fake'), save=True)
        self.assertEqual(self.client.get(f'/api/books/{self.book.id}/pages/').status_code, 404)

    def test_unverified_or_expired_payment_does_not_count(self):
        user = self.register()
        Payment.objects.create(user=user, plan=self.plan, amount=550, reference='U', verified=False,
                               valid_until=date.today() + timedelta(days=5))
        Payment.objects.create(user=user, plan=self.plan, amount=550, reference='E', verified=True,
                               valid_until=date.today() - timedelta(days=1))
        self.assertEqual(self.client.get(f'/api/books/{self.book.id}/pages/').status_code, 403)

    def test_profile_limit_follows_plan(self):
        user = self.register()
        data = {'name': 'Amani', 'school': 'Hill', 'grade': 'Grade 3'}
        self.assertEqual(self.client.post('/api/profiles/', data, format='json').status_code, 201)  # one is free
        self.assertEqual(self.client.post('/api/profiles/', data, format='json').status_code, 403)
        self.plan.max_profiles = 2
        self.plan.save()
        self.subscribe(user)
        self.assertEqual(self.client.post('/api/profiles/', data, format='json').status_code, 201)
        self.assertEqual(self.client.post('/api/profiles/', data, format='json').status_code, 403)

    def test_shelf_is_private_to_owner(self):
        user = self.register()
        profile = Profile.objects.create(user=user, name='Amani', school='Hill', grade='Grade 3')
        res = self.client.post(f'/api/profiles/{profile.id}/shelf/', {'book': self.book.id}, format='json')
        self.assertEqual(res.status_code, 201)
        self.client.patch(f'/api/profiles/{profile.id}/shelf/{self.book.id}/', {'current': True}, format='json')
        self.assertTrue(UserBook.objects.get(profile=profile).current)

        self.register('other@example.com')
        self.assertEqual(self.client.get(f'/api/profiles/{profile.id}/shelf/').status_code, 404)

    def test_payment_verify_activates_only_after_paystack_confirms(self):
        user = self.register()
        with mock.patch('api.views.paystack_initialize', return_value=('https://pay.example/x', None)):
            res = self.client.post('/api/payments/initialize/', {'plan': self.plan.id}, format='json')
        ref = res.data['reference']
        with mock.patch('api.views.paystack_verify', return_value=False):
            self.assertEqual(self.client.post('/api/payments/verify/', {'reference': ref}, format='json')
                             .status_code, 402)
        with mock.patch('api.views.paystack_verify', return_value=True):
            res = self.client.post('/api/payments/verify/', {'reference': ref}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['subscription']['plan']['name'], 'Oak')
        self.assertTrue(Payment.objects.get(reference=ref, user=user).verified)
