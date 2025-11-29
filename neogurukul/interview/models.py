# interview/models.py
from django.conf import settings
from django.db import models
from django.utils import timezone

class InterviewSession(models.Model):
    STATUS_CHOICES = [
        ("created", "Created"),
        ("in_progress", "In Progress"),
        ("finished", "Finished"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    resume_file = models.FileField(upload_to="resumes/", blank=True, null=True)
    resume_summary = models.JSONField(blank=True, null=True)  # parsed resume summary
    role = models.CharField(max_length=150, blank=True)       # e.g., "Data Scientist"
    difficulty = models.CharField(max_length=50, default="medium")
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(blank=True, null=True)
    finished_at = models.DateTimeField(blank=True, null=True)
    final_score = models.FloatField(blank=True, null=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="created")
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"InterviewSession({self.pk}) - {self.user.username} - {self.role}"

class InterviewQuestion(models.Model):
    QTYPE_CHOICES = [
        ("HR", "HR"),
        ("TECH", "Technical"),
        ("BEHAV", "Behavioral"),
    ]
    session = models.ForeignKey(InterviewSession, on_delete=models.CASCADE, related_name="questions")
    seq_no = models.PositiveIntegerField(default=0)
    text = models.TextField()
    q_type = models.CharField(max_length=10, choices=QTYPE_CHOICES, default="TECH")
    model_answer = models.TextField(blank=True)    # short model answer
    keywords = models.JSONField(blank=True, null=True)  # list of expected keywords
    model_embedding = models.JSONField(blank=True, null=True)  # optional embedding vector
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["seq_no"]

    def __str__(self):
        return f"Q{self.seq_no}: {self.text[:70]}..."

class UserAnswer(models.Model):
    question = models.ForeignKey(InterviewQuestion, on_delete=models.CASCADE, related_name="answers")
    answer_text = models.TextField(blank=True)
    transcription_file = models.FileField(upload_to="interview_transcripts/", blank=True, null=True)
    answer_embedding = models.JSONField(blank=True, null=True)
    score = models.FloatField(blank=True, null=True)
    feedback_text = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Answer for Q{self.question.seq_no} (Session {self.question.session.pk})"

class InterviewFeedback(models.Model):
    session = models.OneToOneField(InterviewSession, on_delete=models.CASCADE, related_name="feedback")
    strengths = models.TextField(blank=True)
    weaknesses = models.TextField(blank=True)
    suggestions = models.TextField(blank=True)
    generated_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feedback for Session {self.session.pk}"
