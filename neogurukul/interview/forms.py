# interview/forms.py
from django import forms

class ResumeUploadForm(forms.Form):
    role = forms.CharField(required=False, max_length=150)
    difficulty = forms.ChoiceField(choices=[("easy","Easy"),("medium","Medium"),("hard","Hard")], initial="medium")
    resume_file = forms.FileField(required=True)
