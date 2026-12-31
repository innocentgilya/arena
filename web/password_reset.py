"""Forgotten passwords: ask for a link, get it by email, choose a new password.

Built on Django's own reset views, so links are signed, work once and expire
(PASSWORD_RESET_TIMEOUT). The page says the same thing whether or not the email has an account.
"""
import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from django.core.cache import cache
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse, reverse_lazy

from userauths import signin

logger = logging.getLogger(__name__)
WAIT = 60  # seconds before the same account can be emailed another link


class ForgotForm(PasswordResetForm):
    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email,
                  html_email_template_name=None):
        user = context['user']
        key = f'password-reset:{user.pk}'
        if not cache.add(key, 1, WAIT):
            return
        # SITE_URL, never the address in the request, which a stranger could fake
        link = settings.SITE_URL + reverse('web:password_new', args=[context['uid'], context['token']])
        context = {'name': user.username, 'url': link}
        try:
            send_mail('Choose a new StudyArena password', render_to_string('web/email/password_reset.txt', context),
                      settings.DEFAULT_FROM_EMAIL, [to_email],
                      html_message=render_to_string('web/email/password_reset.html', context))
        except Exception:  # noqa: BLE001 - an error page would also reveal that the account exists
            logger.exception('Password reset email failed for user %s.', user.pk)
            cache.delete(key)


class NewPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['new_password1'].help_text = 'At least 8 characters.'
        self.fields['new_password2'].label = 'Type it again'
        self.fields['new_password2'].help_text = ''


class Forgot(auth_views.PasswordResetView):
    form_class = ForgotForm
    template_name = 'web/password_forgot.html'
    success_url = reverse_lazy('web:password_sent')


class Sent(auth_views.PasswordResetDoneView):
    template_name = 'web/password_sent.html'


class New(auth_views.PasswordResetConfirmView):
    form_class = NewPasswordForm
    template_name = 'web/password_new.html'
    success_url = reverse_lazy('web:signin')

    def form_valid(self, form):
        signin.clear(self.user)
        messages.success(self.request, 'Your password is changed. Sign in with the new one.')
        return super().form_valid(form)
