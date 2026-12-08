"""Главное окно Desktop-приложения: вкладки, контроллер API/локальное ядро."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import (  # noqa: E402
    QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPushButton, QSpinBox, QTabWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from PySide6.QtCore import Qt  # noqa: E402

from core_engine import benchmarks  # noqa: E402
from desktop_app.api_client import ApiClient, ApiError  # noqa: E402
from desktop_app.local_engine import LocalEngine  # noqa: E402
from desktop_app.ui.benchmark_tab import BenchmarkTab  # noqa: E402
from desktop_app.ui.compare_tab import CompareTab  # noqa: E402
from desktop_app.ui.corpus_tab import CorpusTab  # noqa: E402
from desktop_app.ui.logs_tab import LogsTab  # noqa: E402


class MainWindow(QMainWindow):
    """Главное окно: база документов, сравнение, поиск, эксперименты."""

    def __init__(self, base_url: str = None) -> None:
        super().__init__()
        if base_url is None:
            from desktop_app.api_client import DEFAULT_BASE_URL
            base_url = DEFAULT_BASE_URL
        self.setWindowTitle("Детектор плагиата — Desktop")
        self.resize(1100, 750)

        self.api = ApiClient(base_url)
        self.local = LocalEngine()
        self.server_online = self._check_server()

        self.tabs = QTabWidget()
        self.documents_tab = self._build_documents_tab()
        self.compare_tab = CompareTab(self)
        self.corpus_tab = CorpusTab(self)
        self.benchmark_tab = BenchmarkTab(self)
        self.logs_tab = LogsTab(self)
        self.tabs.addTab(self.documents_tab, "Документы")
        self.tabs.addTab(self.compare_tab, "Сравнение")
        self.tabs.addTab(self.corpus_tab, "Поиск по базе")
        self.tabs.addTab(self.benchmark_tab, "Эксперименты")
        self.tabs.addTab(self.logs_tab, "Журнал")
        self.setCentralWidget(self.tabs)
        # При переходе на вкладку сравнения обновляем список документов базы.
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.compare_tab.refresh_documents()

        self.statusBar().showMessage(
            "Сервер: " + (base_url if self.server_online else "недоступен — режим локального ядра"))

    def _on_tab_changed(self, index: int) -> None:
        """Обновление данных при открытии вкладок «Сравнение» и «Журнал»."""
        widget = self.tabs.widget(index)
        if widget is self.compare_tab:
            self.compare_tab.refresh_documents()
        elif widget is self.logs_tab:
            self.logs_tab.refresh_logs()

    def fetch_logs(self):
        """Список записей журнала с сервера или None, если сервер недоступен."""
        if not self.server_online:
            return None
        try:
            return self.api.list_logs()
        except ApiError as exc:
            self.statusBar().showMessage(f"Ошибка API: {exc}")
            return None

    def clear_logs(self) -> None:
        """Очистить серверный журнал при наличии подключения."""
        if not self.server_online:
            return
        try:
            self.api.clear_logs()
        except ApiError as exc:
            self.statusBar().showMessage(f"Ошибка API: {exc}")

    def fetch_documents(self):
        """Список документов базы для выпадающих списков или None, если сервера нет."""
        if not self.server_online:
            return None
        try:
            return self.api.list_documents()
        except ApiError as exc:
            self.statusBar().showMessage(f"Ошибка API: {exc}")
            return None

    def _check_server(self) -> bool:
        try:
            self.api.list_documents()
            return True
        except Exception:
            return False

    # ---------- Вкладка «Документы» ----------

    def _build_documents_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        form_box = QGroupBox("Загрузка документа")
        form = QFormLayout(form_box)
        self.title_edit = QLineEdit()
        self.content_edit = QLineEdit()
        self.content_edit.setPlaceholderText("Текст вручную или выберите файл .txt/.md")
        self.k_spin = QSpinBox(); self.k_spin.setRange(1, 20); self.k_spin.setValue(3)
        file_btn = QPushButton("Выбрать файл...")
        file_btn.clicked.connect(self.pick_file)
        upload_btn = QPushButton("Загрузить и проиндексировать")
        upload_btn.clicked.connect(self.upload_document)
        form.addRow("Название", self.title_edit)
        form.addRow("Текст", self.content_edit)
        file_row = QHBoxLayout()
        file_row.addWidget(file_btn)
        form.addRow("", file_row)
        form.addRow("k (шинг)", self.k_spin)
        form.addRow("", upload_btn)
        layout.addWidget(form_box)

        self.docs_table = QTableWidget(0, 4)
        self.docs_table.setHorizontalHeaderLabels(["ID", "Название", "Шинг", "Длина"])
        self.docs_table.horizontalHeader().setStretchLastSection(True)
        self.docs_table.verticalHeader().setVisible(False)
        layout.addWidget(self.docs_table)

        delete_btn = QPushButton("Удалить выбранный")
        delete_btn.clicked.connect(self.delete_document)
        layout.addWidget(delete_btn)

        self.refresh_documents()
        return widget

    def pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Выбрать файл", "",
                                              "Текстовые файлы (*.txt *.md)")
        if not path:
            return
        try:
            self.content_edit.setPlainText(Path(path).read_text(encoding="utf-8"))
            if not self.title_edit.text():
                self.title_edit.setText(Path(path).stem)
        except (OSError, UnicodeDecodeError) as exc:
            QMessageBox.warning(self, "Ошибка файла", f"Не удалось прочитать файл: {exc}")

    def upload_document(self) -> None:
        title = self.title_edit.text().strip()
        content = self.content_edit.toPlainText() if hasattr(
            self.content_edit, "toPlainText") else self.content_edit.text()
        content = content.strip()
        if not title or not content:
            QMessageBox.warning(self, "Проверка", "Нужны название и текст.")
            return
        if not self.server_online:
            QMessageBox.warning(self, "Нет сервера",
                                "Для загрузки в базу PostgreSQL нужен запущенный Django-сервер.\n"
                                "Запустите docker compose up или manage.py runserver.")
            return
        try:
            doc = self.api.upload_document(title, content, self.k_spin.value())
            self.statusBar().showMessage(f"Документ #{doc['id']} проиндексирован.")
            self.title_edit.clear()
            self.content_edit.clear()
            self.refresh_documents()
        except ApiError as exc:
            QMessageBox.critical(self, "Ошибка API", str(exc))

    def delete_document(self) -> None:
        row = self.docs_table.currentRow()
        if row < 0:
            return
        doc_id = int(self.docs_table.item(row, 0).text())
        if not self.server_online:
            QMessageBox.warning(self, "Нет сервера", "Удаление требует запущенного сервера.")
            return
        try:
            self.api.delete_document(doc_id)
            self.refresh_documents()
        except ApiError as exc:
            QMessageBox.critical(self, "Ошибка API", str(exc))

    def refresh_documents(self) -> None:
        self.docs_table.setRowCount(0)
        if not self.server_online:
            return
        try:
            docs = self.api.list_documents()
        except ApiError as exc:
            self.statusBar().showMessage(f"Ошибка API: {exc}")
            return
        self.docs_table.setRowCount(len(docs))
        for row, doc in enumerate(docs):
            for col, value in enumerate((doc["id"], doc["title"],
                                         doc.get("shingle_size", ""),
                                         len(doc.get("content", "")))):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.docs_table.setItem(row, col, item)

    # ---------- Контроллер для вкладок: API с фолбэком на локальное ядро ----------

    def compare_texts(self, source: str, target: str, params: dict):
        if self.server_online:
            try:
                return self.api.compare({
                    "source_text": source, "target_text": target,
                    "k": params["k"], "num_perm": params["num_perm"],
                    "rk_window": params["rk_window"],
                    "by_chars": params.get("by_chars", False), "save": True,
                })
            except ApiError as exc:
                self.statusBar().showMessage(f"API недоступен ({exc}); локальное ядро.")
        result = self.local.compare_texts(
            source, target, params["k"], params["num_perm"], params["rk_window"],
            params.get("by_chars", False))
        result["source_highlighted"] = self.local.highlighted_html(
            source, result["matched_spans"], "source")
        result["target_highlighted"] = self.local.highlighted_html(
            target, result["matched_spans"], "target")
        self.logs_tab.add_local_entry(
            f"Локальное сравнение: Jaccard={result['exact_jaccard']:.3f}, "
            f"MinHash={result['minhash_jaccard']:.3f}, Hamming={result['simhash_hamming_distance']}"
        )
        return result

    def search_duplicates(self, query: str, params: dict):
        if self.server_online:
            try:
                return self.api.search({
                    "text": query, "k": params["k"], "num_perm": params["num_perm"],
                    "bands": params["bands"], "rows": params["rows"],
                    "by_chars": params.get("by_chars", False),
                })
            except ApiError as exc:
                self.statusBar().showMessage(f"API недоступен ({exc}).")
        return None

    def run_benchmark(self, text: str, params: dict):
        """Эксперименты выполняются локально на core_engine (без сервера)."""
        try:
            res = benchmarks.run_full_benchmark(
                text, seed=params["seed"], k=params["k"],
                num_perm=params["num_perm"], bands=params["bands"], rows=params["rows"])
            self.logs_tab.add_local_entry(
                f"Локальный эксперимент (k={params['k']}, M={params['num_perm']}, "
                f"b={params['bands']}, r={params['rows']})"
            )
            return res
        except Exception as exc:  # noqa: BLE001
            self.statusBar().showMessage(f"Ошибка эксперимента: {exc}")
            return None
