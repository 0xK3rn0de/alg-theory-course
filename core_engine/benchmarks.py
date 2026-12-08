"""Бенчмарки: генератор синтетических мутаций и замер метрик алгоритмов."""

import random
import time
from typing import Callable, Dict, List, Sequence, Tuple

from . import exact_jaccard, lsh, minhash, preprocessor, rabin_karp, simhash

ERROR_M_VALUES = (16, 32, 64, 128, 256, 512)
SYNTH_CORPUS_SIZES = (10, 25, 50, 100, 200, 400, 800)


def generate_mutations(text: str, seed: int = 42) -> List[Dict]:
    """Синтетический датасет мутаций исходного текста.

    Типы мутаций: копипаст 10–90% (случайный фрагмент), случайная замена слов
    (синонимизация перестановкой), перестановка абзацев.
    """
    rng = random.Random(seed)
    words = preprocessor.tokenize(text)
    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = [text]

    mutations: List[Dict] = []

    # Копипаст фрагментов разной длины (10%..90% слов).
    for pct in range(10, 100, 10):
        span = max(1, int(len(words) * pct / 100))
        start = rng.randrange(0, max(1, len(words) - span + 1))
        fragment = " ".join(words[start:start + span])
        mutations.append({"type": f"copy_paste_{pct}%", "text": fragment})

    # Случайная замена слов: перестановка позиций 10% слов.
    mutated = words[:]
    n_swaps = max(1, int(len(mutated) * 0.1)) if mutated else 0
    for _ in range(n_swaps):
        if len(mutated) >= 2:
            i, j = rng.sample(range(len(mutated)), 2)
            mutated[i], mutated[j] = mutated[j], mutated[i]
    mutations.append({"type": "word_shuffle", "text": " ".join(mutated)})

    # Перестановка абзацев.
    if len(paragraphs) >= 2:
        shuffled = paragraphs[:]
        rng.shuffle(shuffled)
        mutations.append({"type": "paragraph_shuffle", "text": "\n\n".join(shuffled)})

    return mutations


def minhash_error_by_m(text: str, mutation_text: str, k: int = 3,
                       m_values: Sequence[int] = ERROR_M_VALUES,
                       by_chars: bool = False, seed: int = 42) -> List[Dict]:
    """Зависимость |J_exact - J_minhash| от числа хеш-функций M."""
    exact = exact_jaccard.jaccard_from_texts(text, mutation_text, k, by_chars)
    results = []
    for m in m_values:
        est = minhash.minhash_jaccard(text, mutation_text, k=k, by_chars=by_chars,
                                      num_perm=m, seed=seed)
        results.append({
            "m": m,
            "exact_jaccard": exact,
            "minhash_jaccard": est,
            "abs_error": abs(exact - est),
            "theoretical_bound": 1.0 / (m ** 0.5),
        })
    return results


def build_index(corpus: List[Tuple[int, str]], k: int = 3, num_perm: int = 128,
                bands: int = 16, rows: int = 8, seed: int = 42,
                by_chars: bool = False) -> lsh.LSHIndex:
    """Построение LSH-индекса по корпусу (doc_id, text)."""
    index = lsh.LSHIndex(num_perm=num_perm, bands=bands, rows=rows)
    hasher = minhash.MinHasher(num_perm, seed)
    for doc_id, text in corpus:
        index.insert(doc_id, hasher.signature_from_text(text, k, by_chars))
    return index


def search_lsh(index: lsh.LSHIndex, query_text: str, corpus: List[Tuple[int, str]],
               k: int = 3, num_perm: int = 128, seed: int = 42,
               by_chars: bool = False) -> Dict:
    """Поиск кандидатов через LSH + уточнение MinHash; замер времени."""
    hasher = minhash.MinHasher(num_perm, seed)
    sig = hasher.signature_from_text(query_text, k, by_chars)
    t0 = time.perf_counter()
    candidates = {c for c in index.query(sig)}
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    refined = []
    for doc_id, text in corpus:
        if doc_id in candidates:
            score = minhash.estimated_jaccard(
                sig, hasher.signature_from_text(text, k, by_chars))
            refined.append({"doc_id": doc_id, "score": score})
    refined.sort(key=lambda r: -r["score"])
    return {"candidates": sorted(candidates), "results": refined,
            "time_ms": elapsed_ms}


def search_bruteforce(query_text: str, corpus: List[Tuple[int, str]], k: int = 3,
                      num_perm: int = 128, seed: int = 42,
                      by_chars: bool = False) -> Dict:
    """Полный попарный перебор O(N) с уточнением MinHash; замер времени."""
    hasher = minhash.MinHasher(num_perm, seed)
    sig = hasher.signature_from_text(query_text, k, by_chars)
    t0 = time.perf_counter()
    results = []
    for doc_id, text in corpus:
        score = minhash.estimated_jaccard(
            sig, hasher.signature_from_text(text, k, by_chars))
        results.append({"doc_id": doc_id, "score": score})
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    results.sort(key=lambda r: -r["score"])
    return {"results": results, "time_ms": elapsed_ms}


def lsh_vs_bruteforce_by_size(base_text: str, seed: int = 42, k: int = 3,
                              num_perm: int = 128, bands: int = 16, rows: int = 8,
                              sizes: Sequence[int] = SYNTH_CORPUS_SIZES) -> List[Dict]:
    """Время поиска дубликатов: LSH против полного перебора при росте базы."""
    rng = random.Random(seed)
    words = preprocessor.tokenize(base_text)
    results = []
    for size in sizes:
        corpus = []
        for i in range(size):
            # Синтетические документы: копия текста со случайными мутациями.
            mutated = list(words)
            n_swaps = max(1, int(len(mutated) * 0.02))
            for _ in range(n_swaps):
                if len(mutated) >= 2:
                    a, b = rng.sample(range(len(mutated)), 2)
                    mutated[a], mutated[b] = mutated[b], mutated[a]
            corpus.append((i, " ".join(mutated)))
        query = base_text
        index = build_index(corpus, k, num_perm, bands, rows, seed)
        lsh_res = search_lsh(index, query, corpus, k, num_perm, seed)
        bf_res = search_bruteforce(query, corpus, k, num_perm, seed)
        results.append({
            "corpus_size": size,
            "lsh_time_ms": lsh_res["time_ms"],
            "bruteforce_time_ms": bf_res["time_ms"],
            "lsh_candidates": len(lsh_res["candidates"]),
        })
    return results


def s_curve(b_r_pairs: Sequence[Tuple[int, int]] = ((16, 8), (8, 16), (32, 4), (4, 32)),
            points: int = 50) -> Dict[str, List[Dict]]:
    """S-образная кривая P(s) = 1 - (1 - s^r)^b для разных (b, r)."""
    curves = {}
    for b, r in b_r_pairs:
        curves[f"b={b},r={r}"] = [
            {"s": s / points, "p": lsh.theoretical_collision_probability(s / points, b, r)}
            for s in range(points + 1)
        ]
    return curves


def run_full_benchmark(text: str, mutation_text: str = None, seed: int = 42,
                       k: int = 3, num_perm: int = 128, bands: int = 16,
                       rows: int = 8) -> Dict:
    """Полный прогон всех экспериментов (для Web/Desktoп лаборатории)."""
    rng = random.Random(seed)
    words = preprocessor.tokenize(text)
    if mutation_text is None:
        muts = generate_mutations(text, seed)
        mutation_text = muts[0]["text"] if muts else text
    return {
        "minhash_error": minhash_error_by_m(text, mutation_text, k, seed=seed),
        "lsh_vs_bruteforce": lsh_vs_bruteforce_by_size(
            text, seed, k, num_perm, bands, rows),
        "s_curve": s_curve(),
    }
