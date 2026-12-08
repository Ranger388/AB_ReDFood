from django.urls import path

from . import views

urlpatterns = [
    path("healthz", views.healthz, name="healthz"),
    path("auth/register", views.register, name="register"),
    path("auth/login", views.login, name="login"),
    path("auth/refresh", views.refresh, name="refresh"),
    path("profile", views.profile, name="profile"),
    path("profile/constraints", views.constraints, name="constraints"),
    path(
        "profile/constraints/<int:constraint_id>",
        views.constraint_detail,
        name="constraint-detail",
    ),
    path("chat/stream", views.chat_stream, name="chat-stream"),
    path("recommend", views.recommend, name="recommend"),
    path("sessions", views.sessions, name="sessions"),
    path(
        "sessions/<uuid:session_id>",
        views.session_detail,
        name="session-detail",
    ),
    path("feedback", views.feedback, name="feedback"),
    path("recipes/<int:recipe_id>", views.recipe_detail, name="recipe-detail"),
    path(
        "restaurants/<int:restaurant_id>",
        views.restaurant_detail,
        name="restaurant-detail",
    ),
    path(
        "restaurants/<int:restaurant_id>/visit-records",
        views.restaurant_visit_records,
        name="restaurant-visit-records",
    ),
    path(
        "restaurants/<int:restaurant_id>/status",
        views.restaurant_status,
        name="restaurant-status",
    ),
    path("content/links", views.content_links, name="content-links"),
    path("geo/poi", views.geo_poi, name="geo-poi"),
    path("geo/route", views.geo_route, name="geo-route"),
    path("metrics/summary", views.metrics_summary, name="metrics-summary"),
]
