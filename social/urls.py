from django.urls import path
from social import views

app_name = 'social'
urlpatterns = [
    
    path('chat/<int:profile_id>/', views.chat_view, name='chat_view'),

    path('questions/', views.all_questions_view, name='all_questions_view'),

    path('questions/post/', views.post_question_view, name='post_question_view'),

    path('questions/<int:question_id>/answer/<int:profile_id>/', views.answer_question_view, name='answer_question_view'),

    path('groups/create/<int:profile_id>/', views.create_study_group_view, name='create_study_group_view'),
    
    path('groups/join/<int:group_id>/<int:profile_id>/', views.join_group_view, name='join_group_view'),
    
    path('friends/request/<int:friend_id>/<int:profile_id>/', views.send_friend_request_view, name='send_friend_request_view'),


]
