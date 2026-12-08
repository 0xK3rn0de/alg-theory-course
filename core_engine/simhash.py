"""SimHash: 64-битный локально-чувствительный отпечаток и расстояние Хэмминга."""

from typing import Iterable, List, Sequence, Tuple

from .preprocessor import shingle_hashes

BITS = 64
DEFAULT_F = 64


def hamming_distance(h1: int, h2: int) -> int:
    """Расстояние Хэмминга через XOR: число различающихся битов."""
    return bin((h1 ^ h2) & ((1 << BITS) - 1)).count("1")


def similarity(h1: int, h2: int) -> float:
    """Нормализованная схожесть 1 - d/64."""
    return 1.0 - hamming_distance(h1, h2) / BITS


def simhash64(token_weights: Iterable[Tuple[int, float]], f: int = DEFAULT_F) -> int:
    """Отпечаток по взвешенным 64-битным хешам токенов.

    Счётчик i-го бита: +вес, если бит хеша = 1, -вес, если 0.
    Итоговый бит = 1, когда счётчик > 0.
    """
    if not 1 <= f <= 64:
        raise ValueError("f должно быть от 1 до 64")
    counters = [0.0] * f
    any_token = False
    for token_hash, weight in token_weights:
        any_token = True
        for i in range(f):
            if (token_hash >> i) & 1:
                counters[i] += weight
            else:
                counters[i] -= weight
    if not any_token:
        return 0
    fingerprint = 0
    for i in range(f):
        if counters[i] > 0:
            fingerprint |= (1 << i)
    return fingerprint


def simhash_from_text(text: str, k: int = 3, by_chars: bool = False,
                      f: int = DEFAULT_F, filter_stop_words: bool = False) -> int:
    """SimHash текста по k-шингам; вес каждого шинга = 1."""
    hashes = shingle_hashes(text, k, by_chars, filter_stop_words)
    return simhash64(((h, 1.0) for h in hashes), f)


def simhash_weighted(text: str, k: int = 3, by_chars: bool = False,
                     f: int = DEFAULT_F, filter_stop_words: bool = False) -> int:
    """SimHash с весом шинга, обратно пропорциональным его частоте (tf-нормировка)."""
    hashes = shingle_hashes(text, k, by_chars, filter_stop_words)
    counts: dict = {}
    for h in hashes:
        counts[h] = counts.get(h, 0) + 1
    total = len(hashes) or 1
    return simhash64(((h, 1.0 + c / total) for h, c in counts.items()), f)


def similarity_from_texts(text_a: str, text_b: str, k: int = 3,
                          by_chars: bool = False, f: int = DEFAULT_F,
                          filter_stop_words: bool = False) -> float:
    """Схожесть двух текстов по SimHash."""
    h1 = simhash_from_text(text_a, k, by_chars, f, filter_stop_words)
    h2 = simhash_from_text(text_b, k, by_chars, f, filter_stop_words)
    return similarity(h1, h2)


def to_hex(h: int) -> str:
    """Человекочитаемое представление отпечатка."""
    return f"{h & ((1 << BITS) - 1):016x}"
