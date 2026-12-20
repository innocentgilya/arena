import hashlib
import hmac
import json
from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from api.subscriptions import activate, renewal_status
from userauths.models import Profile, User

from . import reminders
from .models import Payment, RenewalReminder, SubscriptionPlan

SECRET = 'sk_test_webhook_secret'


def signed(body):
    return hmac.new(SECRET.encode(), body, hashlib.sha512).hexdigest()


@override_settings(PAYSTACK_SECRET_KEY=SECRET, SITE_URL='https://studyarena.example',
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                   STORAGES={'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class PaymentsTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.user = User.objects.create_user(email='parent@example.com', username='Wanjiru', password='pw-123456789')
        self.plan = SubscriptionPlan.objects.create(name='Oak', price=550, max_profiles=2, duration_days=30)

    def pending(self, reference='SA-1'):
        return Payment.objects.create(user=self.user, plan=self.plan, amount=550, reference=reference)

    def paid(self, days_left, reference='SA-OLD'):
        return Payment.objects.create(user=self.user, plan=self.plan, amount=550, reference=reference,
                                      verified=True, valid_until=self.today + timedelta(days=days_left))

    def webhook(self, event, signature=None):
        body = json.dumps(event).encode()
        return self.client.post('/api/payments/webhook/', body, content_type='application/json',
                                HTTP_X_PAYSTACK_SIGNATURE=signature if signature is not None else signed(body))

    def charge(self, reference='SA-1', amount=55000, **extra):
        return {'event': 'charge.success', 'data': {'reference': reference, 'amount': amount, 'status': 'success',
                                                    'channel': 'mobile_money', **extra}}

    # ------------------------------------------------------------ webhook

    def test_webhook_activates_a_paid_plan_once(self):
        payment = self.pending()
        self.assertEqual(self.webhook(self.charge()).status_code, 200)
        payment.refresh_from_db()
        self.assertTrue(payment.verified)
        self.assertEqual(payment.valid_until, self.today + timedelta(days=30))
        self.assertEqual(payment.channel, 'mobile_money')
        first = payment.paid_at

        # Paystack retries, and the browser return can arrive too: nothing changes.
        self.assertEqual(self.webhook(self.charge()).status_code, 200)
        activate(payment)
        payment.refresh_from_db()
        self.assertEqual((payment.valid_until, payment.paid_at), (self.today + timedelta(days=30), first))

    def test_webhook_refuses_bad_signatures_and_underpayment(self):
        payment = self.pending()
        self.assertEqual(self.webhook(self.charge(), signature='forged').status_code, 401)
        self.assertEqual(self.webhook(self.charge(), signature='').status_code, 401)
        self.assertEqual(self.webhook(self.charge(amount=100)).status_code, 200)
        self.assertEqual(self.webhook(self.charge(status='failed')).status_code, 200)
        self.assertEqual(self.webhook(self.charge(reference='SA-UNKNOWN')).status_code, 200)
        self.assertEqual(self.webhook({'event': 'transfer.success', 'data': {}}).status_code, 200)
        payment.refresh_from_db()
        self.assertFalse(payment.verified)
        self.assertEqual(self.client.get('/api/payments/webhook/').status_code, 405)

    def test_renewing_early_keeps_the_days_already_paid_for(self):
        self.paid(days_left=5)
        renewal = activate(self.pending())
        self.assertEqual(renewal.valid_until, self.today + timedelta(days=35))

    def test_renewing_after_expiry_starts_today(self):
        self.paid(days_left=-3)
        self.assertEqual(activate(self.pending()).valid_until, self.today + timedelta(days=30))

    # ------------------------------------------------------------ renewal status

    def test_plan_names_read_naturally(self):
        self.plan.name = 'Redwood plan'
        self.plan.save()
        self.paid(days_left=1)
        self.assertEqual(renewal_status(self.user)['plan'], 'Redwood')

    def test_renewal_status(self):
        self.assertEqual(renewal_status(self.user)['state'], 'none')
        payment = self.paid(days_left=20)
        self.assertEqual(renewal_status(self.user)['state'], 'active')
        for days, state in ((3, 'ending'), (0, 'ending'), (-1, 'expired'), (-14, 'expired'), (-15, 'none')):
            payment.valid_until = self.today + timedelta(days=days)
            payment.save()
            self.assertEqual(renewal_status(self.user)['state'], state, days)

    def test_api_and_website_show_the_renew_banner(self):
        self.paid(days_left=2)
        Profile.objects.create(user=self.user, name='Amani Wanjiku', grade='Grade 10')
        self.client.post('/signin/', {'email': 'parent@example.com', 'password': 'pw-123456789'})
        self.assertContains(self.client.get('/dashboard/'), 'Your Oak plan ends in 2 days')

        from rest_framework.test import APIClient
        api = APIClient()
        api.force_authenticate(self.user)
        renewal = api.get('/api/auth/me/').data['renewal']
        self.assertEqual((renewal['state'], renewal['days_left'], renewal['plan']), ('ending', 2, 'Oak'))

    # ------------------------------------------------------------ reminder emails

    def run_reminders(self):
        call_command('send_renewal_reminders', stdout=StringIO())

    def test_each_reminder_is_emailed_once(self):
        payment = self.paid(days_left=3)
        self.run_reminders()
        self.run_reminders()
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ['parent@example.com'])
        self.assertEqual(email.subject, 'Your StudyArena plan ends in 3 days')
        self.assertIn('https://studyarena.example/plans/', email.body)
        self.assertIn('https://studyarena.example/plans/', email.alternatives[0][0])

        # The last day and the day after each get their own reminder.
        for days in (0, -1):
            payment.valid_until = self.today + timedelta(days=days)
            payment.save()
            self.run_reminders()
        self.assertEqual([m.subject for m in mail.outbox[1:]], [
            'Your StudyArena plan ends today', 'Your StudyArena plan has ended. Your progress is saved'])
        self.assertEqual(RenewalReminder.objects.filter(payment=payment, emailed=True).count(), 3)

    def test_no_reminders_after_renewing_or_long_before_the_end(self):
        self.paid(days_left=2)
        activate(self.pending())        # renewed: now ends in 32 days
        self.paid(days_left=-30, reference='SA-ANCIENT')
        self.run_reminders()
        self.assertEqual(mail.outbox, [])

    def test_failed_email_is_retried_on_the_next_run(self):
        self.paid(days_left=1)
        with override_settings(EMAIL_BACKEND='payments.tests.BrokenBackend'):
            self.run_reminders()
        self.assertFalse(RenewalReminder.objects.exists())
        self.run_reminders()
        self.assertEqual(len(mail.outbox), 1)

    def test_dry_run_sends_nothing(self):
        self.paid(days_left=1)
        out = StringIO()
        call_command('send_renewal_reminders', '--dry-run', stdout=out)
        self.assertIn('parent@example.com: ending (1 days left)', out.getvalue())
        self.assertEqual((mail.outbox, list(reminders.due())[0][1]), ([], 'ending'))


class BrokenBackend:
    def __init__(self, *args, **kwargs):
        pass

    def send_messages(self, messages):
        raise ConnectionError('mail server down')
