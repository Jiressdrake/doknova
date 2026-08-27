from django.urls import path

from . import views

app_name = "notifications"

urlpatterns = [
    path("", views.NotificationListView.as_view(), name="list"),
    path("menu/", views.NotificationDropdownView.as_view(), name="dropdown"),
    path("<int:pk>/lue/", views.NotificationMarkReadView.as_view(), name="mark_read"),
    path("tout-marquer-lu/", views.NotificationMarkAllReadView.as_view(), name="mark_all_read"),
]
