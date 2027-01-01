from django.urls import path

from . import manage_views, password_reset, views

app_name = 'web'

urlpatterns = [
    path('', views.landing, name='landing'),
    path('terms/', views.legal_page, {'name': 'terms'}, name='terms'),
    path('privacy/', views.legal_page, {'name': 'privacy'}, name='privacy'),
    path('signin/', views.signin, name='signin'),
    path('signup/', views.signup, name='signup'),
    path('signout/', views.signout, name='signout'),
    path('password/forgot/', password_reset.Forgot.as_view(), name='password_forgot'),
    path('password/sent/', password_reset.Sent.as_view(), name='password_sent'),
    path('password/new/<uidb64>/<token>/', password_reset.New.as_view(), name='password_new'),

    path('profiles/', views.profiles, name='profiles'),
    path('profiles/new/', views.profile_form, name='profile_new'),
    path('profiles/<int:profile_id>/edit/', views.profile_form, name='profile_edit'),
    path('profiles/<int:profile_id>/use/', views.use_profile, name='use_profile'),

    path('parents/', views.parents, name='parents'),
    path('parents/report/', views.parent_report, name='parent_report'),

    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/goal/', views.set_goal, name='set_goal'),

    path('learn/', views.learn, name='learn'),
    path('learn/syllabus/', views.set_syllabus, name='set_syllabus'),
    path('search/', views.search, name='search'),
    path('learn/topic/<int:topic_id>/', views.topic, name='topic'),
    path('learn/topic/<int:topic_id>/notes/', views.topic_notes, name='topic_notes'),
    path('learn/topic/<int:topic_id>/free/', views.free_topic, name='free_topic'),
    path('learn/level/<int:step_id>/', views.practice, name='practice'),

    path('exams/', views.exams, name='exams'),
    path('exams/new/', views.exam_new, name='exam_new'),
    path('exams/reminder/', views.exam_reminder, name='exam_reminder'),
    path('exams/redo/', views.exam_redo, name='exam_redo'),
    path('billboard/react/', views.billboard_react, name='billboard_react'),
    path('exams/challenge/<int:challenge_id>/', views.challenge_detail, name='challenge'),
    path('exams/challenge/<int:challenge_id>/practise/', views.challenge_practice, name='challenge_practice'),
    path('exams/<int:exam_id>/', views.exam, name='exam'),
    path('exams/<int:exam_id>/save/', views.exam_save, name='exam_save'),
    path('exams/<int:exam_id>/submit/', views.exam_submit, name='exam_submit'),

    path('compete/', views.compete, name='compete'),
    path('compete/challenge/<int:challenge_id>/start/', views.challenge_start, name='challenge_start'),
    path('compete/tournaments/', views.tournament_list, name='tournaments'),
    path('compete/tournaments/<int:tournament_id>/', views.tournament, name='tournament'),
    path('compete/tournaments/<int:tournament_id>/join/', views.tournament_join, name='tournament_join'),
    path('compete/tournaments/<int:tournament_id>/rounds/<int:number>/start/', views.tournament_round_start,
         name='tournament_round_start'),
    path('trophies/', views.trophies, name='trophies'),

    path('library/', views.library, name='library'),
    path('library/papers/', views.library, {'kind': 'papers'}, name='papers'),
    path('library/shelf/', views.shelf, name='shelf'),
    path('library/shelf/<int:book_id>/toggle/', views.toggle_shelf, name='toggle_shelf'),
    path('library/<str:kind>/<int:item_id>/', views.reader, name='reader'),
    path('library/<str:kind>/<int:item_id>/page/<int:number>/', views.book_page, name='book_page'),

    path('community/', views.community, name='community'),
    path('community/<int:question_id>/', views.question, name='question'),

    path('questions/<int:question_id>/like/', views.question_like, name='question_like'),
    path('questions/<int:question_id>/report/', views.question_report, name='question_report'),
    path('exams/<int:exam_id>/feedback/', views.exam_feedback, name='exam_feedback'),
    path('review/', views.review, name='review'),
    path('manage/', manage_views.dashboard, name='manage_dashboard'),
    path('manage/questions/', manage_views.questions_upload, name='manage_questions'),
    path('manage/questions/template/', manage_views.questions_template, name='manage_questions_template'),
    path('manage/exams/', manage_views.exams, name='manage_exams'),
    path('manage/exams/new/', manage_views.exam_new, name='manage_exam_new'),
    path('manage/exams/count/', manage_views.preview_count, name='manage_exam_count'),
    path('manage/exams/<int:plan_id>/', manage_views.exam, name='manage_exam'),
    path('manage/exams/<int:plan_id>/edit/', manage_views.exam_edit, name='manage_exam_edit'),
    path('manage/exams/<int:plan_id>/do/', manage_views.exam_action, name='manage_exam_action'),
    path('review/decide/', views.review_decide, name='review_decide'),
    path('review/level/', views.review_level, name='review_level'),

    path('account/', views.account, name='account'),
    path('settings/data-saver/', views.set_data_saver, name='set_data_saver'),
    path('plans/', views.plans, name='plans'),
    path('plans/verify/', views.plans_verify, name='plans_verify'),
]
