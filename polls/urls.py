from django.urls import path

from . import views

app_name = "polls"

urlpatterns = [
    path("", views.FeedView.as_view(), name="home"),
    path("populer/", views.FeedView.as_view(tab="popular"), name="popular"),
    path("kapananlar/", views.FeedView.as_view(tab="closed"), name="closed"),
    path("anket/yeni/", views.create_poll, name="create"),
    path("anket/<int:pk>/", views.PollDetailView.as_view(), name="detail"),
    path("anket/<int:pk>/oy/", views.vote, name="vote"),
    path("anket/<int:pk>/sil/", views.delete_poll, name="delete"),
    path("anket/<int:pk>/yorum/", views.add_comment, name="comment"),
    path("yorum/<int:pk>/sil/", views.delete_comment, name="delete_comment"),
]
