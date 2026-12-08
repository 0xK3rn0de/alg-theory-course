"""Препроцессинг текста: токенизация, очистка, k-шинги."""

import re
from typing import Iterable, List, Optional

_WORD_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)

DEFAULT_WORD_K = 3
DEFAULT_CHAR_K = 5

# Небольшой набор русских/английских стоп-слов для опциональной фильтрации.
STOP_WORDS = frozenset({
    "и", "в", "во", "не", "что", "он", "на", "я", "с", "со", "как", "а",
    "то", "все", "она", "так", "его", "но", "да", "ты", "к", "у", "же",
    "вы", "за", "бы", "по", "только", "ее", "мне", "было", "вот", "от",
    "меня", "еще", "нет", "о", "из", "ему", "теперь", "когда", "даже",
    "ну", "вдруг", "ли", "если", "уже", "или", "ни", "быть", "был", "the",
    "a", "an", "of", "to", "in", "on", "and", "or", "is", "are", "was",
})


def tokenize(text: str, filter_stop_words: bool = False) -> List[str]:
    """Нижний регистр, удаление пунктуации, разбиение на слова.

    Токен — последовательность букв/цифр (юникодная регулярка покрывает кириллицу).
    """
    if not text:
        return []
    tokens = [t.lower() for t in _WORD_RE.findall(text)]
    if filter_stop_words:
        tokens = [t for t in tokens if t not in STOP_WORDS]
    return tokens


def word_shingles(text: str, k: int = DEFAULT_WORD_K,
                  filter_stop_words: bool = False) -> List[str]:
    """k-шинги по словам: последовательные окна из k токенов."""
    if k <= 0:
        raise ValueError("k должен быть положительным")
    tokens = tokenize(text, filter_stop_words)
    if len(tokens) < k:
        # Для коротких текстов шингом является весь текст целиком.
        return [" ".join(tokens)] if tokens else []
    return [" ".join(tokens[i:i + k]) for i in range(len(tokens) - k + 1)]


def char_shingles(text: str, k: int = DEFAULT_CHAR_K,
                  filter_stop_words: bool = False) -> List[str]:
    """k-шинги по символам нормализованного текста."""
    if k <= 0:
        raise ValueError("k должен быть положительным")
    normalized = " ".join(tokenize(text, filter_stop_words))
    if len(normalized) < k:
        return [normalized] if normalized else []
    return [normalized[i:i + k] for i in range(len(normalized) - k + 1)]


def shingle_set(text: str, k: int = DEFAULT_WORD_K, by_chars: bool = False,
                filter_stop_words: bool = False) -> frozenset:
    """Множество уникальных k-шингов документа."""
    gen = char_shingles if by_chars else word_shingles
    return frozenset(gen(text, k, filter_stop_words))


def shingle_hashes(text: str, k: int = DEFAULT_WORD_K, by_chars: bool = False,
                   filter_stop_words: bool = False) -> List[int]:
    """64-битные хеши шингов (для MinHash и SimHash), порядок сохранён."""
    gen = char_shingles if by_chars else word_shingles
    return [_hash64(s) for s in gen(text, k, filter_stop_words)]


def _hash64(value: str) -> int:
    """Стабильный 64-битный хеш строки через blake2b."""
    digest = __import__("hashlib").blake2b(value.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "little")


def iter_shingles(text: str, k: int = DEFAULT_WORD_K, by_chars: bool = False,
                  filter_stop_words: bool = False) -> Iterable[str]:
    gen = char_shingles if by_chars else word_shingles
    return iter(gen(text, k, filter_stop_words))


def normalize_for_display(text: str) -> str:
    """Нормализованный текст для side-by-side подсветки."""
    return re.sub(r"\s+", " ", text).strip()
