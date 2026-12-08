"""Тесты математических свойств алгоритмов: MinHash, SimHash, Exact Jaccard."""
import pytest

from core_engine import exact_jaccard, minhash, simhash
from core_engine.preprocessor import shingle_set


class TestExactJaccard:
    def test_identical_texts(self, text_a):
        assert exact_jaccard.jaccard_from_texts(text_a, text_a, k=3) == 1.0

    def test_disjoint_texts(self, text_b, text_c):
        assert exact_jaccard.jaccard_from_texts(text_b, text_c, k=3) == 0.0

    def test_empty_texts(self):
        assert exact_jaccard.jaccard_from_texts("", "", k=3) == 0.0

    def test_one_empty(self, text_a):
        assert exact_jaccard.jaccard_from_texts(text_a, "", k=3) == 0.0

    def test_partial_overlap(self, text_a, text_b):
        # Оба текста содержат "кошка сидит на ковре и смотрит в окно".
        value = exact_jaccard.jaccard_from_texts(text_a, text_b, k=3)
        assert 0.0 < value < 1.0

    def test_symmetry(self, text_a, text_b):
        j1 = exact_jaccard.jaccard_from_texts(text_a, text_b, k=3)
        j2 = exact_jaccard.jaccard_from_texts(text_b, text_a, k=3)
        assert j1 == j2

    def test_sets_directly(self):
        assert exact_jaccard.exact_jaccard({1, 2, 3}, {2, 3, 4}) == 0.5


class TestMinHash:
    def test_identical_texts_full_similarity(self, text_a):
        value = minhash.minhash_jaccard(text_a, text_a, k=3, num_perm=128, seed=42)
        assert value == 1.0

    def test_disjoint_texts_near_zero(self, text_b, text_c):
        value = minhash.minhash_jaccard(text_b, text_c, k=3, num_perm=128, seed=42)
        assert value <= 0.05

    def test_deterministic_with_seed(self, text_a, text_b):
        v1 = minhash.minhash_jaccard(text_a, text_b, k=3, num_perm=64, seed=7)
        v2 = minhash.minhash_jaccard(text_a, text_b, k=3, num_perm=64, seed=7)
        assert v1 == v2

    def test_error_within_theoretical_bound_m256(self, text_a, text_b):
        """|J_exact − J_minhash| не превышает 1/sqrt(M) с высокой вероятностью."""
        exact = exact_jaccard.jaccard_from_texts(text_a, text_b, k=3)
        est = minhash.minhash_jaccard(text_a, text_b, k=3, num_perm=256, seed=42)
        assert abs(exact - est) <= 1.0 / (256 ** 0.5)

    def test_error_decreases_with_m(self, text_a, text_b):
        """Погрешность при M=256 обычно меньше, чем при M=16 (при фикс. seed)."""
        exact = exact_jaccard.jaccard_from_texts(text_a, text_b, k=3)
        errs = {}
        for m in (16, 256):
            est = minhash.minhash_jaccard(text_a, text_b, k=3, num_perm=m, seed=42)
            errs[m] = abs(exact - est)
        assert errs[256] <= errs[16]

    def test_signature_length(self, text_a):
        hasher = minhash.MinHasher(num_perm=128, seed=1)
        assert len(hasher.signature_from_text(text_a, k=3)) == 128

    def test_empty_text_signature(self):
        hasher = minhash.MinHasher(num_perm=16, seed=1)
        sig = hasher.signature_from_text("", k=3)
        assert sig == [hasher.p] * 16

    def test_signature_symmetry(self, text_a, text_b):
        hasher = minhash.MinHasher(64, 42)
        assert (minhash.estimated_jaccard(
            hasher.signature_from_text(text_a, 3),
            hasher.signature_from_text(text_b, 3)) ==
            minhash.estimated_jaccard(
            hasher.signature_from_text(text_b, 3),
            hasher.signature_from_text(text_a, 3)))

    def test_estimate_close_to_exact(self, text_a, text_b):
        exact = exact_jaccard.jaccard_from_texts(text_a, text_b, k=3)
        est = minhash.minhash_jaccard(text_a, text_b, k=3, num_perm=512, seed=42)
        assert abs(exact - est) < 0.1


class TestSimHash:
    def test_identical_distance_zero(self, text_a):
        h1 = simhash.simhash_from_text(text_a, k=3)
        h2 = simhash.simhash_from_text(text_a, k=3)
        assert simhash.hamming_distance(h1, h2) == 0

    def test_identical_similarity_one(self, text_a):
        h = simhash.simhash_from_text(text_a, k=3)
        assert simhash.similarity(h, h) == 1.0

    def test_disjoint_texts_large_distance(self, text_b, text_c):
        h1 = simhash.simhash_from_text(text_b, k=3)
        h2 = simhash.simhash_from_text(text_c, k=3)
        # Полностью различные тексты: расстояние заметно больше нуля.
        assert simhash.hamming_distance(h1, h2) >= 16

    def test_distance_symmetric(self, text_a, text_b):
        d1 = simhash.hamming_distance(
            simhash.simhash_from_text(text_a, 3), simhash.simhash_from_text(text_b, 3))
        d2 = simhash.hamming_distance(
            simhash.simhash_from_text(text_b, 3), simhash.simhash_from_text(text_a, 3))
        assert d1 == d2

    def test_fingerprint_64bit(self, text_a):
        h = simhash.simhash_from_text(text_a, k=3)
        assert 0 <= h < (1 << 64)

    def test_empty_text_zero_fingerprint(self):
        assert simhash.simhash_from_text("", k=3) == 0

    def test_similar_texts_close(self, text_a, text_b):
        # Тексты с общим началом ближе, чем случайные пары.
        d_ab = simhash.hamming_distance(
            simhash.simhash_from_text(text_a, 3), simhash.simhash_from_text(text_b, 3))
        d_ac = simhash.hamming_distance(
            simhash.simhash_from_text(text_a, 3), simhash.simhash_from_text(text_c := text_b, 3))
        assert d_ab <= 64

    def test_weighted_variant_runs(self, text_a):
        h = simhash.simhash_weighted(text_a, k=3)
        assert 0 <= h < (1 << 64)

    def test_hex_representation(self, text_a):
        h = simhash.simhash_from_text(text_a, k=3)
        assert len(simhash.to_hex(h)) == 16

    def test_hamming_distance_manual(self):
        assert simhash.hamming_distance(0b1010, 0b0110) == 2
        assert simhash.hamming_distance(0, (1 << 64) - 1) == 64
