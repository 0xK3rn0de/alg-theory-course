"""Вкладка сравнения двух текстов с подсветкой Рабина–Карпа."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor, QTextDocument
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
    QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

MARK_COLOR = QColor("#ffd6de")
MARK_TEXT_COLOR = QColor("#7a0022")


class CompareTab(QWidget):
    """Антиплагиат-инспектор: метрики + side-by-side подсветка."""

    def __init__(self, controller) -> None:
        super().__init__()
        self.controller = controller  # MainWindow: даёт api/local и подсветку
        self._documents = {}          # id -> документ из базы
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Панель ввода: два текста, выбор файла и загрузка документа из базы.
        input_grid = QGridLayout()
        self.source_edit = QPlainTextEdit()
        self.source_edit.setPlaceholderText("Исходный текст")
        self.target_edit = QPlainTextEdit()
        self.target_edit.setPlaceholderText("Проверяемый текст")
        self.source_combo = QComboBox()
        self.target_combo = QComboBox()
        input_grid.addWidget(QLabel("Источник"), 0, 0)
        input_grid.addWidget(QLabel("Проверяемый"), 0, 1)
        input_grid.addLayout(
            self._build_source_row(self.source_edit, self.source_combo, "источника"), 1, 0)
        input_grid.addLayout(
            self._build_source_row(self.target_edit, self.target_combo, "проверяемого"), 1, 1)
        input_grid.addWidget(self.source_edit, 2, 0)
        input_grid.addWidget(self.target_edit, 2, 1)
        layout.addLayout(input_grid)

        params_box = QGroupBox("Гиперпараметры")
        form = QFormLayout(params_box)
        self.k_spin = QSpinBox(); self.k_spin.setRange(1, 20); self.k_spin.setValue(3)
        self.m_spin = QSpinBox(); self.m_spin.setRange(16, 1024); self.m_spin.setValue(128)
        self.w_spin = QSpinBox(); self.w_spin.setRange(2, 64); self.w_spin.setValue(8)
        self.chars_check = QCheckBox("по символам")
        form.addRow("k (шинг)", self.k_spin)
        form.addRow("M (хеш-функций)", self.m_spin)
        form.addRow("Окно Рабина–Карпа W", self.w_spin)
        form.addRow("", self.chars_check)
        layout.addWidget(params_box)

        self.compare_btn = QPushButton("Сравнить")
        self.compare_btn.clicked.connect(self.run_compare)
        layout.addWidget(self.compare_btn)
        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        # Сводная таблица метрик.
        self.metrics_table = QTableWidget(6, 2)
        self.metrics_table.setHorizontalHeaderLabels(["Метрика", "Значение"])
        self.metrics_table.horizontalHeader().setStretchLastSection(True)
        self.metrics_table.verticalHeader().setVisible(False)
        labels = ["Exact Jaccard", "MinHash Jaccard", "Абсолютная погрешность",
                  "SimHash Hamming Distance", "SimHash схожесть",
                  "Время всего, мс"]
        for row, name in enumerate(labels):
            item = QTableWidgetItem(name)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            self.metrics_table.setItem(row, 0, item)
            value_item = QTableWidgetItem("—")
            value_item.setFlags(value_item.flags() & ~Qt.ItemIsEditable)
            self.metrics_table.setItem(row, 1, value_item)
        layout.addWidget(self.metrics_table)

        # Side-by-side просмотр.
        panes = QHBoxLayout()
        self.source_view = QPlainTextEdit(); self.source_view.setReadOnly(True)
        self.target_view = QPlainTextEdit(); self.target_view.setReadOnly(True)
        panes.addWidget(QLabel("Источник"))
        panes.addWidget(self.source_view)
        panes.addWidget(QLabel("Проверяемый"))
        panes.addWidget(self.target_view)
        layout.addLayout(panes)

    def _build_source_row(self, edit, combo, what: str) -> QHBoxLayout:
        """Строка управления текстовым полем: файл, список документов базы, вставка."""
        row = QHBoxLayout()
        file_btn = QPushButton("Выбрать файл…")
        file_btn.setToolTip("Загрузить текст из файла .txt или .md в кодировке UTF-8")
        file_btn.clicked.connect(lambda: self.pick_file(edit, what))
        combo.setMinimumWidth(220)
        combo.setToolTip("Документы из базы (доступны при запущенном сервере)")
        from_db_btn = QPushButton("Из базы")
        from_db_btn.setToolTip("Вставить текст выбранного документа из базы")
        from_db_btn.clicked.connect(lambda: self.insert_from_db(combo, edit))
        row.addWidget(file_btn)
        row.addWidget(combo, stretch=1)
        row.addWidget(from_db_btn)
        return row

    def pick_file(self, edit, what: str) -> None:
        """Выбор файла .txt/.md и загрузка его текста в поле."""
        path, _ = QFileDialog.getOpenFileName(
            self, f"Выбрать файл {what}", "", "Текстовые файлы (*.txt *.md)")
        if path:
            self.load_file(edit, path)

    def load_file(self, edit, path: str) -> bool:
        """Чтение файла в UTF-8 в текстовое поле. False — при ошибке чтения."""
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            QMessageBox.warning(self, "Ошибка файла",
                                f"Не удалось прочитать файл {path}:\n{exc}")
            return False
        edit.setPlainText(text)
        self.status_label.setText(f"Загружен файл: {path}")
        return True

    def refresh_documents(self) -> None:
        """Перечитать список документов базы и заполнить оба выпадающих списка."""
        docs = self.controller.fetch_documents()
        for combo in (self.source_combo, self.target_combo):
            combo.clear()
        if docs is None:
            self._documents = {}
            for combo in (self.source_combo, self.target_combo):
                combo.addItem("сервер недоступен", None)
            self.status_label.setText(
                "Сервер недоступен: список документов не получен. "
                "Доступны файлы и ввод текста вручную.")
            return
        self._documents = {doc["id"]: doc for doc in docs}
        for combo in (self.source_combo, self.target_combo):
            if not docs:
                combo.addItem("база пуста", None)
                continue
            for doc in docs:
                combo.addItem(f"{doc['title']} (#{doc['id']})", doc["id"])
        self.status_label.setText(f"Документов в базе: {len(docs)}")

    def insert_from_db(self, combo, edit) -> None:
        """Вставить текст выбранного в списке документа в текстовое поле."""
        if not self._documents:
            self.refresh_documents()
        doc_id = combo.currentData()
        if doc_id is None:
            self.status_label.setText("Документ не выбран (база пуста или сервер недоступен).")
            return
        doc = self._documents.get(doc_id)
        if doc is None:
            self.status_label.setText("Документ не найден, обновите список.")
            return
        edit.setPlainText(doc["content"])
        self.status_label.setText(f"Вставлен документ «{doc['title']}» (#{doc_id})")


    def run_compare(self) -> None:
        source = self.source_edit.toPlainText().strip()
        target = self.target_edit.toPlainText().strip()
        if not source or not target:
            self.status_label.setText("Нужны оба текста.")
            return
        params = {"k": self.k_spin.value(), "num_perm": self.m_spin.value(),
                  "rk_window": self.w_spin.value(), "by_chars": self.chars_check.isChecked()}
        result = self.controller.compare_texts(source, target, params)
        if result is None:
            self.status_label.setText("Ошибка сравнения, см. лог.")
            return

        self.status_label.setText("Готово.")
        rows = [result["exact_jaccard"], result["minhash_jaccard"],
                result["abs_error"], result["simhash_hamming_distance"],
                result["simhash_similarity"],
                result.get("timings_ms", {}).get("total", 0.0)]
        for row, value in enumerate(rows):
            text = f"{value:.4f}" if isinstance(value, float) else str(value)
            self.metrics_table.item(row, 1).setText(text)

        spans = result["matched_spans"]
        self._set_highlighted(self.source_view, source, spans, "source")
        self._set_highlighted(self.target_view, target, spans, "target")

    def _set_highlighted(self, view: QPlainTextEdit, text: str, spans, side: str) -> None:
        """Подсветка совпадений через QTextCharFormat (QSyntaxHighlighter-стиль)."""
        view.setPlainText(text)
        fmt = QTextCharFormat()
        fmt.setBackground(MARK_COLOR)
        fmt.setForeground(MARK_TEXT_COLOR)
        bounds = sorted((int(s[f"{side}_start"]), int(s[f"{side}_end"]) + 1) for s in spans)
        cursor = view.textCursor()
        doc = view.document()
        for start, end in bounds:
            if start < 0 or end > doc.characterCount():
                continue
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(fmt)
