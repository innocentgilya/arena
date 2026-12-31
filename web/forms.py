from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from social.models import AnswerQuestion, AskQuestion
import re

from userauths.models import HANDLE_RE, Profile, School

from . import photos

User = get_user_model()


class SignInForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)


CLASSES = [(f'Form {n}', f'Form {n}') for n in range(1, 5)] + [(f'Grade {n}', f'Grade {n}') for n in (7, 8, 9)]


class SignUpForm(forms.Form):
    who = forms.ChoiceField(choices=User.AccountType.choices, required=False)
    grade = forms.ChoiceField(label='Class', choices=CLASSES, required=False, widget=forms.RadioSelect)
    username = forms.CharField(label='Your name', max_length=100)
    child_name = forms.CharField(label="Your child's name", max_length=50, required=False)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput, min_length=8,
                               help_text='At least 8 characters.')
    accept_terms = forms.BooleanField(error_messages={
        'required': 'Please accept the terms and privacy policy to create an account.'})
    adult_or_allowed = forms.BooleanField(error_messages={
        'required': 'If you are under 18, ask your parent or guardian first.'})

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean(self):
        data = super().clean()
        data['who'] = data.get('who') or User.AccountType.STUDENT
        if data['who'] == User.AccountType.PARENT and data.get('grade') and not data.get('child_name') \
                and 'child_name' not in self.errors:
            self.add_error('child_name', "Type your child's name.")
        if data.get('password') and data.get('email'):
            try:
                validate_password(data['password'], User(email=data['email'], username=data.get('username', '')))
            except forms.ValidationError as exc:
                self.add_error('password', exc)
        return data


class ProfileForm(forms.ModelForm):
    handle = forms.CharField(
        label='Username', max_length=20,
        help_text='What other learners see instead of your name. 3 to 20 letters, numbers, dots or underscores. '
                  'Avoid your full name or phone number.')
    school = forms.CharField(label='School (optional)', max_length=120, required=False,
                             help_text='Counts your XP for your school. Start typing and pick your school. Not listed? Type its full name.')
    crop = forms.CharField(required=False, widget=forms.HiddenInput)  # see photos.parse_crop

    class Meta:
        model = Profile
        fields = ['name', 'handle', 'school', 'grade', 'show_school', 'profile_picture', 'avatar_colour']
        labels = {'name': "Learner's name", 'profile_picture': 'Profile picture',
                  'show_school': 'Show my school next to my username'}
        help_texts = {'profile_picture': 'Shown on your account and next to what you post in Community. Never on tables.'}
        widgets = {'profile_picture': forms.FileInput(attrs={'accept': 'image/*'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.school_ref_id:
            self.initial['school'] = self.instance.school_ref.name
        self.fields['avatar_colour'].required = False
        self.fields['handle'].widget.attrs.update({'autocomplete': 'off', 'autocapitalize': 'none',
                                                   'spellcheck': 'false'})
        self.fields['school'].widget.attrs.update({'list': 'school-list', 'autocomplete': 'off'})
        if not self.instance.pk:
            self.fields['handle'].required = False
            self.fields['handle'].help_text = 'Leave blank and we will make one from your name. ' + \
                self.fields['handle'].help_text

    def clean_handle(self):
        handle = (self.cleaned_data.get('handle') or '').strip().lstrip('@').lower()
        if not handle:
            return None
        if not re.match(HANDLE_RE, handle) or handle.replace('.', '').replace('_', '').isdigit():
            raise forms.ValidationError('Use 3 to 20 letters, numbers, dots or underscores, with at least one letter.')
        if Profile.objects.filter(handle=handle).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(f'@{handle} is taken. Try another.')
        return handle

    def clean_avatar_colour(self):
        return self.cleaned_data.get('avatar_colour') or self.instance.avatar_colour

    def clean(self):
        data = super().clean()
        upload = self.files.get('profile_picture')
        if upload and data.get('profile_picture'):
            if upload.size > photos.MAX_BYTES:
                self.add_error('profile_picture', 'That photo is too big. Choose one under 12 MB.')
                return data
            try:
                data['profile_picture'] = photos.square(upload, photos.parse_crop(data.get('crop')))
            except Exception:  # noqa: BLE001 - Pillow raises many kinds for a damaged photo
                self.add_error('profile_picture', 'We could not read that photo. Try another one.')
        elif self.data.get('profile_picture-clear'):
            data['profile_picture'] = False  # Django's way of saying "remove it"
        return data

    def clean_school(self):
        name = ' '.join((self.cleaned_data.get('school') or '').split())
        if name and len(name) < 3:
            raise forms.ValidationError('Type your school\'s name.')
        return name

    def save(self, commit=True):
        profile = super().save(commit=False)
        name = self.cleaned_data['school']
        school = None
        if name:
            school = School.objects.filter(name__iexact=name).first() or School.objects.create(name=name, approved=False)
        profile.school_ref = school
        profile.school = name[:50]
        if commit:
            profile.save()
        return profile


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
