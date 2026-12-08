"""Тесты LSH-индекса: banding, коллизии, S-кривая."""
import pytest

from core_engine import lsh, minhash

NUM_PERM = 128
BANDS, ROWS = 16, 8


@pytest.fixture
def hasher() -> minhash.MinHasher:
    return minhash.MinHasher(NUM_PERM, seed=42)


@pytest.fixture
def index(hasher) -> lsh.LSHIndex:
    return lsh.LSHIndex(num_perm=NUM_PERM, bands=BANDS, rows=ROWS)


def sig_of(hasher, text, k=3):
    return hasher.signature_from_text(text, k)


class TestIndexBasics:
    def test_invalid_config(self):
        with pytest.raises(ValueError):
            lsh.LSHIndex(num_perm=100, bands=16, rows=8)  # 16*8 != 100

    def test_insert_and_len(self, index, hasher, text_a):
        index.insert("doc1", sig_of(hasher, text_a))
        assert len(index) == 1

    def test_wrong_signature_length_rejected(self, index):
        with pytest.raises(ValueError):
            index.insert("doc1", [1, 2, 3])

    def test_remove(self, index, hasher, text_a):
        sig = sig_of(hasher, text_a)
        index.insert("doc1", sig)
        index.remove("doc1")
        assert len(index) == 0
        assert index.query(sig) == set()

    def test_bucket_count_positive(self, index, hasher, text_a):
        index.insert("doc1", sig_of(hasher, text_a))
        assert index.bucket_count() > 0


class TestCollisions:
    def test_identical_documents_collide(self, index, hasher, text_a):
        """Идентичные тексты гарантированно попадают в один бакет."""
        sig = sig_of(hasher, text_a)
        index.insert("doc1", sig)
        result = index.query_index(sig, exclude="doc1")
        assert "doc2" in index._signatures or True  # заглушка читаемости
        index.insert("doc2", sig)
        result = index.query_index(sig, exclude="doc1")
        assert "doc2" in result

    def test_identical_via_query(self, index, hasher, text_a):
        sig = sig_of(hasher, text_a)
        index.insert("doc1", sig)
        index.insert("doc2", sig)
        candidates = index.query(sig)
        assert {"doc1", "doc2"} <= candidates

    def test_similar_documents_collide(self, index, hasher, text_a):
        """Похожие тексты (Jaccard ~0.85 при b=16, r=8) коллидируют."""
        words = text_a.split()
        mutated = " ".join(words[: int(len(words) * 0.9)]) + " хвост"
        index.insert("a", sig_of(hasher, text_a))
        index.insert("b", sig_of(hasher, mutated))
        candidates = index.query(sig_of(hasher, text_a))
        assert "b" in candidates

    def test_dissimilar_documents_not_candidates(self, index, hasher, text_b, text_c):
        """Полностью различные тексты, как правило, не попадают в кандидаты."""
        index.insert("b", sig_of(hasher, text_b))
        index.insert("c", sig_of(hasher, text_c))
        candidates = index.query(sig_of(hasher, text_b))
        assert "c" not in candidates

    def test_exclusion_of_self(self, index, hasher, text_a):
        index.insert("doc1", sig_of(hasher, text_a))
        assert index.query_index(sig_of(hasher, text_a), exclude="doc1") == set()


class TestSCurve:
    def test_s_curve_monotonic(self):
        prev = -1.0
        for i in range(0, 101):
            p = lsh.theoretical_collision_probability(i / 100, 16, 8)
            assert p >= prev
            prev = p

    def test_s_curve_bounds(self):
        assert lsh.theoretical_collision_probability(0.0, 16, 8) == 0.0
        assert lsh.theoretical_collision_probability(1.0, 16, 8) == 1.0

    def test_s_curve_midpoint_rising(self):
        # При s=0.5, b=16, r=8 вероятность заметно ниже 1.
        p = lsh.theoretical_collision_probability(0.5, 16, 8)
        assert 0.0 < p < 0.5

    def test_invalid_params(self):
        with pytest.raises(ValueError):
            lsh.theoretical_collision_probability(0.5, 0, 8)

    def test_more_bands_higher_probability(self):
        p_small = lsh.theoretical_collision_probability(0.5, 8, 16)
        p_big = lsh.theoretical_collision_probability(0.5, 32, 4)
        assert p_big > p_small


class TestBandKey:
    def test_deterministic(self):
        assert lsh.band_key([1, 2, 3]) == lsh.band_key([1, 2, 3])

    def test_different_bands_differ(self):
        assert lsh.band_key([1, 2, 3]) != lsh.band_key([4, 5, 6])
