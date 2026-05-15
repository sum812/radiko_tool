"""log_viewer.py - QPlainTextEdit với auto-scroll & color theo log level."""

import logging

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QPlainTextEdit


_LEVEL_COLORS = {
    logging.DEBUG: QColor("#888888"),
    logging.INFO: QColor("#dddddd"),
    logging.WARNING: QColor("#e6c200"),
    logging.ERROR: QColor("#ff6b6b"),
    logging.CRITICAL: QColor("#ff3030"),
}


class LogViewer(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setMaximumBlockCount(5000)  # giới hạn số dòng
        self.setStyleSheet(
            "QPlainTextEdit { background:#1e1e1e; color:#dddddd; "
            "font-family: 'JetBrains Mono','Consolas','Menlo',monospace; font-size:12px; }"
        )

    @Slot(str, int)
    def append_line(self, text: str, levelno: int = logging.INFO) -> None:
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        fmt = QTextCharFormat()
        fmt.setForeground(_LEVEL_COLORS.get(levelno, QColor("#dddddd")))
        cursor.setCharFormat(fmt)
        cursor.insertText(text + "\n")
        # Auto-scroll
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def clear_log(self) -> None:
        self.clear()
