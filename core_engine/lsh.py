"""LSH-индекс (banding technique) над MinHash-сигнатурами.

Единственная вероятностная структура данных проекта.
"""

import hashlib
from collections import defaultdict
from typing import Dict, Hashable, Iterable, List, Sequence, Set, Tuple

from .minhash import MinHasher, DEFAULT_NUM_PERM


def band_key(band: Sequence[int]) -> str:
    """Ключ бакета для одной полосы — хеш её строк сигнатуры."""
    payload = ",".join(str(v) for v in band).encode("utf-8")
    return hashlib.blake2b(payload, digest_size=8).hexdigest()


def theoretical_collision_probability(s: float, b: int, r: int) -> float:
    """P = 1 - (1 - s^r)^b — теоретическая S-кривая вероятности коллизии."""
    if b <= 0 or r <= 0:
        raise ValueError("b и r должны быть положительными")
    return 1.0 - (1.0 - s ** r) ** b


class LSHIndex:
    """Banding-индекс: сигнатура длины M делится на b полос по r строк (M = b*r)."""

    def __init__(self, num_perm: int = DEFAULT_NUM_PERM, bands: int = 16,
                 rows: int = 8) -> None:
        if bands <= 0 or rows <= 0:
            raise ValueError("bands и rows должны быть положительными")
        if bands * rows != num_perm:
            raise ValueError(f"M = bands*rows должно равняться num_perm ({num_perm})")
        self.num_perm = num_perm
        self.bands = bands
        self.rows = rows
        # bucket -> band_index -> множество ключей документов в бакете
        self._buckets: Dict[Tuple[int, str], Set[Hashable]] = defaultdict(set)
        self._signatures: Dict[Hashable, List[int]] = {}

    def insert(self, doc_id: Hashable, signature: Sequence[int]) -> None:
        """Индексация документа: каждая полоса хешируется в свой бакет."""
        if len(signature) != self.num_perm:
            raise ValueError(f"Сигнатура должна иметь длину {self.num_perm}")
        self._signatures[doc_id] = list(signature)
        for band_index in range(self.bands):
            start = band_index * self.rows
            key = band_key(signature[start:start + self.rows])
            self._buckets[(band_index, key)].add(doc_id)

    def query(self, signature: Sequence[int]) -> Set[Hashable]:
        """Кандидаты: документы, попавшие в один бакет хотя бы в одной полосе."""
        if len(signature) != self.num_perm:
            raise ValueError(f"Сигнатура должна иметь длину {self.num_perm}")
        candidates: Set[Hashable] = set()
        for band_index in range(self.bands):
            start = band_index * self.rows
            key = band_key(signature[start:start + self.rows])
            candidates |= self._buckets.get((band_index, key), set())
        candidates.discard(getattr(self, "_query_excluded", None))
        return candidates

    def query_index(self, signature: Sequence[int], exclude: Hashable = None) -> Set[Hashable]:
        """Как query, но позволяет исключить сам документ из кандидатов."""
        self._query_excluded = exclude
        try:
            return self.query(signature)
        finally:
            del self._query_excluded

    def remove(self, doc_id: Hashable) -> None:
        """Удаление документа из индекса."""
        signature = self._signatures.pop(doc_id, None)
        if signature is None:
            return
        for band_index in range(self.bands):
            start = band_index * self.rows
            key = band_key(signature[start:start + self.rows])
            bucket = self._buckets.get((band_index, key))
            if bucket is not None:
                bucket.discard(doc_id)
                if not bucket:
                    del self._buckets[(band_index, key)]

    def __len__(self) -> int:
        return len(self._signatures)

    def bucket_count(self) -> int:
        return len(self._buckets)

    def build_signature(self, text: str, k: int = 3, by_chars: bool = False,
                        num_perm: int = None, seed: int = 42,
                        filter_stop_words: bool = False) -> List[int]:
        """Сигнатура текста параметрами, согласованными с данным индексом."""
        hasher = MinHasher(self.num_perm, seed)
        return hasher.signature_from_text(text, k, by_chars, filter_stop_words)
