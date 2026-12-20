from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views, webhooks

app_name = 'api'

router = DefaultRouter()
router.register('profiles', views.ProfileViewSet, basename='profile')
router.register('books', views.BookViewSet, basename='book')
router.register('past-papers', views.PastPaperViewSet, basename='pastpaper')
router.register('questions', views.QuestionViewSet, basename='question')

urlpatterns = [
    # auth: login takes {"email", "password"} and returns {"access", "refresh"}
    path('auth/register/', views.RegisterView.as_view(), name='register'),
    path('auth/login/', TokenObtainPairView.as_view(), name='login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='refresh'),
    path('auth/me/', views.MeView.as_view(), name='me'),

    path('meta/', views.meta, name='meta'),

    path('profiles/<int:profile_id>/shelf/', views.ShelfView.as_view(), name='shelf'),
    path('profiles/<int:profile_id>/shelf/<int:book_id>/', views.ShelfItemView.as_view(), name='shelf-item'),

    path('plans/', views.PlanListView.as_view(), name='plans'),
    path('payments/initialize/', views.PaymentInitializeView.as_view(), name='payment-initialize'),
    path('payments/verify/', views.PaymentVerifyView.as_view(), name='payment-verify'),
    path('payments/webhook/', webhooks.paystack_webhook, name='payment-webhook'),

    # learning paths, practice, streaks and exams
    path('learn/', include('learning.urls')),

    path('', include(router.urls)),
]
