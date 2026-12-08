"""Локальный движок: прямое подключение к core_engine, когда API недоступен."""
import sys
from pathlib import Path
from typing import Dict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core_engine import exact_jaccard, minhash, preprocessor, rabin_karp, simhash  # noqa: E402


class LocalEngine:
    """Фолбэк без сервера: сравнение текстов локально, без базы PostgreSQL."""

    def compare_texts(self, source_text: str, target_text: str,
                      k: int = 3, num_perm: int = 128, rk_window: int = 8,
                      by_chars: bool = False, seed: int = 42) -> Dict:
        exact_val = exact_jaccard.jaccard_from_texts(source_text, target_text, k, by_chars)
        minhash_val = minhash.minhash_jaccard(
            source_text, target_text, k=k, by_chars=by_chars,
            num_perm=num_perm, seed=seed)
        h1 = simhash.simhash_from_text(source_text, k, by_chars)
        h2 = simhash.simhash_from_text(target_text, k, by_chars)
        hamming = simhash.hamming_distance(h1, h2)
        spans = rabin_karp.rabin_karp_search(source_text, target_text, window=rk_window)
        return {
            "exact_jaccard": exact_val,
            "minhash_jaccard": minhash_val,
            "abs_error": abs(exact_val - minhash_val),
            "simhash_hamming_distance": hamming,
            "simhash_similarity": simhash.similarity(h1, h2),
            "matched_spans": [span._asdict() for span in spans],
            "timings_ms": {"total": 0.0, "minhash": 0.0},
            "params": {"k": k, "num_perm": num_perm, "rk_window": rk_window},
        }

    @staticmethod
    def highlighted_html(text: str, spans, side: str) -> str:
        """HTML с подсветкой: используем ту же логику, что и Web."""
        bounds = sorted((int(s[f"{side}_start"]), int(s[f"{side}_end"]) + 1) for s in spans)
        parts, pos = [], 0
        for start, end in bounds:
            if start < pos:
                continue
            parts.append(text[pos:start])
            parts.append(f'<span style="background-color:#ffd6de;color:#7a0022;">{text[start:end]}</span>')
            pos = end
        parts.append(text[pos:])
        return "".join(parts)
