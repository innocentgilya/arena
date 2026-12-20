"""Question bank, learning paths, progress, streaks and exams.

Structure (built to hold any country's syllabus):

    Curriculum (Kenya 8-4-4, Kenya CBC, ...)
      └─ GradeLevel (Form 1..4, Grade 7..9, ...)
    Subject (Mathematics, ...)
    Topic (curriculum + grade + subject, e.g. "Indices and Logarithms")
      └─ Step: one level of the topic's learning path
           └─ Question (only APPROVED questions reach learners)
"""
from django.conf import settings
from django.db import models

from userauths.models import GRADE_CHOICES, Profile


class Curriculum(models.Model):
    code = models.SlugField(unique=True, help_text='e.g. ke-844, ke-cbc')
    name = models.CharField(max_length=100)
    short_name = models.CharField(max_length=20, help_text='Shown on buttons, e.g. "8-4-4"')
    country = models.CharField(max_length=2, default='KE', help_text='ISO country code')
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['country', 'order']

    def __str__(self):
        return self.name


class GradeLevel(models.Model):
    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name='grades')
    code = models.SlugField(help_text='e.g. form-2, grade-9')
    name = models.CharField(max_length=50)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['curriculum', 'order']
        unique_together = ('curriculum', 'code')

    def __str__(self):
        return f'{self.curriculum.short_name} {self.name}'


NOTES_HELP = ('Short notes shown before the learner starts. Each line is a paragraph, or starts with '
              '"## " (heading), "- " (list item), "> " (worked example) or "! " (key rule). '
              '**bold**, maths in $...$.')


class Subject(models.Model):
    name = models.CharField(max_length=60)
    slug = models.SlugField(unique=True)
    color = models.CharField(max_length=7, default='#005246', help_text='Hex colour for the app')
    icon = models.CharField(max_length=40, default='book-open',
                            help_text='Phosphor icon name, e.g. "math-operations" (phosphoricons.com)')
    is_available = models.BooleanField(
        default=True, help_text='Untick to show the subject as "Coming soon" on the Learn page')
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


class Topic(models.Model):
    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name='topics')
    grade = models.ForeignKey(GradeLevel, on_delete=models.CASCADE, related_name='topics')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='topics')
    strand = models.CharField(max_length=80, blank=True, help_text='CBC strand, e.g. "Numbers"')
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140)
    description = models.TextField(blank=True)
    notes = models.TextField(blank=True, help_text=NOTES_HELP)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['curriculum', 'grade__order', 'order']
        unique_together = ('grade', 'subject', 'slug')

    def __str__(self):
        return f'{self.grade} · {self.name}'


class Step(models.Model):
    """One level on a topic's learning path. Unlocks when the previous one is mastered."""
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='steps')
    order = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=120)
    objective = models.TextField(blank=True, help_text='What the learner can do after this level')
    notes = models.TextField(blank=True, help_text=NOTES_HELP)
    mastery_questions = models.PositiveIntegerField(
        default=20, help_text='Mastery is judged on this many most recent answers')
    mastery_accuracy = models.PositiveIntegerField(
        default=80, help_text='Percent correct needed across those answers')
    xp_reward = models.PositiveIntegerField(default=50, help_text='Bonus XP on mastering')

    class Meta:
        ordering = ['topic', 'order']
        unique_together = ('topic', 'order')

    def __str__(self):
        return f'{self.topic.name} – L{self.order}: {self.title}'


class Question(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft – needs review'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    class Kind(models.TextChoices):
        MCQ = 'mcq', 'Multiple choice'
        NUMERIC = 'numeric', 'Numeric answer'

    class Source(models.TextChoices):
        AI = 'ai', 'AI draft'
        TEACHER = 'teacher', 'Teacher / admin'
        KCSE = 'kcse', 'KCSE past paper'
        KCPE = 'kcpe', 'KCPE past paper'
        KJSEA = 'kjsea', 'KJSEA past paper'
        OTHER = 'other', 'Other'

    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='questions')
    step = models.ForeignKey(Step, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name='questions')
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.MCQ)
    difficulty = models.PositiveSmallIntegerField(default=2, help_text='1 (easy) to 5 (hard)')
    stem = models.TextField(help_text='Question text. Write maths in LaTeX between $...$')
    choices = models.JSONField(default=list, blank=True, help_text='MCQ options (list of text)')
    correct_index = models.PositiveSmallIntegerField(null=True, blank=True,
                                                     help_text='MCQ: index of the right option, from 0')
    answer = models.CharField(max_length=60, blank=True,
                              help_text='Numeric: the answer, e.g. 3, -0.5 or 2/3')
    tolerance = models.FloatField(default=0, help_text='Numeric: allowed difference')
    explanation = models.TextField(help_text='Worked solution shown after answering')
    hint = models.CharField(max_length=300, blank=True)
    diagram = models.ImageField(upload_to='question_diagrams/', null=True, blank=True)

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT,
                              db_index=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.AI)
    exam_year = models.PositiveIntegerField(null=True, blank=True)
    paper = models.CharField(max_length=20, blank=True, help_text='e.g. "Paper 1"')
    question_number = models.CharField(max_length=20, blank=True)
    review_note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name='reviewed_questions')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    times_answered = models.PositiveIntegerField(default=0)
    times_correct = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['topic', 'step__order', 'difficulty', 'id']

    def __str__(self):
        return f'[{self.get_status_display()}] {self.stem[:70]}'

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.kind == self.Kind.MCQ:
            if not isinstance(self.choices, list) or len(self.choices) < 2:
                raise ValidationError({'choices': 'A multiple-choice question needs at least 2 options.'})
            if self.correct_index is None or self.correct_index >= len(self.choices):
                raise ValidationError({'correct_index': 'Pick which option is correct (counting from 0).'})
        elif not self.answer:
            raise ValidationError({'answer': 'A numeric question needs an answer.'})
        if self.step_id and self.step.topic_id != self.topic_id:
            raise ValidationError({'step': 'This level belongs to a different topic.'})


# ---------------------------------------------------------------- learner progress

class LearnerStats(models.Model):
    profile = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name='learning_stats')
    xp = models.PositiveIntegerField(default=0)
    current_streak = models.PositiveIntegerField(default=0)
    longest_streak = models.PositiveIntegerField(default=0)
    last_active = models.DateField(null=True, blank=True)
    daily_goal = models.PositiveIntegerField(default=10, help_text='Questions per day')
    streak_freezes = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f'{self.profile} · {self.xp} XP · {self.current_streak}🔥'


class DailyActivity(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='daily_activity')
    date = models.DateField()
    answered = models.PositiveIntegerField(default=0)
    correct = models.PositiveIntegerField(default=0)
    xp = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('profile', 'date')
        ordering = ['-date']


class StepProgress(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='step_progress')
    step = models.ForeignKey(Step, on_delete=models.CASCADE, related_name='progress')
    mastered_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('profile', 'step')


class WeeklyChallenge(models.Model):
    """A timed set of questions that is the same for every learner on a curriculum.

    Weekly challenges run Monday to Sunday; monthly exams run from the 1st to the
    end of the month. Each profile gets one attempt, ranked by score, then time."""
    class Kind(models.TextChoices):
        WEEKLY = 'weekly', 'Weekly challenge'
        MONTHLY = 'monthly', 'Monthly exam'

    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name='challenges')
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.WEEKLY)
    week_start = models.DateField('opens on', help_text='The Monday (weekly) or the 1st of the month (monthly)')
    title = models.CharField(max_length=120)
    question_ids = models.JSONField(default=list, help_text='Approved question ids, in order')
    time_limit_minutes = models.PositiveIntegerField(default=20)
    bonus_xp = models.PositiveIntegerField(default=25, help_text='XP for taking part')
    finalized = models.BooleanField(default=False, help_text='Set once it is over and trophies are given')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-week_start']
        unique_together = ('curriculum', 'kind', 'week_start')
        verbose_name = 'challenge or monthly exam'
        verbose_name_plural = 'challenges and monthly exams'

    def __str__(self):
        return f'{self.curriculum.short_name} · {self.title}'


class Tournament(models.Model):
    """A knockout competition in rounds. Learners join, sit each round within its
    window, and only the best of each round go through to the next."""
    title = models.CharField(max_length=120)
    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name='tournaments')
    for_grade = models.CharField(max_length=50, blank=True, choices=GRADE_CHOICES,
                                 help_text='Only learners in this grade or form can join. Leave empty for everyone.')
    topics = models.ManyToManyField(Topic, blank=True, related_name='tournaments',
                                    help_text='Questions come from these topics. Leave empty for the whole syllabus.')
    description = models.TextField(blank=True)
    prize = models.CharField(max_length=160, blank=True, help_text='e.g. "Certificate and 500 XP for the winner"')
    winner_xp = models.PositiveIntegerField(default=300, help_text='XP for the winner (second gets half, third a quarter)')
    is_published = models.BooleanField(default=True, help_text='Learners only see published tournaments')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class TournamentRound(models.Model):
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='rounds')
    number = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=60, help_text='e.g. Qualifier, Semi-final, Final')
    opens_at = models.DateTimeField()
    closes_at = models.DateTimeField()
    question_count = models.PositiveIntegerField(default=20)
    time_limit_minutes = models.PositiveIntegerField(default=30)
    advance = models.PositiveIntegerField(null=True, blank=True,
                                          help_text='How many go through to the next round. Leave empty on the final.')
    question_ids = models.JSONField(default=list, blank=True,
                                    help_text='Filled automatically from approved questions when the round opens')
    finalized = models.BooleanField(default=False)

    class Meta:
        ordering = ['tournament', 'number']
        unique_together = ('tournament', 'number')

    def __str__(self):
        return f'{self.tournament} · {self.name}'


class TournamentEntry(models.Model):
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='entries')
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='tournament_entries')
    joined_at = models.DateTimeField(auto_now_add=True)
    out_in_round = models.PositiveSmallIntegerField(null=True, blank=True,
                                                    help_text='The round this learner was knocked out in')
    final_rank = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ['joined_at']
        unique_together = ('tournament', 'profile')
        verbose_name_plural = 'tournament entries'

    def __str__(self):
        return f'{self.profile} in {self.tournament}'


class Exam(models.Model):
    class Kind(models.TextChoices):
        CUSTOM = 'custom', 'Custom exam'
        CHALLENGE = 'challenge', 'Weekly challenge'
        MONTHLY = 'monthly', 'Monthly exam'
        TOURNAMENT = 'tournament', 'Tournament round'

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='exams')
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.CUSTOM)
    challenge = models.ForeignKey(WeeklyChallenge, on_delete=models.CASCADE, null=True, blank=True,
                                  related_name='attempts')
    round = models.ForeignKey(TournamentRound, on_delete=models.CASCADE, null=True, blank=True,
                              related_name='attempts')
    title = models.CharField(max_length=120)
    curriculum = models.ForeignKey(Curriculum, on_delete=models.SET_NULL, null=True, blank=True)
    config = models.JSONField(default=dict, blank=True)
    time_limit_minutes = models.PositiveIntegerField(null=True, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    xp_earned = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-started_at']
        constraints = [
            models.UniqueConstraint(fields=['profile', 'challenge'], condition=models.Q(challenge__isnull=False),
                                    name='one_attempt_per_challenge'),
            models.UniqueConstraint(fields=['profile', 'round'], condition=models.Q(round__isnull=False),
                                    name='one_attempt_per_round'),
        ]

    @property
    def duration_seconds(self):
        if not self.submitted_at:
            return None
        seconds = (self.submitted_at - self.started_at).total_seconds()
        if self.time_limit_minutes:
            seconds = min(seconds, self.time_limit_minutes * 60)
        return int(seconds)

    def __str__(self):
        return f'{self.profile} · {self.title}'


class ExamQuestion(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='items')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    order = models.PositiveIntegerField()
    selected_index = models.PositiveSmallIntegerField(null=True, blank=True)
    answer_text = models.CharField(max_length=60, blank=True)
    is_correct = models.BooleanField(null=True)

    class Meta:
        ordering = ['exam', 'order']
        unique_together = ('exam', 'order')


class Attempt(models.Model):
    """Every answered question, from practice or an exam."""
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='attempts')
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='attempts')
    step = models.ForeignKey(Step, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name='attempts')
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, null=True, blank=True,
                             related_name='attempts')
    is_correct = models.BooleanField()
    time_ms = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']


class EarnedAchievement(models.Model):
    """A trophy a profile has won. The trophies themselves are defined in learning/achievements.py."""
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='achievements')
    code = models.SlugField(max_length=40)
    earned_at = models.DateTimeField(auto_now_add=True)
    seen = models.BooleanField(default=False)

    class Meta:
        ordering = ['-earned_at']
        unique_together = ('profile', 'code')

    def __str__(self):
        return f'{self.profile} · {self.code}'
