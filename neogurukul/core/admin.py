# core/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import Profile

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "role",
        "points",
        "quizzes_taken",
        "quizzes_created",
        "avatar_preview",
    )
    list_filter = ("role",)
    search_fields = ("user__username", "user__email")

    def avatar_preview(self, obj):
        if obj.avatar:
            return format_html('<img src="{}" style="width:48px;height:48px;object-fit:cover;border-radius:6px;">', obj.avatar.url)
        return "-"
    avatar_preview.short_description = "Avatar"


from .models import Quiz, Question,Option, UserQuizResult

class QuestionInline(admin.TabularInline):
    model = Question
    extra = 2  # show 2 empty fields by default

@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "created_by", "created_at")
    inlines = [QuestionInline]

admin.site.register(Option)
admin.site.register(UserQuizResult)    