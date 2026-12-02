"""Point d'entrée de l'application Graf_Py."""

from __future__ import annotations

from pathlib import Path
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication

from ui_main import MainWindow


def _resource_path(filename: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    candidate = base / filename
    if candidate.exists():
        return candidate
    return Path(__file__).resolve().parent / filename


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        import numpy as np
        from analysis import compute_trendline

        t = np.linspace(0.0, 100.0, 50)
        y = 80.0 + (20.0 - 80.0) * np.exp(-t / 15.0)
        res = compute_trendline("SelfTest", t, y, "time_constant", x_unit="s")
        assert res.tau is not None and abs(res.tau - 15.0) < 1e-2, f"Bad tau: {res.tau}"
        return 0

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("Graf_Py")
    app.setOrganizationName("Graf_Py")
    app.setFont(QFont("Segoe UI", 10))

    icon_path = _resource_path("app_icon.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    initial_csv = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    window = MainWindow(initial_csv=initial_csv)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
