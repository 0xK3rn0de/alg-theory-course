"""Точка входа Desktop-приложения на PySide6.

Запуск из корня проекта:
    python desktop_app/main.py [URL сервера]

Пример:
    python desktop_app/main.py http://127.0.0.1:8000
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from desktop_app.api_client import DEFAULT_BASE_URL  # noqa: E402
from desktop_app.ui.main_window import MainWindow  # noqa: E402


def main() -> int:
    base_url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE_URL
    app = QApplication(sys.argv)
    window = MainWindow(base_url)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
