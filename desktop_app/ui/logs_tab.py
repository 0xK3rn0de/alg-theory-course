"""Вкладка журнала действий: простой текстовый список с временем."""
from datetime import datetime
from typing import List

from PySide6.QtWidgets import (
    QHBoxLayout, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)


class LogsTab(QWidget):
    """Журнал действий в виде текстового списка с отметкой времени в начале строки."""

    def __init__(self, controller) -> None:
        super().__init__()
        self.controller = controller
        self._local_entries: List[str] = []
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        controls = QHBoxLayout()
        self.refresh_btn = QPushButton("Обновить")
        self.refresh_btn.clicked.connect(self.refresh_logs)
        self.clear_btn = QPushButton("Очистить")
        self.clear_btn.clicked.connect(self.clear_logs)
        controls.addWidget(self.refresh_btn)
        controls.addWidget(self.clear_btn)
        controls.addStretch()
        layout.addLayout(controls)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText("Журнал действий пока пуст.")
        layout.addWidget(self.log_view)

    def add_local_entry(self, message: str) -> None:
        """Добавить локальную запись с текущим временем (для автономного режима)."""
        stamp = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        self._local_entries.insert(0, f"[{stamp}] {message}")
        self.refresh_logs()

    def _format_server_time(self, iso_ts: str) -> str:
        try:
            dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00")).astimezone()
            return dt.strftime("%d.%m.%Y %H:%M:%S")
        except ValueError:
            return iso_ts

    def refresh_logs(self) -> None:
        """Обновить список записей с сервера или показать локальный журнал."""
        server_logs = self.controller.fetch_logs()
        if server_logs is not None:
            lines = [
                f"[{self._format_server_time(row['created_at'])}] {row['message']}"
                for row in server_logs
            ]
        else:
            lines = list(self._local_entries)
        self.log_view.setPlainText("\n".join(lines))

    def clear_logs(self) -> None:
        """Очистить журнал действий."""
        self.controller.clear_logs()
        self._local_entries.clear()
        self.refresh_logs()
