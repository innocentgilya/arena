import datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import AccessToken

from library.models import Book, PastPapaer, UserBook
from payments.models import Payment, SubscriptionPlan
from social.models import AnswerQuestion, AskQuestion
from userauths.models import GRADE_CHOICES as PROFILE_GRADE_CHOICES, Profile

from web import legal

from .subscriptions import active_payment, renewal_status

User = get_user_model()


# ---------------------------------------------------------------- accounts

class RefreshSerializer(TokenRefreshSerializer):
    """Refuses (401) once the password has changed or the account is off, so the app asks to sign in again."""

    def validate(self, attrs):
        data = super().validate(attrs)
        JWTAuthentication().get_user(AccessToken(data['access']))
        return data


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    accept_terms = serializers.BooleanField(write_only=True)
    adult_or_allowed = serializers.BooleanField(write_only=True)

    class Meta:
        model = User
        fields = ['id', 'email', 'username', 'password', 'account_type', 'accept_terms', 'adult_or_allowed']

    def validate_accept_terms(self, value):
        if not value:
            raise serializers.ValidationError('Please accept the terms and privacy policy to create an account.')
        return value

    def validate_adult_or_allowed(self, value):
        if not value:
            raise serializers.ValidationError('If you are under 18, ask your parent or guardian first.')
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return value

    def validate(self, attrs):
        attrs.pop('accept_terms'), attrs.pop('adult_or_allowed')
        validate_password(attrs['password'], User(email=attrs['email'], username=attrs['username']))
        return attrs

    def create(self, validated_data):
        parent = validated_data.get('account_type') == User.AccountType.PARENT  # they get the Sunday email
        return User.objects.create_user(weekly_report=parent, terms_version=legal.VERSION, terms_accepted_at=timezone.now(), **validated_data)


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = ['id', 'name', 'price', 'description', 'max_profiles', 'max_devices', 'duration_days']


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = SubscriptionPlanSerializer()

    class Meta:
        model = Payment
        fields = ['reference', 'amount', 'plan', 'valid_until', 'created_at']


class UserSerializer(serializers.ModelSerializer):
    subscription = serializers.SerializerMethodField()
    renewal = serializers.SerializerMethodField()
    profile_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'username', 'subscription', 'renewal', 'profile_count']

    def get_renewal(self, user):
        """'active', 'ending' (soon), 'expired' (recently) or 'none', for the renew banner."""
        status = renewal_status(user)
        if 'valid_until' in status:
            status['valid_until'] = status['valid_until'].isoformat()
        return status

    def get_subscription(self, user):
        payment = active_payment(user)
        return SubscriptionSerializer(payment).data if payment else None

    def get_profile_count(self, user):
        return user.user_profiles.count()


class LenientDateField(serializers.DateField):
    """Profile.birth_date defaults to timezone.now, so new rows can hold a datetime."""

    def to_representation(self, value):
        if isinstance(value, datetime.datetime):
            value = value.date()
        return super().to_representation(value)


class ProfileSerializer(serializers.ModelSerializer):
    grade = serializers.ChoiceField(choices=PROFILE_GRADE_CHOICES)
    birth_date = LenientDateField(required=False, allow_null=True)

    class Meta:
        model = Profile
        fields = ['id', 'name', 'bio', 'birth_date', 'profile_picture', 'school', 'grade']


# ---------------------------------------------------------------- library

class BookSerializer(serializers.ModelSerializer):
    grade_label = serializers.CharField(source='get_grade_display', read_only=True)

    class Meta:
        model = Book
        fields = ['id', 'title', 'author', 'grade', 'grade_label', 'subject', 'book_cover', 'published_date']


class PastPaperSerializer(serializers.ModelSerializer):
    grade_label = serializers.CharField(source='get_grade_display', read_only=True)

    class Meta:
        model = PastPapaer
        fields = ['id', 'title', 'grade', 'grade_label', 'subject', 'book_cover', 'published_date']


class ShelfItemSerializer(serializers.ModelSerializer):
    book = BookSerializer(read_only=True)

    class Meta:
        model = UserBook
        fields = ['id', 'book', 'current', 'read']


# ---------------------------------------------------------------- Q&A

class AnswerSerializer(serializers.ModelSerializer):
    responder_name = serializers.CharField(source='responder.handle', read_only=True)

    class Meta:
        model = AnswerQuestion
        fields = ['id', 'responder', 'responder_name', 'answer_text', 'explanation', 'created_at']
        read_only_fields = ['responder']


class QuestionSerializer(serializers.ModelSerializer):
    inquirer_name = serializers.CharField(source='inquirer.handle', read_only=True)
    answers = AnswerSerializer(many=True, read_only=True)

    class Meta:
        model = AskQuestion
        fields = ['id', 'inquirer', 'inquirer_name', 'subject', 'topic', 'question_text',
                  'diagram', 'explanation', 'created_at', 'answers']
        read_only_fields = ['inquirer']
