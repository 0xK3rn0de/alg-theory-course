

class ApiError(Exception):
    """Ошибка ответа API."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(f"HTTP {status_code}: {message}")
        self.status_code = status_code
        self.message = message
"""Вкладка поиска дубликатов по базе через LSH и полный перебор."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)


class CorpusTab(QWidget):
    """Поиск похожих документов: LSH против O(N) перебора со временем."""

    def __init__(self, controller) -> None:
        super().__init__()
        self.controller = controller
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        self.text_edit = QLineEdit()
        self.text_edit.setPlaceholderText("Текст для поиска дубликатов")
        layout.addWidget(self.text_edit)

        params_box = QGroupBox("Гиперпараметры")
        form = QFormLayout(params_box)
        self.k_spin = QSpinBox(); self.k_spin.setRange(1, 20); self.k_spin.setValue(3)
        self.m_spin = QSpinBox(); self.m_spin.setRange(16, 1024); self.m_spin.setValue(128)
        self.b_spin = QSpinBox(); self.b_spin.setRange(1, 128); self.b_spin.setValue(16)
        self.r_spin = QSpinBox(); self.r_spin.setRange(1, 128); self.r_spin.setValue(8)
        self.chars_check = QCheckBox("по символам")
        form.addRow("k (шинг)", self.k_spin)
        form.addRow("M (хеш-функций)", self.m_spin)
        form.addRow("Bands b", self.b_spin)
        form.addRow("Rows r", self.r_spin)
        form.addRow("", self.chars_check)
        layout.addWidget(params_box)

        self.search_btn = QPushButton("Найти дубликаты")
        self.search_btn.clicked.connect(self.run_search)
        layout.addWidget(self.search_btn)
        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        tables_row = QHBoxLayout()
        for title in ("Через LSH (кандидаты)", "Полный перебор O(N)"):
            box = QGroupBox(title)
            inner = QVBoxLayout(box)
            time_label = QLabel("Время, мс: —")
            table = QTableWidget(0, 3)
            table.setHorizontalHeaderLabels(["ID", "Название", "Схожесть"])
            table.horizontalHeader().setStretchLastSection(True)
            table.verticalHeader().setVisible(False)
            inner.addWidget(time_label)
            inner.addWidget(table)
            tables_row.addWidget(box)
            if title.startswith("Через LSH"):
                self.lsh_time, self.lsh_table = time_label, table
            else:
                self.bf_time, self.bf_table = time_label, table
        layout.addLayout(tables_row)

    def run_search(self) -> None:
        query = self.text_edit.text().strip()
        if not query:
            self.status_label.setText("Введите текст запроса.")
            return
        params = {"k": self.k_spin.value(), "num_perm": self.m_spin.value(),
                  "bands": self.b_spin.value(), "rows": self.r_spin.value(),
                  "by_chars": self.chars_check.isChecked()}
        result = self.controller.search_duplicates(query, params)
        if result is None:
            self.status_label.setText("Ошибка поиска (нет сервера и база локально недоступна).")
            return

        self.status_label.setText("Готово.")
        lsh = result["lsh"]
        bf = result["bruteforce"]
        self.lsh_time.setText(f"Время, мс: {lsh['time_ms']:.2f} (кандидатов: {len(lsh['candidates'])})")
        self.bf_time.setText(f"Время, мс: {bf['time_ms']:.2f} (в базе: {result['corpus_size']})")
        self._fill_table(self.lsh_table, lsh["results"])
        self._fill_table(self.bf_table, bf["results"])

    def _fill_table(self, table: QTableWidget, rows) -> None:
        top = rows[:10]
        table.setRowCount(len(top))
        for i, row in enumerate(top):
            for col, value in enumerate((row["doc_id"], row.get("title", ""), f"{row['score']:.3f}")):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                table.setItem(i, col, item)
