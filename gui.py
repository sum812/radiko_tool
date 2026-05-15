#!/usr/bin/env python3
"""
Radiko Tool - GUI entry point (PySide6).

Run:
    python gui.py
"""

import sys
from pathlib import Path

# Đảm bảo src/ và gui_app/ import được
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication

from gui_app.main_window import MainWindow


_APP_STYLESHEET = """
QGroupBox {
    font-weight: bold;
    margin-top: 14px;
    padding-top: 10px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 8px;
}
QPushButton {
    padding: 6px 12px;
    min-width: 30px;
    min-height: 22px;
}
QTabBar::tab {
    padding: 6px 14px;
    min-width: 70px;
}
QLineEdit, QComboBox {
    padding: 4px 6px;
    min-height: 24px;
}
QSpinBox {
    padding: 4px 6px;
    min-height: 24px;
    min-width: 110px;
}
QListWidget {
    min-height: 80px;
}
"""


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Radiko Tool")
    app.setOrganizationName("RadikoTool")
    app.setStyleSheet(_APP_STYLESHEET)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
