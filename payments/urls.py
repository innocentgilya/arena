"""Old payment pages: they all moved to the web app's plans page (/plans/)."""
from django.urls import path
from django.views.generic import RedirectView

app_name = 'payments'

urlpatterns = [
    path('subscription-plans/', RedirectView.as_view(pattern_name='web:plans'), name='subscription_plans'),
    path('select-plans/', RedirectView.as_view(pattern_name='web:plans'), name='select_plan'),
]
