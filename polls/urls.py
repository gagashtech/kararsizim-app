from django.urls import path

from . import views

app_name = "polls"

urlpatterns = [
    path("", views.FeedView.as_view(), name="home"),
    path("anket/yeni/", views.create_poll, name="create"),
    path("anket/<int:pk>/", views.PollDetailView.as_view(), name="detail"),
    path("anket/<int:pk>/oy/", views.vote, name="vote"),
    path("anket/<int:pk>/sil/", views.delete_poll, name="delete"),
]
