"""Checking an email and password, with a message that says what was wrong.
Used by the website and by the phone app (/api/auth/login/), so both say the same thing."""
from django.contrib.auth import authenticate, get_user_model

NO_ACCOUNT = 'no_account', 'No account uses this email. Check the spelling, or create an account.'
WRONG_PASSWORD = 'wrong_password', 'Wrong password. Try again, or use "Forgot your password?".'
SWITCHED_OFF = 'account_off', 'This account is switched off. Write to info@studyarena.co.ke for help.'


def check(email, password, request=None):
    """(user, None) when they match, else (None, (code, message))."""
    account = get_user_model().objects.filter(email__iexact=email.strip()).first()
    if account is None:
        return None, NO_ACCOUNT
    if not account.is_active:
        return None, SWITCHED_OFF
    user = authenticate(request, username=account.email, password=password)
    return (user, None) if user else (None, WRONG_PASSWORD)
