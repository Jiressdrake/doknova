from django.urls import path

from . import views

app_name = "messaging"

urlpatterns = [
    path("", views.ConversationListView.as_view(), name="conversation_list"),
    path("demarrer/", views.ConversationStartView.as_view(), name="conversation_start"),
    path("<uuid:pk>/", views.ConversationDetailView.as_view(), name="conversation_detail"),
]
