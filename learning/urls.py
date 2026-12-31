from django.urls import path

from . import api

urlpatterns = [
    path('curricula/', api.curricula, name='learn-curricula'),
    path('topics/', api.topics, name='learn-topics'),
    path('topics/<int:topic_id>/', api.topic_detail, name='learn-topic'),
    path('steps/<int:step_id>/next/', api.next_question, name='learn-next'),
    path('questions/<int:question_id>/answer/', api.answer_question, name='learn-answer'),
    path('question-count/', api.question_count, name='learn-question-count'),
    path('offline/', api.offline_pack, name='learn-offline'),
    path('offline/sync/', api.offline_sync, name='learn-offline-sync'),
    path('stats/', api.stats, name='learn-stats'),
    path('free-topic/', api.free_topic, name='learn-free-topic'),
    path('exams/', api.exams, name='learn-exams'),
    path('exams/<int:exam_id>/', api.exam_detail, name='learn-exam'),
    path('exams/<int:exam_id>/answer/', api.exam_answer, name='learn-exam-answer'),
    path('exams/<int:exam_id>/submit/', api.exam_submit, name='learn-exam-submit'),
    path('challenges/current/', api.challenge_current, name='learn-challenge'),
    path('challenges/<int:challenge_id>/start/', api.challenge_start, name='learn-challenge-start'),
    path('challenges/<int:challenge_id>/leaderboard/', api.challenge_board, name='learn-challenge-board'),
    path('tournaments/', api.tournament_list, name='learn-tournaments'),
    path('tournaments/<int:tournament_id>/', api.tournament_detail, name='learn-tournament'),
    path('tournaments/<int:tournament_id>/join/', api.tournament_join, name='learn-tournament-join'),
    path('tournaments/<int:tournament_id>/rounds/<int:number>/start/', api.tournament_round_start,
         name='learn-tournament-round-start'),
    path('leaderboard/', api.leaderboard, name='learn-leaderboard'),
    path('trophies/', api.trophies, name='learn-trophies'),
]
