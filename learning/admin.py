from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html, format_html_join

from .models import (Announcement, Attempt, Curriculum, DailyActivity, EarnedAchievement, Exam, ExamFeedback, ExamPlan, ExamReminder, GradeLevel,
                     LearnerStats, QuestionReport,
                     Question, Step, StepProgress, Subject, Topic, Tournament, TournamentEntry,
                     TournamentRound, WeeklyChallenge)


class GradeInline(admin.TabularInline):
    model = GradeLevel
    extra = 0


@admin.register(Curriculum)
class CurriculumAdmin(admin.ModelAdmin):
    list_display = ['name', 'short_name', 'country', 'is_active', 'order']
    inlines = [GradeInline]


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'icon', 'is_available', 'order']
    list_editable = ['is_available', 'order']
    prepopulated_fields = {'slug': ('name',)}


class StepInline(admin.StackedInline):
    model = Step
    extra = 0
    fields = [('order', 'title'), 'objective', 'notes', ('mastery_questions', 'mastery_accuracy', 'xp_reward')]


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ['name', 'grade', 'subject', 'strand', 'order', 'approved_questions', 'draft_questions']
    list_filter = ['curriculum', 'grade', 'subject']
    search_fields = ['name', 'strand']
    prepopulated_fields = {'slug': ('name',)}
    inlines = [StepInline]

    @admin.display(description='Approved')
    def approved_questions(self, obj):
        return obj.questions.filter(status=Question.Status.APPROVED).count()

    @admin.display(description='Drafts')
    def draft_questions(self, obj):
        return obj.questions.filter(status=Question.Status.DRAFT).count()


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    """Review queue: filter Status = Draft, read the preview, then approve or reject."""
    list_display = ['short_stem', 'status_badge', 'topic', 'step_order', 'difficulty', 'source',
                    'accuracy']
    list_filter = ['status', 'source', 'topic__curriculum', 'topic__grade', 'topic', 'difficulty', 'thinking_level']
    search_fields = ['stem', 'explanation']
    list_per_page = 50
    actions = ['approve', 'reject', 'back_to_draft']
    readonly_fields = ['preview', 'reviewed_by', 'reviewed_at', 'created_at', 'times_answered',
                       'times_correct']
    autocomplete_fields = ['topic']
    fieldsets = [
        ('Review', {'fields': ['preview', 'status', 'review_note']}),
        ('Question', {'fields': ['topic', 'step', 'kind', 'difficulty', 'stem', 'choices',
                                 'correct_index', 'answer', 'tolerance', 'hint', 'explanation',
                                 'diagram']}),
        ('Source', {'fields': ['source', 'exam_year', 'paper', 'question_number']}),
        ('Stats', {'classes': ['collapse'],
                   'fields': ['times_answered', 'times_correct', 'reviewed_by', 'reviewed_at',
                              'created_at']}),
    ]

    @admin.display(description='Question')
    def short_stem(self, obj):
        return obj.stem if len(obj.stem) <= 90 else obj.stem[:90] + '…'

    @admin.display(description='Status', ordering='status')
    def status_badge(self, obj):
        colour = {'draft': '#b26a00', 'approved': '#1b7f3b', 'rejected': '#b3261e'}[obj.status]
        return format_html('<b style="color:{}">{}</b>', colour, obj.get_status_display())

    @admin.display(description='Level', ordering='step__order')
    def step_order(self, obj):
        return f'L{obj.step.order}' if obj.step else '–'

    @admin.display(description='Learners correct')
    def accuracy(self, obj):
        if not obj.times_answered:
            return '–'
        return f'{round(100 * obj.times_correct / obj.times_answered)}% of {obj.times_answered}'

    @admin.display(description='Preview')
    def preview(self, obj):
        if not obj.pk:
            return '–'
        if obj.kind == Question.Kind.MCQ:
            options = format_html_join(
                '', '<li style="{}">{} {}</li>',
                (('font-weight:bold;color:#1b7f3b' if i == obj.correct_index else '',
                  '✔' if i == obj.correct_index else '•', c) for i, c in enumerate(obj.choices or [])))
            answer = format_html('<ol style="list-style:none;padding-left:0">{}</ol>', options)
        else:
            answer = format_html('<p><b>Answer:</b> {}</p>', obj.answer)
        return format_html(
            '<div style="max-width:720px;white-space:pre-wrap"><p>{}</p>{}'
            '<p><b>Explanation</b><br>{}</p><p style="color:#666">LaTeX between $…$ is shown as '
            'formatted maths in the app.</p></div>', obj.stem, answer, obj.explanation)

    def _set_status(self, request, queryset, new_status):
        n = queryset.update(status=new_status, reviewed_by=request.user, reviewed_at=timezone.now())
        self.message_user(request, f'{n} question(s) marked {new_status}.', messages.SUCCESS)

    @admin.action(description='✔ Approve selected (learners will see them)')
    def approve(self, request, queryset):
        self._set_status(request, queryset, Question.Status.APPROVED)

    @admin.action(description='✘ Reject selected')
    def reject(self, request, queryset):
        self._set_status(request, queryset, Question.Status.REJECTED)

    @admin.action(description='Move back to draft')
    def back_to_draft(self, request, queryset):
        self._set_status(request, queryset, Question.Status.DRAFT)

    def save_model(self, request, obj, form, change):
        if change and 'status' in form.changed_data:
            obj.reviewed_by, obj.reviewed_at = request.user, timezone.now()
        super().save_model(request, obj, form, change)


@admin.register(LearnerStats)
class LearnerStatsAdmin(admin.ModelAdmin):
    list_display = ['profile', 'xp', 'current_streak', 'longest_streak', 'last_active', 'daily_goal']


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ['title', 'kind', 'profile', 'started_at', 'submitted_at', 'score', 'total']
    list_filter = ['kind']


@admin.register(WeeklyChallenge)
class WeeklyChallengeAdmin(admin.ModelAdmin):
    list_display = ['title', 'kind', 'curriculum', 'week_start', 'question_count', 'time_limit_minutes', 'players',
                    'finalized']
    list_filter = ['kind', 'curriculum']
    readonly_fields = ['finalized']

    @admin.display(description='Questions')
    def question_count(self, obj):
        return len(obj.question_ids)

    @admin.display(description='Players')
    def players(self, obj):
        return obj.attempts.filter(submitted_at__isnull=False).count()


class TournamentRoundInline(admin.TabularInline):
    model = TournamentRound
    extra = 0
    fields = ['number', 'name', 'opens_at', 'closes_at', 'question_count', 'time_limit_minutes', 'advance',
              'finalized']
    readonly_fields = ['finalized']


@admin.register(Tournament)
class TournamentAdmin(admin.ModelAdmin):
    list_display = ['title', 'curriculum', 'for_grade', 'state', 'round_count', 'entrant_count', 'is_published']
    list_filter = ['curriculum', 'is_published']
    filter_horizontal = ['topics']
    inlines = [TournamentRoundInline]
    actions = ['settle']

    @admin.display(description='Status')
    def state(self, obj):
        from .tournaments import status
        return status(obj).capitalize()

    @admin.display(description='Rounds')
    def round_count(self, obj):
        return obj.rounds.count()

    @admin.display(description='Entrants')
    def entrant_count(self, obj):
        return obj.entries.count()

    @admin.action(description='Settle closed rounds now (who goes through, who won)')
    def settle(self, request, queryset):
        from .tournaments import refresh
        for t in queryset:
            refresh(t)
        self.message_user(request, 'Closed rounds settled.')


@admin.register(TournamentEntry)
class TournamentEntryAdmin(admin.ModelAdmin):
    list_display = ['profile', 'tournament', 'joined_at', 'out_in_round', 'final_rank']
    list_filter = ['tournament']


@admin.register(EarnedAchievement)
class EarnedAchievementAdmin(admin.ModelAdmin):
    list_display = ['profile', 'code', 'earned_at', 'seen']
    list_filter = ['code']


admin.site.register(DailyActivity)
admin.site.register(StepProgress)
admin.site.register(Attempt)


@admin.register(ExamPlan)
class ExamPlanAdmin(admin.ModelAdmin):
    """Exam plans are made in the web app's Exam builder; this is for looking things up."""
    list_display = ['title', 'kind', 'curriculum', 'grade', 'opens_on', 'status', 'created_by']
    list_filter = ['status', 'kind', 'curriculum']
    readonly_fields = ['blueprint', 'report', 'question_ids', 'challenge', 'created_by', 'published_at']


@admin.register(QuestionReport)
class QuestionReportAdmin(admin.ModelAdmin):
    list_display = ['question', 'reason', 'status', 'created_at']
    list_filter = ['status', 'reason']
    raw_id_fields = ['question', 'profile']


@admin.register(ExamFeedback)
class ExamFeedbackAdmin(admin.ModelAdmin):
    list_display = ['exam', 'liked', 'feel', 'updated_at']
    list_filter = ['liked', 'feel']
    raw_id_fields = ['exam']


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    """Billboard slides on the home screen."""
    list_display = ['title', 'colour', 'starts_on', 'ends_on', 'curriculum', 'is_active']
    list_filter = ['is_active', 'colour']


@admin.register(ExamReminder)
class ExamReminderAdmin(admin.ModelAdmin):
    list_display = ['title', 'moment', 'profile', 'event_on', 'remind_on', 'emailed']
    list_filter = ['emailed', 'moment']
    raw_id_fields = ['profile', 'challenge']
