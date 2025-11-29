# interview/urls.py
from django.urls import path
from . import views

app_name = "interview"

urlpatterns = [
    path("start/", views.start_session, name="start_session"),
    path("session/<int:session_id>/", views.session_page, name="session_page"),
    path("session/<int:session_id>/submit/", views.submit_answer_ajax, name="submit_answer_ajax"),
    path("session/<int:session_id>/report/", views.view_report, name="view_report"),
]
