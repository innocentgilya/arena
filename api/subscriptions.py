"""Subscription helpers shared by the API views and serializers."""
import hashlib
import hmac
import secrets
from datetime import timedelta

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from payments.models import Payment

PAYSTACK_TIMEOUT = 20


def active_payment(user):
    """The user's newest verified payment that has not expired, or None."""
    if not user.is_authenticated:
        return None
    return (
        Payment.objects.select_related('plan')
        .filter(user=user, verified=True, valid_until__gte=timezone.localdate())
        .order_by('-valid_until', '-created_at')
        .first()
    )


FREE_PROFILES = 1


def is_paid(user):
    """Whether the user has a paid plan now. Staff always do; everyone else is on the Free plan."""
    return user.is_staff or active_payment(user) is not None


def profile_limit_message(user):
    """Why this user may not add another profile, or None if they may."""
    payment = active_payment(user)
    if payment is None and not user.is_staff:
        if user.user_profiles.count() >= FREE_PROFILES:
            return 'The Free plan has one learner profile. Choose a plan to add more.'
        return None
    limit = payment.plan.max_profiles if payment and payment.plan else None
    if limit is not None and user.user_profiles.count() >= limit:
        return f'Your plan allows {limit} profile(s). Upgrade to add more.'
    return None


def new_reference():
    return 'SA-' + secrets.token_hex(8).upper()


def _headers():
    return {
        'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
        'Content-Type': 'application/json',
    }


def paystack_initialize(email, amount, reference, callback_url=None):
    """Start a Paystack transaction. Returns (authorization_url, error)."""
    payload = {
        'email': email,
        'amount': int(amount * 100),  # Paystack expects the smallest currency unit
        'reference': reference,
    }
    if callback_url:
        payload['callback_url'] = callback_url
    try:
        resp = requests.post(f'{settings.PAYSTACK_BASE_URL}/transaction/initialize',
                             json=payload, headers=_headers(), timeout=PAYSTACK_TIMEOUT)
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        return None, f'Could not reach Paystack: {exc}'
    if resp.status_code == 200 and data.get('status'):
        return data['data']['authorization_url'], None
    return None, data.get('message', 'Payment initialization failed')


def paystack_verify(payment):
    """Ask Paystack whether the payment succeeded and for the right amount.

    Returns Paystack's transaction details when it did, otherwise None."""
    try:
        resp = requests.get(f'{settings.PAYSTACK_BASE_URL}/transaction/verify/{payment.reference}',
                            headers=_headers(), timeout=PAYSTACK_TIMEOUT)
        data = resp.json()
    except (requests.RequestException, ValueError):
        return None
    tx = data.get('data') or {}
    ok = resp.status_code == 200 and data.get('status') is True and paid_in_full(payment, tx)
    return tx if ok else None


def paid_in_full(payment, tx):
    """Paystack transaction details say this payment succeeded for at least its price."""
    try:
        amount = int(tx.get('amount', 0))
    except (TypeError, ValueError):
        return False
    return tx.get('status') == 'success' and tx.get('reference') in (None, payment.reference) \
        and amount >= int(payment.amount * 100)


def valid_signature(body, signature):
    """Paystack signs each webhook with HMAC-SHA512 of the raw body, keyed with the secret key."""
    if not signature or not settings.PAYSTACK_SECRET_KEY:
        return False
    expected = hmac.new(settings.PAYSTACK_SECRET_KEY.encode(), body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature)


def activate(payment, tx=None):
    """Mark a payment verified and give its plan's days.

    Safe to call twice (the browser return and Paystack's webhook can both arrive): the
    second call changes nothing. Renewing before the current plan ends adds the new days
    after the days already paid for, so nobody loses time by renewing early."""
    with transaction.atomic():
        payment = type(payment).objects.select_for_update().get(pk=payment.pk)
        if payment.verified:
            return payment
        today = timezone.localdate()
        current = (type(payment).objects.filter(user=payment.user, verified=True, valid_until__gte=today)
                   .exclude(pk=payment.pk).order_by('-valid_until').first())
        days = payment.plan.duration_days if payment.plan else 30
        payment.verified = True
        payment.valid_until = (current.valid_until if current else today) + timedelta(days=days)
        payment.paid_at = timezone.now()
        if isinstance(tx, dict):
            payment.channel = str(tx.get('channel') or '')[:30]
        payment.save(update_fields=['verified', 'valid_until', 'paid_at', 'channel'])
    return payment


# ---------------------------------------------------------------- renewal reminders

REMIND_DAYS_BEFORE = 3     # "your plan ends in 3 days"
EXPIRED_NOTICE_DAYS = 14   # keep showing "your plan has ended" for two weeks


def plan_label(plan):
    """'Redwood plan' -> 'Redwood', so messages can say "your Redwood plan"."""
    name = (plan.name if plan else '').strip()
    return name[:-5].strip() if name.lower().endswith(' plan') else name


def latest_paid(user):
    """The verified payment that runs out last, expired or not."""
    return (Payment.objects.select_related('plan').filter(user=user, verified=True, valid_until__isnull=False)
            .order_by('-valid_until', '-created_at').first())


def renewal_status(user):
    """Where the user's plan stands, for banners in the apps.

    state: 'active', 'ending' (within REMIND_DAYS_BEFORE days), 'expired' (recently) or 'none'."""
    payment = latest_paid(user) if user.is_authenticated else None
    if payment is None:
        return {'state': 'none'}
    days_left = (payment.valid_until - timezone.localdate()).days
    if days_left < -EXPIRED_NOTICE_DAYS:
        return {'state': 'none'}
    state = 'expired' if days_left < 0 else 'ending' if days_left <= REMIND_DAYS_BEFORE else 'active'
    return {'state': state, 'days_left': days_left, 'valid_until': payment.valid_until,
            'plan': plan_label(payment.plan)}
