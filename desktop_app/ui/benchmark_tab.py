"""Вкладка лаборатории экспериментов с графиками matplotlib."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib
matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from PySide6.QtWidgets import (  # noqa: E402
    QCheckBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from core_engine import benchmarks  # noqa: E402


class BenchmarkTab(QWidget):
    """Три графика: ошибка MinHash vs M, LSH vs перебор, S-кривая LSH."""

    def __init__(self, controller) -> None:
        super().__init__()
        self.controller = controller
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        self.text_edit = QLineEdit()
        self.text_edit.setPlaceholderText("Исходный текст для синтетических мутаций")
        layout.addWidget(self.text_edit)

        params_box = QGroupBox("Гиперпараметры")
        form = QFormLayout(params_box)
        self.k_spin = QSpinBox(); self.k_spin.setRange(1, 20); self.k_spin.setValue(3)
        self.m_spin = QSpinBox(); self.m_spin.setRange(16, 1024); self.m_spin.setValue(128)
        self.b_spin = QSpinBox(); self.b_spin.setRange(1, 128); self.b_spin.setValue(16)
        self.r_spin = QSpinBox(); self.r_spin.setRange(1, 128); self.r_spin.setValue(8)
        self.seed_spin = QSpinBox(); self.seed_spin.setRange(0, 9999); self.seed_spin.setValue(42)
        self.chars_check = QCheckBox("по символам")
        form.addRow("k (шинг)", self.k_spin)
        form.addRow("M", self.m_spin)
        form.addRow("Bands b", self.b_spin)
        form.addRow("Rows r", self.r_spin)
        form.addRow("seed", self.seed_spin)
        form.addRow("", self.chars_check)
        layout.addWidget(params_box)

        self.run_btn = QPushButton("Запустить эксперимент")
        self.run_btn.clicked.connect(self.run_benchmark)
        layout.addWidget(self.run_btn)
        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        # Три вкладки с графиками (matplotlib FigureCanvasQTAgg).
        self.charts = QTabWidget()
        self.fig_error, self.canvas_error = self._make_canvas()
        self.fig_time, self.canvas_time = self._make_canvas()
        self.fig_scurve, self.canvas_scurve = self._make_canvas()
        self.charts.addTab(self.canvas_error, "Ошибка MinHash vs M")
        self.charts.addTab(self.canvas_time, "LSH vs перебор")
        self.charts.addTab(self.canvas_scurve, "S-кривая LSH")
        layout.addWidget(self.charts, stretch=1)

    def _make_canvas(self):
        figure = Figure(figsize=(6, 4))
        canvas = FigureCanvasQTAgg(figure)
        return figure, canvas

    def run_benchmark(self) -> None:
        text = self.text_edit.text().strip()
        if not text:
            self.status_label.setText("Введите исходный текст.")
            return
        params = {"k": self.k_spin.value(), "num_perm": self.m_spin.value(),
                  "bands": self.b_spin.value(), "rows": self.r_spin.value(),
                  "seed": self.seed_spin.value(), "by_chars": self.chars_check.isChecked()}
        self.status_label.setText("Эксперимент идёт (может занять до минуты)...")
        result = self.controller.run_benchmark(text, params)
        if result is None:
            self.status_label.setText("Ошибка эксперимента, см. лог.")
            return
        self.status_label.setText("Готово.")
        self._plot_error(result["minhash_error"])
        self._plot_time(result["lsh_vs_bruteforce"])
        self._plot_scurve(result["s_curve"])

    def _plot_error(self, rows) -> None:
        self.fig_error.clear()
        ax = self.fig_error.add_subplot(111)
        ms = [r["m"] for r in rows]
        ax.plot(ms, [r["abs_error"] for r in rows], marker="o", label="|J_exact − J_minhash|")
        ax.plot(ms, [r["theoretical_bound"] for r in rows], "--",
                label="Порог 1/√M")
        ax.set_xlabel("Число хеш-функций M")
        ax.set_ylabel("Абсолютная погрешность")
        ax.legend()
        self.canvas_error.draw_idle()

    def _plot_time(self, rows) -> None:
        self.fig_time.clear()
        ax = self.fig_time.add_subplot(111)
        sizes = [r["corpus_size"] for r in rows]
        ax.plot(sizes, [r["lsh_time_ms"] for r in rows], marker="o", label="LSH")
        ax.plot(sizes, [r["bruteforce_time_ms"] for r in rows], marker="s", label="Полный перебор")
        ax.set_xlabel("Размер базы документов")
        ax.set_ylabel("Время, мс")
        ax.legend()
        self.canvas_time.draw_idle()

    def _plot_scurve(self, curves: dict) -> None:
        self.fig_scurve.clear()
        ax = self.fig_scurve.add_subplot(111)
        for label, points in curves.items():
            ax.plot([p["s"] for p in points], [p["p"] for p in points], label=label)
        ax.set_xlabel("Сходство Жаккарда s")
        ax.set_ylabel("Вероятность коллизии P")
        ax.set_ylim(0, 1.02)
        ax.legend()
        self.canvas_scurve.draw_idle()
