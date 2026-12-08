"""Тесты препроцессора: токенизация и k-шинги, граничные случаи."""
import pytest

from core_engine.preprocessor import (
    char_shingles, shingle_hashes, shingle_set, tokenize, word_shingles,
)


class TestTokenize:
    def test_lowercases_and_strips_punctuation(self):
        assert tokenize("Привет, МИР! Как дела?") == ["привет", "мир", "как", "дела"]

    def test_numbers_kept(self):
        assert tokenize("В 2024 году 5 дней") == ["в", "2024", "году", "5", "дней"]

    def test_empty_string(self):
        assert tokenize("") == []

    def test_punctuation_only(self):
        assert tokenize("!!! ,,, ...") == []

    def test_extra_whitespace(self):
        assert tokenize("  один\nдва\tтри  ") == ["один", "два", "три"]

    def test_stop_words_filter(self):
        tokens = tokenize("кот и пёс", filter_stop_words=True)
        assert "и" not in tokens
        assert tokens == ["кот", "пёс"]


class TestWordShingles:
    def test_basic_k3(self):
        sh = word_shingles("один два три четыре пять", k=3)
        assert sh == ["один два три", "два три четыре", "три четыре пять"]

    def test_count_is_n_minus_k_plus_one(self):
        n_tokens = len(tokenize("а б в г д е ж з и к"))
        assert len(word_shingles("а б в г д е ж з и к", k=3)) == n_tokens - 3 + 1

    def test_custom_k(self):
        sh = word_shingles("один два три", k=2)
        assert sh == ["один два", "два три"]

    def test_short_text_single_shingle(self):
        assert word_shingles("один два", k=3) == ["один два"]

    def test_empty_text(self):
        assert word_shingles("", k=3) == []

    def test_invalid_k(self):
        with pytest.raises(ValueError):
            word_shingles("текст", k=0)

    def test_shingle_set_deduplicates(self):
        text = "кот кот кот кот"
        assert len(shingle_set(text, k=2)) == 1


class TestCharShingles:
    def test_basic(self):
        sh = char_shingles("abcdef", k=5)
        assert sh == ["abcde", "bcdef"]

    def test_short_text(self):
        assert char_shingles("абв", k=5) == ["абв"]

    def test_empty_text(self):
        assert char_shingles("", k=5) == []


class TestShingleHashes:
    def test_stable_hashes(self):
        assert shingle_hashes("тест тест", k=2) == shingle_hashes("тест тест", k=2)

    def test_64bit_range(self):
        for h in shingle_hashes("некоторый текст для хеширования шингов", k=3):
            assert 0 <= h < (1 << 64)

    def test_identical_shingles_same_hash(self):
        hashes = shingle_hashes("раз раз раз раз", k=2)
        assert len(set(hashes)) == 1
