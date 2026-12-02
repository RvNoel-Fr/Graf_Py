"""Point d'entrée de l'application Graf_Py."""

from __future__ import annotations

from pathlib import Path
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from ui_main import MainWindow


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("Graf_Py")
    app.setOrganizationName("Graf_Py")
    app.setFont(QFont("Segoe UI", 10))

    initial_csv = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    window = MainWindow(initial_csv=initial_csv)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
