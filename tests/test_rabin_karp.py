"""Тесты алгоритма Рабина–Карпа: точность поиска, отсутствие ложных срабатываний."""
import pytest

from core_engine import rabin_karp


class TestRabinKarp:
    def test_finds_all_occurrences(self):
        source = "абаб абаб"
        target = "абабаб"
        spans = rabin_karp.rabin_karp_search(source, target, window=4)
        # Окна "абаб" на позициях 0 и 2 сливаются в один интервал target 0..5.
        assert len(spans) == 1
        assert spans[0].target_start == 0
        assert spans[0].target_end == 5

    def test_no_false_positives(self, text_a, text_b):
        """Las Vegas: каждое найденное совпадение подтверждено посимвольно."""
        spans = rabin_karp.rabin_karp_search(text_a, text_b, window=8)
        for span in spans:
            frag_src = text_a[span.source_start:span.source_end + 1].lower()
            frag_tgt = text_b[span.target_start:span.target_end + 1].lower()
            assert frag_src == frag_tgt

    def test_exact_substring_found(self, text_a, text_b, borrowed):
        """Заимствованная фраза из text_a в text_b попадает в интервалы подсветки."""
        spans = rabin_karp.rabin_karp_search(text_a, text_b, window=8)
        target_lower = text_b.lower()
        for span in spans:
            frag = text_b[span.target_start:span.target_end + 1].lower()
            assert frag in target_lower
        start = target_lower.find(borrowed.lower()[:12])
        assert start >= 0
        covered = [(s.target_start, s.target_end) for s in spans]
        assert any(s <= start and e >= start + len(borrowed[:12]) - 1 for s, e in covered)

    def test_borrowed_fragment_covered(self, text_a, text_b):
        """Найденные интервалы покрывают заимствованную фразу в target."""
        spans = rabin_karp.rabin_karp_search(text_a, text_b, window=8)
        target_lower = text_b.lower()
        start = target_lower.find("кошка сидит")
        assert start >= 0  # заимствованная фраза присутствует в target
        covered = [(s.target_start, s.target_end) for s in spans]
        assert any(s <= start and e >= start + 12 for s, e in covered)

    def test_no_common_substrings(self):
        spans = rabin_karp.rabin_karp_search("абвгдежзи", "клмнопрст", window=3)
        assert spans == []

    def test_identical_texts_full_coverage(self, text_a):
        spans = rabin_karp.rabin_karp_search(text_a, text_a, window=8)
        assert spans
        # Единый интервал покрывает весь текст.
        assert spans[0].target_start == 0
        assert spans[0].target_end == len(text_a) - 1

    def test_identical_multiline_text_covers_both_sides(self):
        """Регресс: при повторяющихся шингах интервал в источнике не «замирал».

        Раньше при сравнении многоабзацного текста с самим собой источник
        покрывался лишь наполовину (795 символов -> интервал 0..383).
        """
        text = ("Городской транспорт играет ключевую роль в жизни мегаполиса. "
                "Метро и автобусы перевозят пассажиров.\n\n"
                "Эффективность перевозок зависит от расписаний и пересадок. "
                "Электронные билеты позволяют планировать маршрут.\n\n"
                "Экологический аспект также важен: транспорт не даёт выхлопных газов. "
                "Перевод автопарка на электробусы требует инвестиций.")
        spans = rabin_karp.rabin_karp_search(text, text, window=8)
        assert len(spans) == 1
        span = spans[0]
        assert (span.target_start, span.target_end) == (0, len(text) - 1)
        assert (span.source_start, span.source_end) == (0, len(text) - 1)
        assert rabin_karp.matched_ratio(text, spans, "target") == 1.0
        assert rabin_karp.matched_ratio(text, spans, "source") == 1.0

    def test_repeated_shingles_do_not_truncate_highlight(self):
        """Повторяющиеся 8-граммы не должны обрывать подсветку."""
        block = "кошка сидит на ковре и смотрит в окно"
        text = " ".join([block] * 4)
        spans = rabin_karp.rabin_karp_search(text, text, window=8)
        assert rabin_karp.matched_ratio(text, spans, "target") == 1.0
        assert spans[-1].target_end == len(text) - 1

    def test_highlight_never_exceeds_real_matches(self):
        """Каждый подсвеченный символ цели подтверждён точным совпадением окна."""
        window = 8
        source = ("Кошка сидит на ковре и смотрит в окно. За окном идёт дождь. "
                  "Собака спит у двери и видит сны о костях.")
        target = ("Кошка сидит на ковре и смотрит в окно. За окном светит солнце. "
                  "Собака спит у двери.")
        spans = rabin_karp.rabin_karp_search(source, target, window=window)

        positions = {}
        for i in range(len(source) - window + 1):
            h = rabin_karp.polynomial_hash(source[i:i + window])
            positions.setdefault(h, []).append(i)
        real = [False] * len(target)
        for j in range(len(target) - window + 1):
            piece = target[j:j + window]
            for p in positions.get(rabin_karp.polynomial_hash(piece), []):
                if source[p:p + window] == piece:
                    for k in range(j, j + window):
                        real[k] = True
                    break
        for span in spans:
            for k in range(span.target_start, span.target_end + 1):
                assert real[k], f"символ {k} подсвечен без реального совпадения"

    def test_empty_texts(self):
        assert rabin_karp.rabin_karp_search("", "текст", window=4) == []
        assert rabin_karp.rabin_karp_search("текст", "", window=4) == []

    def test_window_longer_than_text(self):
        assert rabin_karp.rabin_karp_search("коротко", "текст", window=20) == []

    def test_invalid_window(self):
        with pytest.raises(ValueError):
            rabin_karp.rabin_karp_search("а", "б", window=0)

    def test_case_insensitive_by_default(self):
        source = "КОШКА СИДИТ"
        target = "кошка сидит на ковре"
        spans = rabin_karp.rabin_karp_search(source, target, window=6)
        assert spans

    def test_case_sensitive_mode(self):
        source = "КОШКА СИДИТ"
        target = "кошка сидит на ковре"
        spans = rabin_karp.rabin_karp_search(source, target, window=6, case_sensitive=True)
        assert spans == []

    def test_matched_ratio_bounds(self, text_a, text_b):
        spans = rabin_karp.rabin_karp_search(text_a, text_b, window=8)
        ratio = rabin_karp.matched_ratio(text_b, spans)
        assert 0.0 <= ratio <= 1.0

    def test_polynomial_hash_stability(self):
        assert rabin_karp.polynomial_hash("тест") == rabin_karp.polynomial_hash("тест")
        assert rabin_karp.polynomial_hash("тест") != rabin_karp.polynomial_hash("тесто")

    def test_mutation_detection(self, text_a):
        """Копипаст-мутация: заимствованный кусок находится в мутированном тексте."""
        from core_engine.benchmarks import generate_mutations
        mutations = generate_mutations(text_a, seed=42)
        copy_mutation = next(m for m in mutations if m["type"].startswith("copy_paste"))
        spans = rabin_karp.rabin_karp_search(text_a, copy_mutation["text"], window=8)
        assert spans
        ratio = rabin_karp.matched_ratio(copy_mutation["text"], spans)
        assert ratio > 0.5  # копипаст 10–90% текста — покрытие существенное
