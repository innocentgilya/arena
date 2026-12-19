"""Subscription helpers shared by the API views and serializers."""
import secrets
from datetime import timedelta

import requests
from django.conf import settings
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


def profile_limit_message(user):
    """Why this user may not add another profile, or None if they may."""
    payment = active_payment(user)
    if payment is None and not user.is_staff:
        return 'Subscribe to a plan before creating a profile.'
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
    """Ask Paystack whether the payment succeeded and for the right amount."""
    try:
        resp = requests.get(f'{settings.PAYSTACK_BASE_URL}/transaction/verify/{payment.reference}',
                            headers=_headers(), timeout=PAYSTACK_TIMEOUT)
        data = resp.json()
    except (requests.RequestException, ValueError):
        return False
    tx = data.get('data') or {}
    return (
        resp.status_code == 200
        and data.get('status') is True
        and tx.get('status') == 'success'
        and int(tx.get('amount', 0)) >= int(payment.amount * 100)
    )


def activate(payment):
    """Mark a payment verified and start its subscription period today."""
    payment.verified = True
    days = payment.plan.duration_days if payment.plan else 30
    payment.valid_until = timezone.localdate() + timedelta(days=days)
    payment.save(update_fields=['verified', 'valid_until'])
    return payment
