from django.urls import path, include
from . import views
from django.conf.urls.static import static
from django.conf import settings
urlpatterns = [
    
    path('', views.home, name='home'),
    path("signup/", views.signup, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile_view, name="profile"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("profile/", views.profile_view, name="profile"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("quizzes/", views.quiz_list, name="quiz_list"),
    path("quizzes/<int:pk>/", views.quiz_detail, name="quiz_detail"),
    path("quiz/create/", views.quiz_create, name="quiz_create"),
    path("quiz/<int:pk>/result/", views.quiz_result, name="quiz_result"),
    path("mock-interview/", views.mock_interview, name="mock_interview"),
    # path("mock-interview/<int:pk>/questions/", views.interview_questions_view, name="interview_questions"),  # if you have a separate view
    path("mock-interview/<int:pk>/answer/", views.mock_interview_answer, name="mock_interview_answer"),
    
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
