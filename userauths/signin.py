"""Checking an email and password, with a message that says what was wrong.
Used by the website and by the phone app (/api/auth/login/), so both say the same thing."""
import math
from datetime import timedelta

from django.contrib.auth import authenticate, get_user_model
from django.db import transaction
from django.utils import timezone

from .models import SignInGuard

NO_ACCOUNT = 'no_account', 'No account uses this email. Check the spelling, or create an account.'
WRONG_PASSWORD = 'wrong_password', 'Wrong password. Try again, or use "Forgot your password?".'
SWITCHED_OFF = 'account_off', 'This account is switched off. Write to info@studyarena.co.ke for help.'
LOCKED = 'too_many_tries'
MAX_TRIES = 5
WAIT = timedelta(minutes=15)


def _locked(until):
    minutes = max(1, math.ceil((until - timezone.now()).total_seconds() / 60))
    return LOCKED, (f'Too many wrong passwords. Try again in {minutes} minute{"" if minutes == 1 else "s"}, '
                    'or use "Forgot your password?".')


def check(email, password, request=None):
    """(user, None) when they match, else (None, (code, message)).

    After MAX_TRIES wrong passwords the account waits, even for the right password.
    The row is locked while we look, so guesses sent at the same moment are all counted."""
    account = get_user_model().objects.filter(email__iexact=email.strip()).first()
    if account is None:
        return None, NO_ACCOUNT
    if not account.is_active:
        return None, SWITCHED_OFF
    with transaction.atomic():
        SignInGuard.objects.get_or_create(user=account)
        guard = SignInGuard.objects.select_for_update().get(user=account)
        now = timezone.now()
        if guard.locked_until and guard.locked_until > now:
            return None, _locked(guard.locked_until)
        user = authenticate(request, username=account.email, password=password)
        if user:
            if guard.failures:
                clear(account)
            return user, None
        if guard.last_failure is None or now - guard.last_failure > WAIT:
            guard.failures = 0
        guard.failures += 1
        guard.last_failure = now
        guard.locked_until = now + WAIT if guard.failures >= MAX_TRIES else None
        left = MAX_TRIES - guard.failures
        if left <= 0:
            guard.failures = 0
        guard.save()
    if left <= 0:
        return None, _locked(guard.locked_until)
    code, message = WRONG_PASSWORD
    if left <= 2:
        message += f' {left} {"try" if left == 1 else "tries"} left.'
    return None, (code, message)


def clear(user):
    """Forget the wrong tries, e.g. once a new password is chosen from the emailed link."""
    SignInGuard.objects.filter(user=user).update(failures=0, last_failure=None, locked_until=None)
