"""
URL patterns for the activity app (logs + milestones).
"""

from django.urls import path
from . import views

app_name = 'activity'

urlpatterns = [
    path('feed/', views.activity_feed, name='feed'),
    # Milestones
    path('milestones/add/<int:project_pk>/', views.milestone_add, name='milestone_add'),
    path('milestones/<int:pk>/edit/', views.milestone_edit, name='milestone_edit'),
    path('milestones/<int:pk>/complete/', views.milestone_complete, name='milestone_complete'),
    path('milestones/<int:pk>/delete/', views.milestone_delete, name='milestone_delete'),
]
