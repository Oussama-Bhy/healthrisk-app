from django.urls import path
from . import views
app_name = 'obj09_followup'
urlpatterns = [
    path('', views.index, name='index'),
    path('readmission-research/', views.readmission_research, name='readmission_research'),
    path('patient/<int:pk>/', views.patient_page, name='patient'),
    path('patient/<int:pk>/new/<str:disease>/', views.measurement, name='measurement'),
    path('patient/<int:pk>/consultation/<int:consultation_id>/', views.detail, name='detail'),
    path('patient/<int:pk>/consultation/<int:consultation_id>/simulate/', views.simulate, name='simulate'),
    path('patient/<int:pk>/reminder/', views.add_reminder, name='add_reminder'),
    path('patient/<int:pk>/reminder/<int:reminder_id>/complete/', views.complete_reminder, name='complete_reminder'),
]

