# Приложение А. Листинг основных алгоритмов

Ниже — готовый текст листинга А для вставки в пояснительную записку (раздел «Приложение А. Листинг программы»). Оформление: Courier New 12 пт, без переносов, чёрно-белый. Каждый листинг имеет номер и название (ГОСТ 7.32: «Листинг А.1 — …»).

---

**Листинг А.1 — Препроцессинг: токенизация и k-шинги (`core_engine/preprocessor.py`)**

```python
_WORD_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)
DEFAULT_WORD_K = 3   # размер шинга по словам
DEFAULT_CHAR_K = 5   # размер шинга по символам


def tokenize(text: str, filter_stop_words: bool = False) -> List[str]:
    """Нижний регистр, удаление пунктуации, разбиение на слова."""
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
    digest = hashlib.blake2b(value.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "little")
```

---

**Листинг А.2 — Точный коэффициент Жаккарда, эталонный бейзлайн (`core_engine/exact_jaccard.py`)**

```python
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
```

---

**Листинг А.3 — MinHash: универсальные хеш-функции и сигнатура (`core_engine/minhash.py`)**

```python
MERSENNE_PRIME = (1 << 61) - 1   # большое простое p (Мерсенново 2^61 - 1)
DEFAULT_NUM_PERM = 128           # число хеш-функций M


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
        self.a = tuple(rng.randrange(1, self.p) for _ in range(num_perm))
        self.b = tuple(rng.randrange(0, self.p) for _ in range(num_perm))

    def signature(self, shingle_hashes_list: Iterable[int]) -> List[int]:
        """Сигнатура: минимум h_i(x) по всем шингам для каждой функции i."""
        items = list(shingle_hashes_list)
        if not items:
            return [self.p] * self.num_perm   # пустой документ: нейтральный максимум
        a, b, p = self.a, self.b, self.p
        sig = [p] * self.num_perm
        for x in items:
            for i in range(self.num_perm):
                v = (a[i] * x + b[i]) % p
                if v < sig[i]:
                    sig[i] = v
        return sig


def estimated_jaccard(sig_a: Sequence[int], sig_b: Sequence[int]) -> float:
    """Оценка Жаккарда: доля совпавших позиций двух сигнатур."""
    if len(sig_a) != len(sig_b):
        raise ValueError("Сигнатуры должны быть одинаковой длины")
    n = len(sig_a)
    if n == 0:
        return 0.0
    matches = sum(1 for x, y in zip(sig_a, sig_b) if x == y)
    return matches / n
```

---

**Листинг А.4 — LSH-индекс: banding-техника (`core_engine/lsh.py`)**

```python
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
        self._buckets: Dict[Tuple[int, str], Set] = defaultdict(set)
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

    def query(self, signature: Sequence[int]) -> Set:
        """Кандидаты: документы, попавшие в один бакет хотя бы в одной полосе."""
        candidates: Set = set()
        for band_index in range(self.bands):
            start = band_index * self.rows
            key = band_key(signature[start:start + self.rows])
            candidates |= self._buckets.get((band_index, key), set())
        return candidates
```

---

**Листинг А.5 — SimHash: 64-битный отпечаток и расстояние Хэмминга (`core_engine/simhash.py`)**

```python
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
```

---

**Листинг А.6 — Рабин–Карп: кольцевой полиномиальный хеш, Las Vegas поиск (`core_engine/rabin_karp.py`)**

```python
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

    Возвращает слитые непересекающиеся интервалы для подсветки плагиата.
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
        hit = -1
        for p in candidates:
            if src[p:p + window] == window_tgt:
                hit = p
                break
        if hit < 0:
            continue

        fragment = source[hit:hit + window]
        if j <= last_end and matches:
            # Новое окно перекрывает предыдущий интервал в target.
            last = matches[-1]
            merged_end = j + window - 1
            contiguous = hit == last.source_end + 1
            if merged_end > last_end:
                if contiguous:
                    matches[-1] = MatchedSpan(
                        last.source_start, hit + window - 1,
                        last.target_start, merged_end,
                        source[last.source_start:hit + window],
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
            matches.append(MatchedSpan(hit, hit + window - 1,
                                       j, j + window - 1, fragment))
            last_end = j + window - 1

    return matches
```

---

**Листинг А.7 — Поиск дубликатов: LSH с уточнением против полного перебора (`core_engine/benchmarks.py`)**

```python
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
```

---

# Где сделать ссылки на листинги в тексте записки

Ссылки по ГОСТ 7.32-2017 даются в тексте перед листингом или при упоминании: «…приведён в листинге А.1», «(листинг А.3)». Список мест по разделам (нумерация разделов — по записке):

**Глава 1 (теоретическая часть):**

1. Раздел 1.1, абзац про шинглы — после слов «…порождает шинги {«а б в», «б в г», «в г д»}»: добавить «Реализация препроцессинга приведена в листинге А.1».
2. Раздел 1.2, после формулы Жаккарда и абзаца о вычислительной сложности: «Детерминированный расчёт J реализован как эталонный бейзлайн (листинг А.2)».
3. Раздел 1.3, после формулы оценки Ĵ по сигнатурам: «Реализация семейства универсальных хеш-функций и построение сигнатуры приведены в листинге А.3».
4. Раздел 1.4, после формулы P(candidate) = 1 − (1 − s^r)^b: «Banding-схема индексации и поиска кандидатов реализована в листинге А.4».
5. Раздел 1.5, после формулы расстояния Хэмминга: «Вычисление отпечатка и расстояния Хэмминга через побитовый XOR показано в листинге А.5».
6. Раздел 1.6, после формулы кольцевого хеша или абзаца про Las Vegas: «Реализация поиска с точной посимвольной проверкой приведена в листинге А.6».

**Глава 2 (разработка):**

7. Раздел 2.4, в конце (после абзаца «Принятые параметры и их влияние»): «Полный код препроцессинга приведён в листинге А.1».
8. Раздел 2.5.1, в конце перед блок-схемой: «Исходный код модуля приведён в листинге А.3».
9. Раздел 2.5.2, в конце: «Исходный код LSH-индекса приведён в листинге А.4».
10. Раздел 2.5.3, в конце: «Исходный код модуля SimHash приведён в листинге А.5».
11. Раздел 2.5.4, в конце: «Исходный код алгоритма Рабина–Карпа приведён в листинге А.6».
12. Раздел 2.5.5: «Исходный код эталонного расчёта приведён в листинге А.2».
13. Раздел 2.6, после пункта 6 последовательности (про поиск кандидатов): «Оба способа поиска — через LSH и полный перебор — реализованы в листинге А.7».

**Глава 3 (эксперименты):**

14. Раздел 3.5, в первом абзаце методики после слов «…через LSH-индекс с уточнением кандидатов и через полный попарный перебор O(N)»: «(обе процедуры показаны в листинге А.7)».

Примечания к оформлению: каждый листинг начинайте с новой страницы не обязательно — ГОСТ допускает продолжение; если листинг разрывается, «Продолжение листинга А.N» не обязательно, но номер сохраняется. Ссылки на листинги в тексте обязательны хотя бы один раз на каждый.
