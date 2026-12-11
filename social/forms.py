from django import forms
from .models import AskQuestion, AnswerQuestion, Group

class AskQuestionForm(forms.ModelForm):
    """Form to post a question."""
    class Meta:
        model = AskQuestion
        fields = ["subject", "topic", "question_text", "diagram", "explanation"]

class AnswerQuestionForm(forms.ModelForm):
    """Form to answer a question."""
    class Meta:
        model = AnswerQuestion
        fields = ["answer_text", "explanation"]

class CreateGroupForm(forms.ModelForm):
    """Form to create a study group."""
    class Meta:
        model = Group
        fields = ["name", "description"]
