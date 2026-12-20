"""Paystack webhook: Paystack calls this after each payment, even if the student closed the page.

Set the URL in the Paystack dashboard (Settings > API Keys & Webhooks > Webhook URL):
    https://YOUR-SERVER/api/payments/webhook/
"""
import json
import logging

from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from payments.models import Payment

from .subscriptions import activate, paid_in_full, valid_signature

logger = logging.getLogger(__name__)


@csrf_exempt  # Paystack can't send a CSRF token; the signature check below replaces it
@require_POST
def paystack_webhook(request):
    if not valid_signature(request.body, request.headers.get('X-Paystack-Signature', '')):
        logger.warning('Paystack webhook with a bad signature was refused.')
        return HttpResponse(status=401)
    try:
        event = json.loads(request.body)
    except ValueError:
        return HttpResponse(status=400)

    # Answer 200 to everything signed, even events we ignore: Paystack retries anything else.
    if event.get('event') != 'charge.success':
        return HttpResponse(status=200)
    tx = event.get('data') or {}
    payment = Payment.objects.filter(reference=tx.get('reference') or '').select_related('plan').first()
    if payment is None:
        logger.warning('Paystack webhook for an unknown reference %r.', tx.get('reference'))
    elif payment.verified:
        pass  # already activated when the student came back to the site
    elif paid_in_full(payment, tx):
        activate(payment, tx)
        logger.info('Payment %s activated by webhook.', payment.reference)
    else:
        logger.warning('Paystack webhook for %s did not cover the price; not activated.', payment.reference)
    return HttpResponse(status=200)
