from django.conf import settings
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from library.models import GRADE_CHOICES, Book, PastPapaer, UserBook
from payments.models import Payment, SubscriptionPlan
from social.models import AskQuestion
from userauths import signin
from userauths.models import GRADE_CHOICES as PROFILE_GRADE_CHOICES, Profile

from . import serializers as s
from .subscriptions import (activate, active_payment, new_reference, paystack_initialize, paystack_verify,
                            profile_limit_message)


def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {'refresh': str(refresh), 'access': str(refresh.access_token)}


def owned_profile(request, profile_id):
    return get_object_or_404(Profile, id=profile_id, user=request.user)


class HasActiveSubscription(permissions.BasePermission):
    message = 'An active subscription is required. Choose a plan to continue.'

    def has_permission(self, request, view):
        if not getattr(settings, 'API_REQUIRE_SUBSCRIPTION_FOR_PDFS', True):
            return True
        user = request.user
        return user.is_authenticated and (user.is_staff or active_payment(user) is not None)


# ---------------------------------------------------------------- accounts

class RegisterView(generics.CreateAPIView):
    serializer_class = s.RegisterSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {'user': s.UserSerializer(user).data, 'tokens': tokens_for(user)},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """Email and password in, tokens out. A refusal says what was wrong:
    {"detail": "Wrong password...", "code": "wrong_password"}."""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        email, password = (str(request.data.get(k) or '') for k in ('email', 'password'))
        if not email.strip() or not password:
            return Response({'detail': 'Type your email and your password.', 'code': 'missing'}, status=400)
        user, problem = signin.check(email, password, request)
        if problem:
            return Response({'detail': problem[1], 'code': problem[0]}, status=401)
        token = TokenObtainPairSerializer.get_token(user)
        return Response({'access': str(token.access_token), 'refresh': str(token)})


class MeView(APIView):
    def get(self, request):
        return Response(s.UserSerializer(request.user).data)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def meta(request):
    """Choice lists the app needs to build its menus and forms."""
    subjects = sorted(set(Book.objects.values_list('subject', flat=True))
                      | set(PastPapaer.objects.values_list('subject', flat=True)))
    return Response({
        'book_grades': [{'value': v, 'label': l} for v, l in GRADE_CHOICES],
        'profile_grades': [{'value': v, 'label': l} for v, l in PROFILE_GRADE_CHOICES],
        'subjects': subjects,
    })


# ---------------------------------------------------------------- profiles

class ProfileViewSet(viewsets.ModelViewSet):
    serializer_class = s.ProfileSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        return self.request.user.user_profiles.all().order_by('id')

    def perform_create(self, serializer):
        refusal = profile_limit_message(self.request.user)
        if refusal:
            raise PermissionDenied(refusal)
        serializer.save(user=self.request.user)


# ---------------------------------------------------------------- library

class _CatalogViewSet(viewsets.ReadOnlyModelViewSet):
    """Shared list/filter/pdf behaviour for books and past papers."""
    search_fields = ()

    def get_queryset(self):
        qs = self.model.objects.all().order_by('-id')
        params = self.request.query_params
        if params.get('grade'):
            qs = qs.filter(grade=params['grade'])
        if params.get('subject'):
            qs = qs.filter(subject__iexact=params['subject'])
        term = params.get('search', '').strip()
        if term:
            query = Q()
            for field in self.search_fields:
                query |= Q(**{f'{field}__icontains': term})
            qs = qs.filter(query)
        return qs

    @action(detail=True, methods=['get'], permission_classes=[permissions.IsAuthenticated, HasActiveSubscription])
    def pdf(self, request, pk=None):
        item = self.get_object()
        if not item.pdf_file:
            raise Http404('This item has no PDF.')
        try:
            handle = item.pdf_file.open('rb')
        except (FileNotFoundError, ValueError):
            raise Http404('The PDF file is missing on the server.')
        if handle.read(5) != b'%PDF-':
            handle.close()
            raise Http404('This file is not a PDF. Upload the PDF again in the admin.')
        handle.seek(0)
        response = FileResponse(handle, content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename="{self.basename}-{item.pk}.pdf"'
        response['Cache-Control'] = 'private, no-store'
        return response


class BookViewSet(_CatalogViewSet):
    model = Book
    serializer_class = s.BookSerializer
    search_fields = ('title', 'author', 'subject')


class PastPaperViewSet(_CatalogViewSet):
    model = PastPapaer
    serializer_class = s.PastPaperSerializer
    search_fields = ('title', 'subject')


# ---------------------------------------------------------------- shelf

class ShelfView(APIView):
    """GET a profile's shelf, POST {"book": id} to save a book to it."""

    def get(self, request, profile_id):
        profile = owned_profile(request, profile_id)
        items = UserBook.objects.filter(profile=profile).select_related('book').order_by('-id')
        return Response(s.ShelfItemSerializer(items, many=True, context={'request': request}).data)

    def post(self, request, profile_id):
        profile = owned_profile(request, profile_id)
        book = get_object_or_404(Book, id=request.data.get('book'))
        item, created = UserBook.objects.get_or_create(user=request.user, profile=profile, book=book)
        return Response(s.ShelfItemSerializer(item, context={'request': request}).data,
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class ShelfItemView(APIView):
    """PATCH {"current": bool, "read": bool} or DELETE a book on a profile's shelf."""

    def _item(self, request, profile_id, book_id):
        profile = owned_profile(request, profile_id)
        return get_object_or_404(UserBook, profile=profile, book_id=book_id)

    def patch(self, request, profile_id, book_id):
        profile = owned_profile(request, profile_id)
        item, _ = UserBook.objects.get_or_create(
            user=request.user, profile=profile, book=get_object_or_404(Book, id=book_id))
        for field in ('current', 'read'):
            if field in request.data:
                setattr(item, field, bool(request.data[field]))
        item.save()
        return Response(s.ShelfItemSerializer(item, context={'request': request}).data)

    def delete(self, request, profile_id, book_id):
        self._item(request, profile_id, book_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- payments

class PlanListView(generics.ListAPIView):
    queryset = SubscriptionPlan.objects.all().order_by('price')
    serializer_class = s.SubscriptionPlanSerializer
    permission_classes = [permissions.AllowAny]


class PaymentInitializeView(APIView):
    """POST {"plan": id, "callback_url": optional} -> Paystack checkout URL."""

    def post(self, request):
        plan = get_object_or_404(SubscriptionPlan, id=request.data.get('plan'))
        payment = Payment.objects.create(
            user=request.user, plan=plan, amount=plan.price, reference=new_reference())
        url, error = paystack_initialize(request.user.email, plan.price, payment.reference,
                                         request.data.get('callback_url'))
        if error:
            payment.delete()
            return Response({'detail': error}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({'reference': payment.reference, 'authorization_url': url})


class PaymentVerifyView(APIView):
    """POST {"reference": ...}: confirms with Paystack, then activates the plan."""

    def post(self, request):
        reference = request.data.get('reference')
        if not reference:
            raise ValidationError({'reference': 'This field is required.'})
        payment = get_object_or_404(Payment, reference=reference, user=request.user)
        if not payment.verified:
            tx = paystack_verify(payment)
            if not tx:
                return Response({'detail': 'Payment not completed yet.'}, status=status.HTTP_402_PAYMENT_REQUIRED)
            activate(payment, tx)
        return Response(s.UserSerializer(request.user).data)


# ---------------------------------------------------------------- Q&A

class QuestionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                      mixins.CreateModelMixin, viewsets.GenericViewSet):
    """Questions are posted and answered as one of the user's profiles,
    passed as "profile" in the request body."""
    serializer_class = s.QuestionSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        qs = (AskQuestion.objects.select_related('inquirer')
              .prefetch_related('answers__responder').order_by('-created_at'))
        if self.request.query_params.get('subject'):
            qs = qs.filter(subject__iexact=self.request.query_params['subject'])
        return qs

    def perform_create(self, serializer):
        serializer.save(inquirer=owned_profile(self.request, self.request.data.get('profile')))

    @action(detail=True, methods=['post'])
    def answers(self, request, pk=None):
        question = self.get_object()
        serializer = s.AnswerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(question=question, responder=owned_profile(request, request.data.get('profile')))
        return Response(serializer.data, status=status.HTTP_201_CREATED)
