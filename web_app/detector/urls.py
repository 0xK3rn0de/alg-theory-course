"""Маршруты приложения detector."""
from django.urls import path

from . import views

urlpatterns = [
    # Веб-страницы
    path("", views.index_page, name="index"),
    path("compare/", views.compare_page, name="compare_page"),
    path("search/", views.search_page, name="search_page"),
    path("benchmark/", views.benchmark_page, name="benchmark_page"),
    path("logs/", views.logs_page, name="logs_page"),
    # API
    path("api/documents/", views.documents_api, name="documents"),
    path("api/documents/<int:doc_id>/", views.document_detail_api, name="document_detail"),
    path("api/compare/", views.compare_api, name="compare"),
    path("api/search/", views.search_api, name="search"),
    path("api/benchmark/", views.benchmark_api, name="benchmark"),
    path("api/experiments/", views.experiments_api, name="experiments"),
    path("api/experiments/<int:exp_id>/", views.experiment_detail_api, name="experiment_detail"),
    path("api/comparisons/", views.comparisons_api, name="comparisons"),
    path("api/logs/", views.logs_api, name="logs"),
]
