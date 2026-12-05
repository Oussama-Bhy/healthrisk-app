from django.urls import path

from . import views

urlpatterns = [
    path("predict/<str:disease>/", views.predict_form, name="predict_form"),
    path("api/predict/<str:disease>/", views.predict_api, name="predict_api"),
]
