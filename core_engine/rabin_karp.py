"""Алгоритм Рабина–Карпа: полиномиальный rolling hash, поиск совпадающих фрагментов.

Las Vegas вариант: при совпадении хешей выполняется точная посимвольная
проверка, поэтому ложных срабатываний нет.
"""

from typing import Dict, List, NamedTuple

BASE = 256                # основание полиномиального хеша
MODULUS = (1 << 61) - 1   # большое простое число Q


class MatchedSpan(NamedTuple):
    """Совпадающий фрагмент: индексы в источнике и в проверяемом тексте."""
    source_start: int
    source_end: int      # включительно
    target_start: int
    target_end: int      # включительно
    fragment: str


def polynomial_hash(s: str, base: int = BASE, mod: int = MODULUS) -> int:
    """H = (sum c_i * B^(W-1-i)) mod Q для строки s длины W."""
    h = 0
    for c in s:
        h = (h * base + ord(c)) % mod
    return h


def rabin_karp_search(source: str, target: str, window: int = 8,
                      case_sensitive: bool = False) -> List[MatchedSpan]:
    """Поиск всех вхождений окон длины window из источника в целевой текст.

    Возвращает слияные непересекающиеся интервалы для подсветки плагиата.
    """
    if window <= 0:
        raise ValueError("Длина окна должна быть положительной")
    if not source or not target:
        return []

    src = source if case_sensitive else source.lower()
    tgt = target if case_sensitive else target.lower()

    # Хеш окна -> список позиций окна в источнике (для коллизий хеша).
    positions_by_hash: Dict[int, List[int]] = {}
    for i in range(len(src) - window + 1):
        h = polynomial_hash(src[i:i + window])
        positions_by_hash.setdefault(h, []).append(i)

    matches: List[MatchedSpan] = []
    last_end = -1  # правая граница последнего интервала в target

    for j in range(len(tgt) - window + 1):
        window_tgt = tgt[j:j + window]
        h = polynomial_hash(window_tgt)
        candidates = positions_by_hash.get(h)
        if not candidates:
            continue
        # Las Vegas: точная посимвольная проверка.
        # Если окно продолжает уже найденный интервал, предпочитаем позицию,
        # лежащую на той же диагонали выравнивания (source_start + сдвиг).
        # Иначе на первом же повторяющемся шингле выбирается «чужая» позиция,
        # и подсветка закрывает лишь часть текста.
        expected = -1
        if j <= last_end and matches:
            last = matches[-1]
            expected = last.source_start + (j - last.target_start)
        hit = -1
        fallback = -1
        for p in candidates:
            if src[p:p + window] == window_tgt:
                if p == expected:
                    hit = p
                    break
                if fallback < 0:
                    fallback = p
        if hit < 0:
            hit = fallback
        if hit < 0:
            continue

        fragment = source[hit:hit + window]
        if j <= last_end and matches:
            # Новое окно перекрывает предыдущий интервал в target.
            last = matches[-1]
            merged_end = j + window - 1
            aligned = hit == last.source_start + (j - last.target_start)
            if merged_end > last_end:
                if aligned:
                    # Совпадение продолжается: источник и цель растут синхронно.
                    source_end = min(last.source_start + (merged_end - last.target_start),
                                     len(source) - 1)
                    matches[-1] = MatchedSpan(
                        last.source_start, source_end,
                        last.target_start, merged_end,
                        source[last.source_start:source_end + 1],
                    )
                else:
                    # Разрыв в источнике: расширяем только target-интервал.
                    matches[-1] = MatchedSpan(
                        last.source_start, last.source_end,
                        last.target_start, merged_end,
                        source[last.source_start:last.source_end + 1],
                    )
                last_end = merged_end
        else:
            matches.append(MatchedSpan(hit, hit + window - 1, j, j + window - 1, fragment))
            last_end = j + window - 1

    return matches


def matched_ratio(text: str, spans: List[MatchedSpan], side: str = "target") -> float:
    """Доля символов текста, покрытых совпадающими интервалами.

    side="target" (по умолчанию) считает по проверяемому тексту,
    side="source" — по тексту-источнику. У слитых интервалов границы сторон
    могут не совпадать по длине, поэтому сторона задаётся явно.
    """
    if not text:
        return 0.0
    if side == "source":
        covered = sum(e - s + 1 for s, e, _, _, _ in spans)
    else:
        covered = sum(e - s + 1 for _, _, s, e, _ in spans)
    return min(1.0, covered / len(text))


def find_common_fragments(source: str, target: str, window: int = 8) -> List[MatchedSpan]:
    """Псевдоним для подсветки: source — оригинал, target — проверяемый текст."""
    return rabin_karp_search(source, target, window)
