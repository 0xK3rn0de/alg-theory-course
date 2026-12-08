"""Web-страницы и API-эндпоинты."""
import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import ActionLog, ComparisonResult, Document, ExperimentResult
from .serializers import (ActionLogSerializer, BenchmarkSerializer, CompareSerializer,
                          ComparisonResultSerializer, DocumentSerializer,
                          DocumentUploadSerializer, ExperimentResultSerializer,
                          SearchSerializer)
from . import services


# ---------- Веб-страницы ----------

def index_page(request):
    """Главная: список документов и навигация."""
    documents = Document.objects.all()
    return render(request, "detector/index.html", {"documents": documents})


def compare_page(request):
    """Антиплагиат-инспектор."""
    documents = Document.objects.all()
    return render(request, "detector/compare.html", {"documents": documents})


def search_page(request):
    """Поиск дубликатов по базе."""
    documents = Document.objects.all()
    return render(request, "detector/search.html", {"documents": documents})


def benchmark_page(request):
    """Лаборатория экспериментов."""
    experiments = ExperimentResult.objects.order_by("-created_at")[:20]
    return render(request, "detector/benchmark.html", {"experiments": experiments})


def logs_page(request):
    """Журнал действий."""
    logs = ActionLog.objects.all()[:200]
    return render(request, "detector/logs.html", {"logs": logs})


# ---------- API ----------

@api_view(["GET", "POST"])
def documents_api(request):
    """GET: список документов; POST: загрузка нового (текст или файл)."""
    if request.method == "GET":
        return Response(DocumentSerializer(Document.objects.all(), many=True).data)
    serializer = DocumentUploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    params = services.get_params({"k": data.get("k"), "by_chars": data.get("by_chars")})
    doc = Document.objects.create(title=data["title"], content=data["content"])
    services.index_document(doc, params)
    services.log_action(
        "document_upload",
        f"Загружен документ #{doc.id} «{doc.title}» (k={params['k']}, длина={len(doc.content)} симв.)",
    )
    return Response(DocumentSerializer(doc).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "DELETE"])
def document_detail_api(request, doc_id: int):
    """GET: документ; DELETE: удаление вместе с очисткой LSH-бакетов."""
    doc = get_object_or_404(Document, pk=doc_id)
    if request.method == "GET":
        return Response(DocumentSerializer(doc).data)
    doc_title = doc.title
    services.remove_document_from_index(doc)
    doc.delete()
    services.log_action("document_delete", f"Удалён документ #{doc_id} «{doc_title}»")
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
def compare_api(request):
    """Парное сравнение двух текстов/документов всеми алгоритмами."""
    serializer = CompareSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    params = services.get_params(data)

    source_doc = target_doc = None
    source_text = data.get("source_text") or ""
    target_text = data.get("target_text") or ""
    if data.get("source_doc_id"):
        source_doc = get_object_or_404(Document, pk=data["source_doc_id"])
        source_text = source_doc.content
    if data.get("target_doc_id"):
        target_doc = get_object_or_404(Document, pk=data["target_doc_id"])
        target_text = target_doc.content
    if not source_text or not target_text:
        return Response({"error": "Нужны два текста или два id документов"},
                        status=status.HTTP_400_BAD_REQUEST)

    result = services.compare_texts(source_text, target_text, params)
    result["source_highlighted"] = services.highlight_text(
        source_text, result["matched_spans"], "source")
    result["target_highlighted"] = services.highlight_text(
        target_text, result["matched_spans"], "target")
    result["source_text"] = source_text
    result["target_text"] = target_text

    if data.get("save"):
        saved = services.save_comparison(source_doc, target_doc,
                                         source_text, target_text, result)
        result["comparison_id"] = saved.pk
    src_label = f"#{source_doc.id} «{source_doc.title}»" if source_doc else "текст"
    tgt_label = f"#{target_doc.id} «{target_doc.title}»" if target_doc else "текст"
    services.log_action(
        "compare",
        f"Сравнение ({src_label} vs {tgt_label}): "
        f"Jaccard={result['exact_jaccard']:.3f}, MinHash={result['minhash_jaccard']:.3f}, "
        f"Hamming={result['simhash_hamming_distance']}",
    )
    return Response(result)


@api_view(["POST"])
def search_api(request):
    """Поиск дубликатов: LSH против полного перебора."""
    serializer = SearchSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    params = services.get_params(serializer.validated_data)
    result = services.search_duplicates(serializer.validated_data["text"], params)
    services.log_action(
        "search",
        f"Поиск дубликатов по базе ({result['corpus_size']} док.): "
        f"LSH кандидатов={len(result['lsh']['candidates'])}, "
        f"время LSH={result['lsh']['time_ms']:.2f} мс",
    )
    return Response(result)


@api_view(["POST"])
def benchmark_api(request):
    """Прогон лаборатории экспериментов и сохранение результата."""
    serializer = BenchmarkSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    params = services.get_params(serializer.validated_data)
    data = serializer.validated_data
    result = services.run_experiment(data["text"], params)
    experiment = ExperimentResult.objects.create(
        name=f"Эксперимент {data['text'][:40]!r}",
        params={"k": params["k"], "num_perm": params["num_perm"],
                "bands": params["bands"], "rows": params["rows"],
                "seed": params["seed"]},
        results=result,
    )
    services.log_action(
        "benchmark",
        f"Запущен эксперимент #{experiment.id} (k={params['k']}, M={params['num_perm']}, "
        f"b={params['bands']}, r={params['rows']})",
    )
    return Response(ExperimentResultSerializer(experiment).data,
                    status=status.HTTP_201_CREATED)


@api_view(["GET"])
def experiment_detail_api(request, exp_id: int):
    experiment = get_object_or_404(ExperimentResult, pk=exp_id)
    return Response(ExperimentResultSerializer(experiment).data)


@api_view(["GET"])
def experiments_api(request):
    experiments = ExperimentResult.objects.order_by("-created_at")[:50]
    return Response(ExperimentResultSerializer(experiments, many=True).data)


@api_view(["GET"])
def comparisons_api(request):
    comparisons = ComparisonResult.objects.order_by("-created_at")[:50]
    return Response(ComparisonResultSerializer(comparisons, many=True).data)


@api_view(["GET", "DELETE"])
def logs_api(request):
    """GET: список записей журнала; DELETE: очистка журнала."""
    if request.method == "DELETE":
        ActionLog.objects.all().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    logs = ActionLog.objects.all()[:200]
    return Response(ActionLogSerializer(logs, many=True).data)
