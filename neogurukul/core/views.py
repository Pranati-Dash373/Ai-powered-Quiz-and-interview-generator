from django.shortcuts import render,redirect
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from .forms import SignUpForm
from .models import Quiz, Question, Option, UserQuizResult
# Create your views here.
def home(request):
    return render(request, 'base.html')


# def signup(request):
#     if request.method == "POST":
#         form = SignUpForm(request.POST)
#         if form.is_valid():
#             user = form.save()  # This only creates User
#             login(request, user)  # Optional: log the user in immediately
#             return redirect("login")  # Redirect to profile or homepage
#     else:
#         form = SignUpForm()
#     return render(request, "registration/signup.html", {"form": form})

from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login

# def signup(request):
#     if request.method == "POST":
#         form = UserCreationForm(request.POST)
#         if form.is_valid():
#             user = form.save()
#             login(request, user)
#             return redirect("home")  # 👈 change this to your homepage url name
#     else:
#         form = UserCreationForm()
    
#     return render(request, "registration/signup.html", {"form": form})
def signup(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("home")  # make sure you have "home" URL
    else:
        form = UserCreationForm()
    return render(request, "registration/signup.html", {"form": form})

def login_view(request):
    if request.method == "POST":
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect("home")
    else:
        form = AuthenticationForm()
    return render(request, "login.html", {"form": form})

def logout_view(request):
    logout(request)
    return redirect("login_view")

@login_required
def profile_view(request):
    return render(request, "profile.html")



# accounts/views.py
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from .forms import ProfileForm

@login_required
def dashboard(request):
    profile = request.user.profile
    # any quick stats you want to show
    context = {
        "profile": profile,
        "stats": {
            "quizzes_taken": profile.quizzes_taken,
            "quizzes_created": profile.quizzes_created,
            "points": profile.points,
        }
    }
    return render(request, "dashboard.html", context)

@login_required
def profile_view(request):
    return render(request, "profile.html", {"profile": request.user.profile})

@login_required
def profile_edit(request):
    profile = request.user.profile
    if request.method == "POST":
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            return redirect("dashboard")
    else:
        form = ProfileForm(instance=profile)
    return render(request, "profile_edit.html", {"form": form})

from django.shortcuts import render, get_object_or_404
from .models import Quiz

def quiz_list(request):
    quizzes = Quiz.objects.all()
    return render(request, "quiz_list.html", {"quizzes": quizzes})

def quiz_detail(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk)
    return render(request, "quiz_detail.html", {"quiz": quiz})


# core/views.py
import os, json
from tempfile import NamedTemporaryFile
from django.conf import settings
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .forms import QuizUploadForm
from .models import Quiz, Question, Option
from .utils import extract_text_from_file, extract_json_from_response



import google.generativeai as genai
genai.configure(api_key=settings.GEMINI_API_KEY)

SYSTEM_PROMPT = """
You are an assistant that converts study notes into high-quality multiple-choice questions.
Output only valid JSON: an array of objects with keys:
- question (string)
- options (array of 4 strings)
- answer (index 0-3)
- explanation (string)

Example:
[{"question":"...", "options":["A","B","C","D"], "answer":1, "explanation":"..."}]
"""

def generate_quiz_from_material(material_text, num_questions=5):
    model = genai.GenerativeModel("gemini-2.5-flash")

    prompt = f"""
    You are an assistant that generates multiple-choice quizzes. 
    Create {num_questions} MCQs from the study material below. 

    ⚠️ IMPORTANT: Respond ONLY in **valid JSON** with this format (no extra text):

    [
      {{
        "question": "string",
        "options": ["opt1", "opt2", "opt3", "opt4"],
        "answer": 0,
        "explanation": "string"
      }}
    ]

    Study material:
    {material_text}
    """

    response = model.generate_content(prompt)

    # Handle Gemini output safely
    raw_output = ""
    if response.text:
        raw_output = response.text.strip()
    elif response.candidates:
        try:
            raw_output = response.candidates[0].content.parts[0].text.strip()
        except Exception:
            raw_output = ""

    # If still empty → raise error
    if not raw_output:
        raise ValueError("Gemini returned empty response. Check your API key or quota.")

    return raw_output


        

@login_required
def quiz_create(request):
    if request.method == "POST":
        form = QuizUploadForm(request.POST, request.FILES)
        if form.is_valid():
            f = form.cleaned_data["source_file"]
            num = form.cleaned_data["num_questions"]
            title = form.cleaned_data["title"]
            description = form.cleaned_data["description"]

            # save uploaded file temporarily
            with NamedTemporaryFile(delete=False, suffix=os.path.splitext(f.name)[1]) as tmp:
                for chunk in f.chunks():
                    tmp.write(chunk)
                tmp_path = tmp.name

            try:
                text = extract_text_from_file(tmp_path)

                # send to Gemini
                assistant_text = generate_quiz_from_material(text, num)
                print("DEBUG RAW OUTPUT >>>", repr(assistant_text)[:500]) 

                # parse JSON safely
                # items = json.loads(assistant_text)
                import re
                try:
                    items = json.loads(assistant_text)
                except json.JSONDecodeError:
    # Try to extract JSON array from messy output
                    match = re.search(r"\[.*\]", assistant_text, re.S)
                    if match:
                        items = json.loads(match.group(0))
                    else:
                        raise ValueError("Gemini output not valid JSON:\n" + assistant_text[:500])

                # validate structure
                cleaned = []
                for it in items:
                    q = it.get("question", "").strip()
                    opts = it.get("options", [])
                    ans = it.get("answer")
                    explanation = it.get("explanation", "").strip()

                    if q and isinstance(opts, list) and len(opts) == 4 and isinstance(ans, int) and 0 <= ans < 4:
                        cleaned.append({"question": q, "options": [o.strip() for o in opts], "answer": ans, "explanation": explanation})

                if not cleaned:
                    raise ValueError("Gemini returned no valid questions.")

                # save to DB
                quiz = Quiz.objects.create(title=title, description=description, created_by=request.user)
                for it in cleaned:
                    qobj = Question.objects.create(quiz=quiz, text=it["question"])
                    for idx, opt_text in enumerate(it["options"]):
                        Option.objects.create(question=qobj, text=opt_text, is_correct=(idx == it["answer"]))

                return redirect("quiz_detail", pk=quiz.pk)

            except Exception as e:
                return render(request, "quiz_create.html", {"form": form, "error": str(e)})
            finally:
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
    else:
        form = QuizUploadForm()

    return render(request, "quiz_create.html", {"form": form})


@login_required
def quiz_take(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk)
    questions = quiz.questions.prefetch_related("options").all()
    if not questions:
        return render(request, "quiz/quiz_take.html", {"quiz": quiz, "error": "No questions found for this quiz."})
    return render(request, "quiz/quiz_take.html", {"quiz": quiz, "questions": questions})


@login_required
def quiz_result(request, pk):
    if request.method != "POST":
        return redirect("quiz_take", pk=pk)

    quiz = get_object_or_404(Quiz, pk=pk)
    questions = quiz.questions.prefetch_related("options").all()

    total = questions.count() or 0
    correct_count = 0
    details = []

    for q in questions:
        key = f"question_{q.id}"  # match template input name
        selected_id = request.POST.get(key)
        selected = None
        if selected_id:
            try:
                selected = q.options.get(pk=int(selected_id))
            except Option.DoesNotExist:
                selected = None

        correct_opt = q.options.filter(is_correct=True).first()
        is_correct = selected is not None and correct_opt is not None and selected.pk == correct_opt.pk
        if is_correct:
            correct_count += 1

        details.append({
            "question": q,
            "selected": selected,
            "correct": correct_opt,
            "is_correct": is_correct,
        })

    score_percent = int((correct_count / total) * 100) if total else 0

    # Save result
    result = UserQuizResult.objects.create(
        user=request.user,
        quiz=quiz,
        score=score_percent
    )

    return render(request, "quiz_result.html", {
        "quiz": quiz,
        "score": score_percent,
        "correct": correct_count,
        "total": total,
        "details": details,
        "result": result,
    })


import os
import google.generativeai as genai
from django.conf import settings
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .forms import ResumeUploadForm
from .models import MockInterview
from PyPDF2 import PdfReader
from docx import Document

# Configure Gemini API
genai.configure(api_key=settings.GEMINI_API_KEY)

def extract_text_from_resume(file):
    """Extract text content from PDF or DOCX resumes."""
    text = ""
    filename = file.name.lower()

    if filename.endswith(".pdf"):
        reader = PdfReader(file)
        for page in reader.pages:
            text += page.extract_text() or ""

    elif filename.endswith(".docx"):
        doc = Document(file)
        for para in doc.paragraphs:
            text += para.text + "\n"

    else:
        text = file.read().decode("utf-8", errors="ignore")

    return text.strip()


@login_required
def mock_interview(request):
    if request.method == "POST":
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            resume_file = form.cleaned_data["resume"]
            resume_text = extract_text_from_resume(resume_file)

            if not resume_text:
                return render(request, "upload_resume.html", {
                    "form": form,
                    "error": "Could not extract readable text from the uploaded resume."
                })

            try:
                model = genai.GenerativeModel("gemini-2.5-flash")

                prompt = f"""
                You are an AI interviewer.
                Generate 5 personalized technical interview questions based on the following resume:

                {resume_text}
                """

                response = model.generate_content(prompt)
                questions_text = response.text.strip()
                questions = [q.strip() for q in questions_text.split("\n") if q.strip()]

                interview = MockInterview.objects.create(
                    user=request.user,
                    resume=resume_file,
                    generated_questions=questions
                )

                return render(request, "interview_questions.html", {"interview": interview})

            except Exception as e:
                return render(request, "upload_resume.html", {
                    "form": form,
                    "error": f"Error generating questions: {str(e)}"
                })

    else:
        form = ResumeUploadForm()

    return render(request, "upload_resume.html", {"form": form})


from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import MockInterview
# import google.generativeai as genai  # only if you later want feedback

import json
from django.shortcuts import render, get_object_or_404
# ...other imports...

def interview_questions_view(request, pk):
    interview = get_object_or_404(MockInterview, pk=pk, user=request.user)
    questions = interview.generated_questions or []
    # Build a simple list of answer strings (in the same order)
    answers = [item.get("answer", "") for item in (interview.responses or [])]
    return render(request, "interview_questions.html", {
        "interview": interview,
        "questions": questions,
        "responses_json": json.dumps(answers),
    })



@login_required
def mock_interview_answer(request, pk):
    interview = get_object_or_404(MockInterview, pk=pk, user=request.user)

    if request.method != "POST":
        # If someone hits this URL without submitting the form, send back to questions page
        return redirect("interview_questions", pk=interview.pk)

    questions = interview.generated_questions or []
    responses = []

    for idx, q in enumerate(questions):
        answer = request.POST.get(f"answer_{idx}", "").strip()
        responses.append({
            "question": q,
            "answer": answer,
        })

    # Save answers to DB
    interview.responses = responses
    interview.save()

    # (Optional) Later: call Gemini here to generate detailed feedback using questions + answers

    return render(request, "mock_interview_result.html", {
        "interview": interview,
        "responses": responses,
        # "feedback": feedback_text,  # when you add AI feedback
    })
