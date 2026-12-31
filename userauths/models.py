from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from django.utils.timezone import now
from django.conf import settings
from django.contrib.sessions.models import Session

# Create your models here.
# Define grade choices
GRADE_CHOICES = [
    ('Grade 1', 'Grade 1'),
    ('Grade 2', 'Grade 2'),
    ('Grade 3', 'Grade 3'),
    ('Grade 4', 'Grade 4'),
    ('Grade 5', 'Grade 5'),
    ('Grade 6', 'Grade 6'),
    ('Grade 7', 'Grade 7'),
    ('Grade 8', 'Grade 8'),
    ('Grade 9', 'Grade 9'),
    ('Grade 10', 'Grade 10'),
    ('Grade 11', 'Grade 11'),
    ('Grade 12', 'Grade 12'),
    # 8-4-4 secondary school
    ('Form 1', 'Form 1'),
    ('Form 2', 'Form 2'),
    ('Form 3', 'Form 3'),
    ('Form 4', 'Form 4'),
]
class User(AbstractUser):
    ''' extends the user definition '''
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=100)
    profiles = models.ManyToManyField('Profile', blank=True, related_name='profile')
    # Which terms and privacy policy they accepted at sign-up (see web/legal). Blank on older accounts.
    terms_version = models.CharField(max_length=10, blank=True, editable=False)
    terms_accepted_at = models.DateTimeField(null=True, blank=True, editable=False)

    class AccountType(models.TextChoices):
        STUDENT = 'student', 'Student'
        PARENT = 'parent', 'Parent'

    account_type = models.CharField(max_length=10, choices=AccountType.choices, blank=True,
                                    help_text='Who signed up. Blank on older accounts and in the phone app.')
    weekly_report = models.BooleanField(default=False, help_text='Email a progress report every Sunday')
    report_sent_on = models.DateField(null=True, blank=True, editable=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ['username']

    def __str__(self):
        return self.username
    

HANDLE_RE = r'^[a-z0-9._]{3,20}$'


class School(models.Model):
    """A school learners can pick, so everyone at one school counts together.
    Schools learners ask for start unapproved and only show on boards once staff approve them."""
    name = models.CharField(max_length=120, unique=True)
    county = models.CharField(max_length=40, blank=True)
    approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


def make_handle(name, taken=None):
    """A free username from a display name, e.g. "Zuri Mwangi" -> "zuri.m", "zuri.m2"."""
    import re
    parts = re.sub(r'[^a-z0-9 ]', '', (name or '').lower()).split()
    base = (parts[0][:14] if parts else 'learner') + ('.' + parts[1][0] if len(parts) > 1 else '')
    base = base if len(base) >= 3 else (base + 'xyz')[:3]
    taken = taken if taken is not None else set()
    handle, n = base, 1
    while handle in taken or Profile.objects.filter(handle=handle).exists():
        n += 1
        handle = f'{base}{n}'
    return handle


class Profile(models.Model):
    '''a class that defines a user profile'''
    class Colour(models.TextChoices):
        """Behind the first letter of the name, for learners without a photo."""
        BLUE = 'blue', 'Blue'
        LIME = 'lime', 'Lime'
        TEAL = 'teal', 'Teal'
        PURPLE = 'purple', 'Purple'
        ORANGE = 'orange', 'Orange'

    #id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=50)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='user_profiles')
    #user = models.OneToOneField(User, on_delete=models.CASCADE)
    bio = models.TextField(max_length=500, blank=True)
    birth_date = models.DateField(null=True, blank=True, default=timezone.now)
    profile_picture = models.ImageField(upload_to='profile_pictures/', null=True, blank=True)
    avatar_colour = models.CharField(max_length=10, choices=Colour.choices, default=Colour.BLUE)
    school = models.CharField(max_length=50, blank=True)
    grade = models.CharField(max_length=50, choices=GRADE_CHOICES)
    # What other learners see: never the real name.
    handle = models.CharField(max_length=20, unique=True, null=True, blank=True,
                              help_text='Public username, shown to other learners instead of the real name')
    school_ref = models.ForeignKey(School, on_delete=models.SET_NULL, null=True, blank=True, related_name='profiles')
    show_school = models.BooleanField(default=True, help_text='Show the school next to the username on boards')

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.handle:
            self.handle = make_handle(self.name)
        text = ' '.join((self.school or '').split())
        if text and not self.school_ref_id:  # e.g. a profile made in the phone app
            self.school_ref = (School.objects.filter(name__iexact=text).first()
                               or School.objects.create(name=text[:120], approved=False))
        super().save(*args, **kwargs)

    @property
    def public_school(self):
        """The school other learners may see, or ''."""
        s = self.school_ref
        return s.name if s and s.approved and self.show_school else ''


class UserSession(models.Model):
    user = models.ForeignKey('User', on_delete=models.CASCADE)  # Link to your custom user model
    session = models.OneToOneField(Session, on_delete=models.CASCADE)  # Link to Django's session model
    ip_address = models.GenericIPAddressField()  # Track the user's IP
    user_agent = models.TextField()  # Track the browser/device details
    created_at = models.DateTimeField(default=now)  # When the session was created

    def __str__(self):
        return f"Session for {self.user.email} from {self.ip_address}"


class SignInGuard(models.Model):
    """Wrong passwords in a row for one account. In the database, so every copy of the server sees it."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='signin_guard')
    failures = models.PositiveSmallIntegerField(default=0)
    last_failure = models.DateTimeField(null=True, blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)
