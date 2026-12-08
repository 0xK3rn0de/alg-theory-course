"""Детерминированный (точный) коэффициент Жаккара — эталонный бейзлайн."""

from typing import Iterable

from .preprocessor import shingle_set


def exact_jaccard(shingles_a: Iterable[str], shingles_b: Iterable[str]) -> float:
    """J(A, B) = |A ∩ B| / |A ∪ B|; для двух пустых множеств считаем 0.0."""
    a = frozenset(shingles_a)
    b = frozenset(shingles_b)
    if not a and not b:
        return 0.0
    union = len(a | b)
    if union == 0:
        return 0.0
    return len(a & b) / union


def jaccard_from_texts(text_a: str, text_b: str, k: int = 3,
                       by_chars: bool = False, filter_stop_words: bool = False) -> float:
    """Точный Жаккард по k-шингам двух текстов."""
    return exact_jaccard(
        shingle_set(text_a, k, by_chars, filter_stop_words),
        shingle_set(text_b, k, by_chars, filter_stop_words),
    )
