# interview/views.py
import json
import traceback
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponseBadRequest
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.conf import settings
from django.utils import timezone

from .models import InterviewSession, InterviewQuestion, UserAnswer
from .forms import ResumeUploadForm  # create a simple form with file + role + difficulty

# utils_chains contains parse_resume_basic, generate_questions_with_llm, embed_text_list, score_answer_embedding
from .utils_chains import parse_resume_basic, generate_questions_with_llm, embed_text_list, score_answer_embedding


@login_required
def start_session(request):
    """
    Page to upload resume and create a new InterviewSession.
    On POST: parse resume, generate questions via LLM (or placeholder), store questions and redirect to session page.
    """
    if request.method == "POST":
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            role = form.cleaned_data.get("role", "")
            difficulty = form.cleaned_data.get("difficulty", "medium")
            resume_file = form.cleaned_data.get("resume_file")

            # create session record
            session = InterviewSession.objects.create(
                user=request.user,
                resume_file=resume_file,
                role=role,
                difficulty=difficulty,
                status="created"
            )

            # parse resume synchronously (simple parser)
            try:
                resume_path = session.resume_file.path
            except Exception:
                # file may be in memory, save manually
                resume_path = None

            try:
                parsed = {}
                if resume_path:
                    parsed = parse_resume_basic(resume_path)
                else:
                    # attempt to read uploaded file from InMemoryUploadedFile (fallback)
                    tmp_file = request.FILES.get("resume_file")
                    if tmp_file:
                        temp_path = "/tmp/" + tmp_file.name
                        with open(temp_path, "wb") as fh:
                            for chunk in tmp_file.chunks():
                                fh.write(chunk)
                        parsed = parse_resume_basic(temp_path)
                        # optional: remove temp_path

                # store parsed summary in session
                session.resume_summary = parsed
                session.save()

            except Exception as e:
                # parsing failed - keep going but note in session
                session.notes = f"Resume parsing failed: {str(e)}"
                session.save()

            # generate questions using LLM chain (this may call HF/Local LLM)
            try:
                # Create or import a LangChain LLM wrapper in utils_chains and pass it here.
                # For now utils_chains.generate_questions_with_llm expects an llm object; if your utils wraps LLM inside it,
                # you may instead call a function that handles creation. Adjust accordingly.
                from langchain.llms import OpenAI  # placeholder - change to your LLM
                # If using OpenAI: llm = OpenAI(openai_api_key=settings.OPENAI_API_KEY)
                # If using HF: build an appropriate LLM wrapper
                # For safety, check if user configured LLM in settings
                llm = None
                if hasattr(settings, "LLM_CHAIN_INSTANCE") and settings.LLM_CHAIN_INSTANCE:
                    llm = settings.LLM_CHAIN_INSTANCE
                else:
                    # fallback: do not call external LLM here; mark session and redirect
                    llm = None

                if llm is None:
                    # you must configure an llm. For now just redirect to session page with info
                    session.notes = (session.notes or "") + "\nLLM not configured - questions not generated."
                    session.save()
                    return redirect("interview:session_page", session.pk)

                num_questions = 8
                raw_questions = generate_questions_with_llm(llm, session.resume_summary or {}, role=role, num_questions=num_questions)

                # Create InterviewQuestion objects
                for idx, q in enumerate(raw_questions, start=1):
                    q_text = q.get("q") or q.get("question") or ""
                    q_type = q.get("type", "TECH").upper()
                    model_answer = q.get("model_answer", "")
                    keywords = q.get("keywords", []) or []
                    # optionally compute model_answer embedding and store (heavy)
                    # emb = embed_text_list([model_answer])[0] if model_answer else None

                    InterviewQuestion.objects.create(
                        session=session,
                        seq_no=idx,
                        text=q_text,
                        q_type=q_type if q_type in ("HR", "TECH", "BEHAV") else "TECH",
                        model_answer=model_answer,
                        keywords=keywords,
                        # model_embedding=emb
                    )

                session.status = "in_progress"
                session.started_at = timezone.now()
                session.save()

            except Exception as e:
                # Log and show message; continue to session page
                session.notes = (session.notes or "") + f"\nQuestion generation failed: {str(e)}"
                session.save()
                print("Question generation error:", traceback.format_exc())

            return redirect("interview:session_page", session.pk)

        else:
            return render(request, "interview/start_session.html", {"form": form, "error": "Invalid form data."})
    else:
        form = ResumeUploadForm()
        return render(request, "interview/start_session.html", {"form": form})


@login_required
def session_page(request, session_id):
    """
    Main chat-like page for the interview session.
    Shows current question (by seq_no) and history.
    """
    session = get_object_or_404(InterviewSession, pk=session_id, user=request.user)

    # get all questions and answers; show progress
    questions = session.questions.prefetch_related("answers").all()
    total = questions.count()
    # find first unanswered question
    next_q = None
    answered_q_ids = set()
    for q in questions:
        if q.answers.exists():
            answered_q_ids.add(q.pk)
    for q in questions:
        if q.pk not in answered_q_ids:
            next_q = q
            break

    # if all answered, session finished
    if next_q is None and total > 0:
        # optionally compute final score
        # aggregate scores from UserAnswer
        answers = UserAnswer.objects.filter(question__session=session)
        if answers.exists():
            avg = answers.aggregate(models.Avg("score"))["score__avg"] or 0.0
            session.final_score = avg
            session.status = "finished"
            session.finished_at = timezone.now()
            session.save()

    context = {
        "session": session,
        "questions": questions,
        "next_question": next_q,
        "total_questions": total,
    }
    return render(request, "interview/session_page.html", context)


@login_required
def submit_answer_ajax(request, session_id):
    """
    AJAX endpoint that receives user's answer for a question, scores it,
    saves UserAnswer and returns JSON: {score, feedback, matched_keywords, next_question_id}
    """
    if request.method != "POST":
        return HttpResponseBadRequest("POST required")

    session = get_object_or_404(InterviewSession, pk=session_id, user=request.user)
    payload = request.POST
    q_id = payload.get("question_id")
    answer_text = payload.get("answer_text", "").strip()

    if not q_id or answer_text == "":
        return JsonResponse({"error": "Missing question_id or answer_text"}, status=400)

    try:
        question = session.questions.get(pk=int(q_id))
    except InterviewQuestion.DoesNotExist:
        return JsonResponse({"error": "Question not found"}, status=404)

    # store answer
    ua = UserAnswer.objects.create(
        question=question,
        answer_text=answer_text
    )

    # scoring: try fast embedding-based scoring
    try:
        model_ans = question.model_answer or ""
        keywords = question.keywords or []
        score_data = score_answer_embedding(answer_text, model_ans, keywords=keywords)
        ua.score = float(score_data.get("score", 0.0))
        ua.feedback_text = "Similarity: {:.2f}. Matched: {}.".format(score_data.get("similarity", 0.0), ",".join(score_data.get("matched_keywords", [])))
        ua.answer_embedding = score_data.get("similarity")  # optional: store embedding separately if you have it
        ua.save()

    except Exception as e:
        ua.feedback_text = "Scoring failed: " + str(e)
        ua.save()
        score_data = {"score": 0, "similarity": 0.0, "matched_keywords": []}

    # find next question
    questions = session.questions.all().order_by("seq_no")
    answered_ids = set(session.questions.filter(answers__isnull=False).values_list("pk", flat=True))
    next_q = None
    for q in questions:
        if q.pk not in answered_ids:
            next_q = q
            break

    # If no next, mark finished and compute final score
    next_q_id = next_q.pk if next_q else None
    if not next_q:
        # compute final score
        answers = UserAnswer.objects.filter(question__session=session)
        avg = answers.aggregate(models.Avg("score"))["score__avg"] or 0.0
        session.final_score = avg
        session.status = "finished"
        session.finished_at = timezone.now()
        session.save()

    return JsonResponse({
        "score": ua.score or 0,
        "feedback": ua.feedback_text,
        "matched_keywords": score_data.get("matched_keywords", []),
        "next_question_id": next_q_id
    })


@login_required
def view_report(request, session_id):
    """
    Final report page showing questions, user's answers, model answers, score and suggestions.
    """
    session = get_object_or_404(InterviewSession, pk=session_id, user=request.user)
    questions = session.questions.prefetch_related("answers").all()
    answers = {a.question_id: a for a in UserAnswer.objects.filter(question__session=session)}

    context = {
        "session": session,
        "questions": questions,
        "answers": answers,
    }
    return render(request, "interview/report.html", context)
