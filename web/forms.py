from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from social.models import AnswerQuestion, AskQuestion
from userauths.models import Profile

User = get_user_model()


class SignInForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)


class SignUpForm(forms.Form):
    username = forms.CharField(label='Your name', max_length=100)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput, min_length=8,
                               help_text='At least 8 characters.')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean(self):
        data = super().clean()
        if data.get('password') and data.get('email'):
            try:
                validate_password(data['password'], User(email=data['email'], username=data.get('username', '')))
            except forms.ValidationError as exc:
                self.add_error('password', exc)
        return data


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['name', 'school', 'grade', 'profile_picture']
        labels = {'profile_picture': 'Picture (optional)'}


class AskForm(forms.ModelForm):
    class Meta:
        model = AskQuestion
        fields = ['subject', 'topic', 'question_text', 'diagram']
        labels = {'question_text': 'Your question', 'diagram': 'Diagram or photo (optional)'}
        widgets = {'question_text': forms.Textarea(attrs={'rows': 4})}


class AnswerForm(forms.ModelForm):
    class Meta:
        model = AnswerQuestion
        fields = ['answer_text', 'explanation']
        labels = {'answer_text': 'Your answer', 'explanation': 'How you got it (optional)'}
        widgets = {'answer_text': forms.Textarea(attrs={'rows': 3}),
                   'explanation': forms.Textarea(attrs={'rows': 3})}
