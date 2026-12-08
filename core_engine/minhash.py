"""MinHash: универсальные хеш-функции и сигнатуры для оценки Жаккарда."""

import random
from typing import Iterable, List, Sequence, Tuple

from .preprocessor import shingle_hashes

# Большое простое число (Мерсенново 2^61 - 1) — модуль универсального семейства.
MERSENNE_PRIME = (1 << 61) - 1
DEFAULT_NUM_PERM = 128


class MinHasher:
    """Семейство h_i(x) = (a_i * x + b_i) mod p при фиксированном seed."""

    def __init__(self, num_perm: int = DEFAULT_NUM_PERM, seed: int = 42) -> None:
        if num_perm <= 0:
            raise ValueError("num_perm должен быть положительным")
        self.num_perm = num_perm
        self.seed = seed
        self.p = MERSENNE_PRIME
        rng = random.Random(seed)
        # a_i в [1, p-1] (a=0 вырождает функцию), b_i в [0, p-1].
        self.a: Tuple[int, ...] = tuple(rng.randrange(1, self.p) for _ in range(num_perm))
        self.b: Tuple[int, ...] = tuple(rng.randrange(0, self.p) for _ in range(num_perm))

    def signature(self, shingle_hashes_list: Iterable[int]) -> List[int]:
        """Сигнатура: минимум h_i(x) по всем шингам для каждой функции i."""
        items = list(shingle_hashes_list)
        if not items:
            return [self.p] * self.num_perm
        a, b, p = self.a, self.b, self.p
        sig = [p] * self.num_perm
        for x in items:
            for i in range(self.num_perm):
                v = (a[i] * x + b[i]) % p
                if v < sig[i]:
                    sig[i] = v
        return sig

    def signature_from_text(self, text: str, k: int = 3, by_chars: bool = False,
                            filter_stop_words: bool = False) -> List[int]:
        return self.signature(shingle_hashes(text, k, by_chars, filter_stop_words))


def estimated_jaccard(sig_a: Sequence[int], sig_b: Sequence[int]) -> float:
    """Оценка Жаккарда: доля совпавших позиций двух сигнатур."""
    if len(sig_a) != len(sig_b):
        raise ValueError("Сигнатуры должны быть одинаковой длины")
    n = len(sig_a)
    if n == 0:
        return 0.0
    matches = sum(1 for x, y in zip(sig_a, sig_b) if x == y)
    return matches / n


def minhash_jaccard(text_a: str, text_b: str, k: int = 3, by_chars: bool = False,
                    num_perm: int = DEFAULT_NUM_PERM, seed: int = 42,
                    filter_stop_words: bool = False) -> float:
    """Удобная функция: MinHash-оценка Жаккарда двух текстов."""
    hasher = MinHasher(num_perm, seed)
    sig_a = hasher.signature_from_text(text_a, k, by_chars, filter_stop_words)
    sig_b = hasher.signature_from_text(text_b, k, by_chars, filter_stop_words)
    return estimated_jaccard(sig_a, sig_b)
