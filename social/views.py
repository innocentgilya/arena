from django.shortcuts import render, get_object_or_404, redirect
from social.models import ChatMessage, VoiceNote, Pdf, Document, AskQuestion, AnswerQuestion, Group, Friend
from userauths.models import Profile
from django.contrib.auth.decorators import login_required
from social.forms import AnswerQuestionForm, AskQuestionForm, CreateGroupForm

# views for chating and mesaging feature.# views for chating and mesaging feature.
# views for chating and mesaging feature.# views for chating and mesaging feature.


@login_required
def chat_view(request, profile_id=None, group_id=None):
    '''View to handle chat messages with voice notes, PDFs, and documents for individual and group chats.'''

    # Get sender's profile (current user)
    sender_profile = get_object_or_404(Profile, user=request.user)

    if profile_id:
        # Individual chat
        receiver_profile = get_object_or_404(Profile, id=profile_id)

        # Fetch all chat content (messages, voice notes, PDFs, documents)
        messages = ChatMessage.objects.filter(sender=sender_profile, receiver=receiver_profile) | \
                   ChatMessage.objects.filter(sender=receiver_profile, receiver=sender_profile)

        voice_notes = VoiceNote.objects.filter(sender=sender_profile, receiver=receiver_profile) | \
                      VoiceNote.objects.filter(sender=receiver_profile, receiver=sender_profile)

        pdfs = Pdf.objects.filter(sender=sender_profile, receiver=receiver_profile) | \
               Pdf.objects.filter(sender=receiver_profile, receiver=sender_profile)

        documents = Document.objects.filter(sender=sender_profile, receiver=receiver_profile) | \
                    Document.objects.filter(sender=receiver_profile, receiver=sender_profile)

        chat_history = sorted(
            list(messages) + list(voice_notes) + list(pdfs) + list(documents),
            key=lambda x: x.timestamp
        )

        context = {
            "chat_history": chat_history,
            "sender_profile": sender_profile,
            "receiver_profile": receiver_profile,
        }

    elif group_id:
        # Group chat
        group = get_object_or_404(Group, id=group_id)

        # Fetch all chat content (messages, voice notes, PDFs, documents) for the group
        messages = ChatMessage.objects.filter(group=group)
        voice_notes = VoiceNote.objects.filter(group=group)
        pdfs = Pdf.objects.filter(group=group)
        documents = Document.objects.filter(group=group)

        chat_history = sorted(
            list(messages) + list(voice_notes) + list(pdfs) + list(documents),
            key=lambda x: x.timestamp
        )

        context = {
            "chat_history": chat_history,
            "sender_profile": sender_profile,
            "group": group,
        }

    else:
        # Handle case when neither profile_id nor group_id is provided
        context = {
            "sender_profile": sender_profile,
            "chat_history": [],
        }

    return render(request, "social/chat.html", context)




###### views for socializationn, add new friends, add a group that pple can join etc ######
###### views for socializationn, add new friends, add a group that pple can join etc ######


@login_required
def all_questions_view(request, profile_id):
    """View all posted questions with reactions."""
    profile =  get_object_or_404(Profile, id=profile_id, user=request.user)
    questions = AskQuestion.objects.all()
    context = {
        "questions": questions,
        "profile": profile
        }
    return render(request, "social/questions_list.html", context)


@login_required
def post_question_view(request, profile_id):
    """Allows a user to post a new question."""
    profile = get_object_or_404(Profile, id=profile_id, user=request.user)

    if request.method == "POST":
        form = AskQuestionForm(request.POST, request.FILES)
        if form.is_valid():
            question = form.save(commit=False)
            question.inquirer = request.user.profile  # Ensure profile exists
            question.save()
            return redirect("all_questions_view")
    else:
        form = AskQuestionForm()

    context = {
        "form": form,
        "profile": profile
    }
    return render(request, "social/post_question.html", context)


@login_required
def answer_question_view(request, question_id, profile_id):
    """Allows a user to answer a posted question."""
    profile = get_object_or_404(Profile, id=profile_id, user=request.user)
    question = get_object_or_404(AnswerQuestion, id=question_id)
    
    if request.method == "POST":
        form = AnswerQuestionForm(request.POST)
        if form.is_valid():
            answer = form.save(commit=False)
            answer.responder = request.user.profile  # Ensure profile exists
            answer.question = question
            answer.save()
            return redirect("social/questions_list.html")
    else:
        form = AnswerQuestionForm()
    
    context = {
        "form": form,
        "question": question,
        "profile": profile
    }
    return render(request, "social/answer_question.html", context)



@login_required
def create_study_group_view(request, profile_id):
    """Allows a user to create a study group."""
    profile =  get_object_or_404(Profile, id=profile_id, user=request.user)
    if request.method == "POST":
        form = CreateGroupForm(request.POST)
        if form.is_valid():
            group = form.save(commit=False)
            group.created_by = request.user.profile
            group.save()
            group.members.add(request.user.profile)  # Add creator as a member
            return redirect("group_list")
    else:
        form = CreateGroupForm()
    return render(request, "social/create_group.html", {"form": form})



@login_required
def join_group_view(request, group_id, profile_id):
    """Allows a user to join a study group."""
    profile =  get_object_or_404(Profile, id=profile_id, user=request.user)
    group = get_object_or_404(Group, id=group_id)
    group.members.add(request.user.profile)
    return redirect("group_list")


@login_required
def send_friend_request_view(request, friend_id, profile_id):
    profile =  get_object_or_404(Profile, id=profile_id, user=request.user)
    """Allows a user to send a friend request."""
    friend = get_object_or_404(Profile, id=friend_id)
    if request.user.profile != friend:
        Friend.objects.create(user=request.user.profile, friend=friend)
    return redirect("friends_list")

