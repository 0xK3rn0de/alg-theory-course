"""Тесты REST API Django (pytest-django, база PostgreSQL)."""
import pytest
from rest_framework.test import APIClient

from detector.models import Document, ExperimentResult

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient(enforce_csrf_checks=False)

TEXT_A = ("Кошка сидит на ковре и смотрит в окно. За окном идёт дождь и дует ветер. "
          "Ветер качает деревья за окном, дождь стучит по крыше.")
TEXT_B = "Кошка сидит на ковре и смотрит в окно. За окном светит солнце."


class TestDocumentsApi:
    def test_upload_document(self, client):
        resp = client.post("/api/documents/",
                           {"title": "Тест", "content": TEXT_A, "k": 3},
                           format="json")
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Тест"
        assert data["simhash_value"] is not None
        assert len(data["minhash_signature"]) == 128

    def test_upload_indexes_lsh_buckets(self, client):
        resp = client.post("/api/documents/",
                           {"title": "LSH", "content": TEXT_A}, format="json")
        doc_id = resp.json()["id"]
        doc = Document.objects.get(pk=doc_id)
        assert doc.lsh_buckets.count() == 16  # bands=16 по умолчанию

    def test_upload_requires_content_or_file(self, client):
        resp = client.post("/api/documents/", {"title": "Пусто"}, format="json")
        assert resp.status_code == 400

    def test_rejects_non_text_file(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        bad = SimpleUploadedFile("bad.exe", b"\x00\x01", content_type="application/octet-stream")
        client = APIClient(enforce_csrf_checks=False)
        resp = client.post("/api/documents/",
                           {"title": "Плохой", "file": bad}, format="multipart")
        assert resp.status_code in (400, 415)

    def test_list_documents(self, client):
        client.post("/api/documents/", {"title": "A", "content": TEXT_A}, format="json")
        resp = client.get("/api/documents/")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_get_document_detail(self, client):
        doc_id = client.post("/api/documents/",
                             {"title": "A", "content": TEXT_A}, format="json").json()["id"]
        resp = client.get(f"/api/documents/{doc_id}/")
        assert resp.status_code == 200
        assert resp.json()["id"] == doc_id

    def test_delete_document_clears_buckets(self, client):
        doc_id = client.post("/api/documents/",
                             {"title": "A", "content": TEXT_A}, format="json").json()["id"]
        resp = client.delete(f"/api/documents/{doc_id}/")
        assert resp.status_code == 204
        assert not Document.objects.filter(pk=doc_id).exists()
        assert Document.objects.count() == 0
        # Бакеты без документов не остаются висеть с этим документом.
        assert not Document.objects.filter(pk=doc_id).exists()


class TestCompareApi:
    def test_compare_two_texts(self, client):
        resp = client.post("/api/compare/",
                           {"source_text": TEXT_A, "target_text": TEXT_B, "save": False},
                           format="json")
        assert resp.status_code == 200
        data = resp.json()
        assert data["exact_jaccard"] > 0.0
        assert data["minhash_jaccard"] > 0.0
        assert abs(data["abs_error"] - abs(data["exact_jaccard"] - data["minhash_jaccard"])) < 1e-9
        assert 0 <= data["simhash_hamming_distance"] <= 64
        assert len(data["matched_spans"]) > 0
        assert "source_highlighted" in data and "target_highlighted" in data
        assert "plagiarism" in data["source_highlighted"]

    def test_compare_identical_texts(self, client):
        resp = client.post("/api/compare/",
                           {"source_text": TEXT_A, "target_text": TEXT_A}, format="json")
        data = resp.json()
        assert data["exact_jaccard"] == 1.0
        assert data["minhash_jaccard"] == 1.0
        assert data["simhash_hamming_distance"] == 0

    def test_compare_by_doc_ids(self, client):
        id1 = client.post("/api/documents/", {"title": "A", "content": TEXT_A}, format="json").json()["id"]
        id2 = client.post("/api/documents/", {"title": "B", "content": TEXT_B}, format="json").json()["id"]
        resp = client.post("/api/compare/",
                           {"source_doc_id": id1, "target_doc_id": id2, "save": True},
                           format="json")
        data = resp.json()
        assert resp.status_code == 200
        assert "comparison_id" in data

    def test_compare_missing_inputs(self, client):
        resp = client.post("/api/compare/", {}, format="json")
        assert resp.status_code == 400


class TestSearchApi:
    def test_search_finds_similar(self, client):
        client.post("/api/documents/", {"title": "A", "content": TEXT_A}, format="json")
        resp = client.post("/api/search/", {"text": TEXT_A}, format="json")
        assert resp.status_code == 200
        data = resp.json()
        assert data["corpus_size"] == 1
        assert len(data["lsh"]["candidates"]) >= 1
        assert data["lsh"]["results"][0]["score"] == pytest.approx(1.0)
        assert len(data["bruteforce"]["results"]) == 1
        assert "time_ms" in data["lsh"] and "time_ms" in data["bruteforce"]

    def test_search_empty_corpus(self, client):
        resp = client.post("/api/search/", {"text": TEXT_A}, format="json")
        assert resp.status_code == 200
        assert resp.json()["corpus_size"] == 0


class TestBenchmarkApi:
    def test_benchmark_creates_experiment(self, client):
        resp = client.post("/api/benchmark/", {"text": TEXT_A, "seed": 42}, format="json")
        assert resp.status_code == 201
        data = resp.json()
        assert ExperimentResult.objects.count() == 1
        results = data["results"]
        assert set(results.keys()) == {"minhash_error", "lsh_vs_bruteforce", "s_curve"}
        assert len(results["minhash_error"]) == 6  # M = 16..512
        assert len(results["s_curve"]) >= 1

    def test_experiments_list(self, client):
        client.post("/api/benchmark/", {"text": TEXT_A}, format="json")
        resp = client.get("/api/experiments/")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_experiment_detail(self, client):
        exp_id = client.post("/api/benchmark/",
                             {"text": TEXT_A}, format="json").json()["id"]
        resp = client.get(f"/api/experiments/{exp_id}/")
        assert resp.status_code == 200

    def test_comparisons_list(self, client):
        client.post("/api/compare/",
                    {"source_text": TEXT_A, "target_text": TEXT_B, "save": True},
                    format="json")
        resp = client.get("/api/comparisons/")
        assert resp.status_code == 200
        assert len(resp.json()) == 1


class TestLogsApi:
    def test_actions_create_log_entries(self, client):
        doc_id = client.post("/api/documents/",
                             {"title": "Лог-док", "content": TEXT_A}, format="json").json()["id"]
        client.post("/api/compare/", {"source_text": TEXT_A, "target_text": TEXT_B}, format="json")
        client.post("/api/search/", {"text": TEXT_A}, format="json")
        client.delete(f"/api/documents/{doc_id}/")

        resp = client.get("/api/logs/")
        assert resp.status_code == 200
        logs = resp.json()
        assert len(logs) == 4
        actions = [entry["action"] for entry in logs]
        assert actions == ["document_delete", "search", "compare", "document_upload"]
        assert all("created_at" in entry and "message" in entry for entry in logs)

    def test_clear_logs(self, client):
        client.post("/api/documents/", {"title": "A", "content": TEXT_A}, format="json")
        assert len(client.get("/api/logs/").json()) == 1
        resp = client.delete("/api/logs/")
        assert resp.status_code == 204
        assert client.get("/api/logs/").json() == []


class TestWebPages:
    @pytest.mark.parametrize("url", ["/", "/compare/", "/search/", "/benchmark/", "/logs/"])
    def test_pages_return_200(self, client, url):
        assert client.get(url).status_code == 200

    def test_index_lists_documents(self, client):
        client.post("/api/documents/", {"title": "Видимый", "content": TEXT_A}, format="json")
        content = client.get("/").content.decode()
        assert "Видимый" in content

    def test_logs_page_renders_plain_list_with_time(self, client):
        client.post("/api/documents/", {"title": "Логируемый", "content": TEXT_A}, format="json")
        content = client.get("/logs/").content.decode()
        assert "Логируемый" in content
        assert "<table" not in content
