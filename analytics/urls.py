"""
URL patterns for the analytics app.
"""

from django.urls import path
from . import views

app_name = 'analytics'

urlpatterns = [
    path('', views.risk_dashboard, name='dashboard'),
    path('predict/<int:project_pk>/', views.predict_project, name='predict_project'),
    path('predict-all/', views.predict_all_projects, name='predict_all'),
]
