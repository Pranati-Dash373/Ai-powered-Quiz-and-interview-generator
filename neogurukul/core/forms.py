# accounts/forms.py
from django import forms
from .models import Profile

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["avatar", "role", "bio"]
        widgets = {
            "bio": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Tell us about your goals, interests, and study focus...",
                "class": "w-full px-4 py-3 rounded-lg border border-gray-300 focus:outline-none focus:ring-2 focus:ring-yellow-400"
            }),
            "role": forms.Select(attrs={
                "class": "w-full px-4 py-3 rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-yellow-400"
            }),
        }
# core/forms.py
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

class SignUpForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        label="Email",
        widget=forms.EmailInput(attrs={
            "class": "w-full rounded-lg border border-gray-300 focus:border-accent focus:ring-2 focus:ring-accent/40 "
                     "bg-white/70 px-4 py-3 placeholder-gray-400",
            "placeholder": "you@example.com",
            "autocomplete": "email",
        }),
    )
    first_name = forms.CharField(
        required=False,
        max_length=30,
        label="First name",
        widget=forms.TextInput(attrs={
            "class": "w-full rounded-lg border border-gray-300 focus:border-accent focus:ring-2 focus:ring-accent/40 "
                     "bg-white/70 px-4 py-3 placeholder-gray-400",
            "placeholder": "First name (optional)",
            "autocomplete": "given-name",
        }),
    )
    last_name = forms.CharField(
        required=False,
        max_length=30,
        label="Last name",
        widget=forms.TextInput(attrs={
            "class": "w-full rounded-lg border border-gray-300 focus:border-accent focus:ring-2 focus:ring-accent/40 "
                     "bg-white/70 px-4 py-3 placeholder-gray-400",
            "placeholder": "Last name (optional)",
            "autocomplete": "family-name",
        }),
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Tailwind classes + placeholders for inherited fields
        self.fields["username"].label = "Username"
        self.fields["username"].widget.attrs.update({
            "class": "w-full rounded-lg border border-gray-300 focus:border-accent focus:ring-2 focus:ring-accent/40 "
                     "bg-white/70 px-4 py-3 placeholder-gray-400",
            "placeholder": "Choose a username",
            "autocomplete": "username",
        })

        self.fields["password1"].label = "Password"
        self.fields["password1"].widget.attrs.update({
            "class": "w-full rounded-lg border border-gray-300 focus:border-accent focus:ring-2 focus:ring-accent/40 "
                     "bg-white/70 px-4 py-3 placeholder-gray-400",
            "placeholder": "Create a strong password",
            "autocomplete": "new-password",
        })

        self.fields["password2"].label = "Confirm password"
        self.fields["password2"].widget.attrs.update({
            "class": "w-full rounded-lg border border-gray-300 focus:border-accent focus:ring-2 focus:ring-accent/40 "
                     "bg-white/70 px-4 py-3 placeholder-gray-400",
            "placeholder": "Re-enter your password",
            "autocomplete": "new-password",
        })

        # Optional: style help texts
        for name, field in self.fields.items():
            if field.help_text:
                field.help_text = f'<span class="text-sm text-muted">{field.help_text}</span>'

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data.get("email")
        user.first_name = self.cleaned_data.get("first_name", "")
        user.last_name = self.cleaned_data.get("last_name", "")
        if commit:
            user.save()
        return user
    

class QuizUploadForm(forms.Form):
    title = forms.CharField(max_length=200, widget=forms.TextInput(attrs={"class":"w-full px-4 py-2 rounded"}))
    description = forms.CharField(required=False, widget=forms.Textarea(attrs={"class":"w-full px-4 py-2 rounded","rows":3}))
    source_file = forms.FileField(help_text="PDF, DOCX or TXT", widget=forms.ClearableFileInput(attrs={"class":"w-full"}))
    num_questions = forms.IntegerField(min_value=1, max_value=50, initial=10, widget=forms.NumberInput(attrs={"class":"w-24 px-2"}))

    def clean_source_file(self):
        f = self.cleaned_data["source_file"]
        allowed = ["application/pdf", "text/plain", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]
        # fallback check by name
        if f.content_type not in allowed and not any(f.name.lower().endswith(ext) for ext in (".pdf", ".txt", ".docx")):
            raise forms.ValidationError("Only PDF, DOCX or TXT allowed.")
        if f.size > 10 * 1024 * 1024:
            raise forms.ValidationError("File too large (max 10MB).")
        return f

from .models import MockInterview

class ResumeUploadForm(forms.ModelForm):
    class Meta:
        model = MockInterview
        fields = ["resume"]        