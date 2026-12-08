from django.urls import path

from . import views

app_name = "obj10_no_show"

urlpatterns = [
    # Manual tool (any logged-in user): enter the details of an appointment, get the risk. Nothing is stored.
    path("", views.index, name="index"),
    # Patient side
    path("book/", views.book, name="book"),
    path("mine/", views.mine, name="mine"),
    path("mine/<int:pk>/cancel/", views.cancel, name="cancel"),
    # Clinic side (doctor, secretary)
    path("agenda/", views.agenda, name="agenda"),
    path("appointment/<int:pk>/", views.appointment_detail, name="appointment"),
]
