"""Сервисный слой: интеграция Django с алгоритмическим ядром core_engine."""
import os
import sys
from typing import Dict, List, Optional, Tuple

# Позволяем запускать manage.py из каталога web_app: ядро лежит на уровень выше.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core_engine import benchmarks, exact_jaccard, lsh, minhash, preprocessor, rabin_karp, simhash  # noqa: E402

from django.conf import settings  # noqa: E402
from django.db import transaction  # noqa: E402
from .models import ActionLog, ComparisonResult, Document, LSHBucket  # noqa: E402


def get_params(overrides: Optional[Dict] = None) -> Dict:
    """Гиперпараметры: дефолты из settings + переопределения запроса."""
    params = dict(settings.DETECTOR_DEFAULTS)
    if overrides:
        for key, value in overrides.items():
            if value is None:
                continue
            if key in ("k", "num_perm", "bands", "rows", "rk_window", "seed"):
                params[key] = int(value)
            elif key == "by_chars":
                params[key] = bool(value)
    return params


def to_signed64(value: int) -> int:
    """Беззнаковый 64-битный отпечаток -> signed bigint для PostgreSQL."""
    value &= (1 << 64) - 1
    return value - (1 << 64) if value >= (1 << 63) else value


def from_signed64(value: int) -> int:
    """Signed bigint -> беззнаковый 64-битный отпечаток."""
    return value & ((1 << 64) - 1)


def to_signed_array(signature) -> List[int]:
    """MinHash-сигнатура: значения mod 2^61-1 тоже могут превысить 2^63."""
    return [to_signed64(v) for v in signature]


def from_signed_array(signature) -> List[int]:
    return [from_signed64(v) for v in signature]


def compute_fingerprints(text: str, params: Dict) -> Tuple[int, List[int]]:
    """SimHash и MinHash-сигнатура текста."""
    hasher = minhash.MinHasher(params["num_perm"], params["seed"])
    sim_value = simhash.simhash_from_text(
        text, params["k"], params["by_chars"], filter_stop_words=False)
    signature = hasher.signature_from_text(text, params["k"], params["by_chars"])
    return to_signed64(sim_value), to_signed_array(signature)


@transaction.atomic
def index_document(doc: Document, params: Dict) -> None:
    """Вычислить отпечатки документа и занести его в LSH-бакеты."""
    doc.shingle_size = params["k"]
    doc.simhash_value, doc.minhash_signature = compute_fingerprints(doc.content, params)
    doc.save()

    # Пересобираем бакеты для этого документа.
    doc.lsh_buckets.clear()
    from core_engine.lsh import band_key
    sig = doc.minhash_signature
    for band_index in range(params["bands"]):
        start = band_index * params["rows"]
        key = band_key(sig[start:start + params["rows"]])
        bucket, _ = LSHBucket.objects.get_or_create(
            band_index=band_index, bucket_hash=key)
        bucket.documents.add(doc)


@transaction.atomic
def remove_document_from_index(doc: Document) -> None:
    """Удалить документ из всех LSH-бакетов."""
    doc.lsh_buckets.clear()


def load_corpus(params: Dict) -> List[Tuple[int, str]]:
    """Корпус (id, текст) всех документов базы."""
    return list(Document.objects.values_list("id", "content"))


def search_duplicates(text: str, params: Dict) -> Dict:
    """Поиск похожих документов: LSH-кандидаты и полный перебор, со временем.

    Для запроса вне базы строим индекс в памяти из документов PostgreSQL.
    """
    corpus = load_corpus(params)
    hasher = minhash.MinHasher(params["num_perm"], params["seed"])

    index = lsh.LSHIndex(num_perm=params["num_perm"],
                         bands=params["bands"], rows=params["rows"])
    for doc_id, content in corpus:
        index.insert(doc_id, hasher.signature_from_text(content, params["k"], params["by_chars"]))

    query_sig = hasher.signature_from_text(text, params["k"], params["by_chars"])
    lsh_res = benchmarks.search_lsh(index, text, corpus, params["k"],
                                    params["num_perm"], params["seed"], params["by_chars"])
    bf_res = benchmarks.search_bruteforce(text, corpus, params["k"],
                                          params["num_perm"], params["seed"], params["by_chars"])

    doc_titles = dict(Document.objects.values_list("id", "title"))
    for res in (lsh_res, bf_res):
        for row in res["results"]:
            row["title"] = doc_titles.get(row["doc_id"], f"#{row['doc_id']}")

    return {
        "lsh": lsh_res,
        "bruteforce": bf_res,
        "corpus_size": len(corpus),
    }


def compare_texts(source_text: str, target_text: str, params: Dict) -> Dict:
    """Полное парное сравнение: все метрики + интервалы Рабина–Карпа + время."""
    import time
    t0 = time.perf_counter()

    exact_val = exact_jaccard.jaccard_from_texts(
        source_text, target_text, params["k"], params["by_chars"])

    t_min = time.perf_counter()
    minhash_val = minhash.minhash_jaccard(
        source_text, target_text, k=params["k"], by_chars=params["by_chars"],
        num_perm=params["num_perm"], seed=params["seed"])
    t_min_end = time.perf_counter()

    h1 = simhash.simhash_from_text(source_text, params["k"], params["by_chars"])
    h2 = simhash.simhash_from_text(target_text, params["k"], params["by_chars"])
    hamming = simhash.hamming_distance(h1, h2)

    spans = rabin_karp.rabin_karp_search(
        source_text, target_text, window=params["rk_window"])

    total_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "exact_jaccard": exact_val,
        "minhash_jaccard": minhash_val,
        "abs_error": abs(exact_val - minhash_val),
        "simhash_hamming_distance": hamming,
        "simhash_similarity": simhash.similarity(h1, h2),
        "matched_spans": [span._asdict() for span in spans],
        "timings_ms": {
            "total": total_ms,
            "minhash": (t_min_end - t_min) * 1000.0,
        },
        "params": dict(params),
    }


def save_comparison(source_doc: Optional[Document], target_doc: Optional[Document],
                    source_text: str, target_text: str, result: Dict) -> ComparisonResult:
    """Сохранение результата парного сравнения."""
    return ComparisonResult.objects.create(
        source_doc=source_doc,
        target_doc=target_doc,
        source_text=source_text,
        target_text=target_text,
        exact_jaccard=result["exact_jaccard"],
        minhash_jaccard=result["minhash_jaccard"],
        simhash_hamming_distance=result["simhash_hamming_distance"],
        matched_spans=result["matched_spans"],
        execution_time_ms=result["timings_ms"]["total"],
    )


def highlight_text(text: str, spans: List[Dict], side: str) -> str:
    """HTML с подсветкой совпадающих фрагментов.

    side='target' использует target_start/target_end, side='source' — source_*.
    """
    bounds = sorted(
        (int(s[f"{side}_start"]), int(s[f"{side}_end"]) + 1) for s in spans)
    parts, pos = [], 0
    for start, end in bounds:
        if start < pos:
            continue  # перекрытия уже слиты в ядре
        parts.append(_escape(text[pos:start]))
        parts.append(f'<mark class="plagiarism">{_escape(text[start:end])}</mark>')
        pos = end
    parts.append(_escape(text[pos:]))
    return "".join(parts)


def _escape(text: str) -> str:
    from django.utils.html import escape
    return escape(text)


def log_action(action: str, message: str) -> ActionLog:
    """Сохранить запись в журнал действий."""
    return ActionLog.objects.create(action=action, message=message)


def run_experiment(text: str, params: Dict) -> Dict:
    """Полный прогон лаборатории экспериментов."""
    mutation = benchmarks.generate_mutations(text, params["seed"])
    mutation_text = mutation[0]["text"] if mutation else text
    return benchmarks.run_full_benchmark(
        text, mutation_text, seed=params["seed"], k=params["k"],
        num_perm=params["num_perm"], bands=params["bands"], rows=params["rows"])
