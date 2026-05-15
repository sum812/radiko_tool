"""
process_panel.py - Panel chính bên phải.

Bao gồm:
  - Hướng dẫn nhanh 5 bước (luôn hiển thị cho người dùng mới)
  - Ô dán URL + nút "Tạo video ngay" (làm thủ công)
  - Toggle "Tự động theo dõi" + nút "Lập lịch hệ thống (cron)" (làm tự động)
  - Thanh tiến trình (4 bước)
  - Log
  - Danh sách video đã tạo
"""

import logging
import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from channel import Channel
from pipeline import STEP_DOWNLOAD, STEP_THUMBNAIL, STEP_BGM, STEP_VIDEO, STEP_DONE
from .log_viewer import LogViewer
from .workers import MonitorWorker, ProcessWorker

logger = logging.getLogger("gui")


STEP_PROGRESS = {
    STEP_DOWNLOAD: 25,
    STEP_THUMBNAIL: 50,
    STEP_BGM: 75,
    STEP_VIDEO: 90,
    STEP_DONE: 100,
}

STEP_LABEL_VI = {
    STEP_DOWNLOAD: "Bước 1/4: Tải audio từ radiko",
    STEP_THUMBNAIL: "Bước 2/4: Tạo ảnh thumbnail",
    STEP_BGM: "Bước 3/4: Chọn & cắt nhạc nền",
    STEP_VIDEO: "Bước 4/4: Ghép video MP4",
    STEP_DONE: "Hoàn tất!",
}


def _open_in_explorer(path: Path) -> None:
    """Mở file/folder bằng file manager mặc định của hệ điều hành."""
    try:
        if platform.system() == "Windows":
            if path.is_dir():
                os.startfile(str(path))
            else:
                subprocess.Popen(["explorer", "/select,", str(path)])
        elif platform.system() == "Darwin":
            if path.is_dir():
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["open", "-R", str(path)])
        else:
            if path.is_dir():
                subprocess.Popen(["xdg-open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path.parent)])
    except Exception as e:
        logger.warning(f"Không mở được: {e}")


# ================================================================
# Dialog: Lệnh cron tự động
# ================================================================
class CronCommandDialog(QDialog):
    """Hiển thị lệnh crontab/Task Scheduler cho channel hiện tại."""

    def __init__(self, channel: Channel, parent=None):
        super().__init__(parent)
        self.channel = channel
        self.setWindowTitle("Lập lịch tự động (cron)")
        self.resize(720, 520)
        self._build_ui()

    def _build_ui(self):
        v = QVBoxLayout(self)

        intro = QLabel(
            "<b>Tự động chạy không cần mở app này</b><br>"
            "Cron (Linux/macOS) hoặc Task Scheduler (Windows) sẽ tự chạy lệnh dưới "
            "đây theo lịch bạn đặt — kể cả khi máy không mở GUI.<br>"
            "<i>Lưu ý: máy phải bật và có mạng vào thời điểm lịch chạy.</i>"
        )
        intro.setWordWrap(True)
        v.addWidget(intro)

        # Lệnh chạy
        project_dir = Path(__file__).resolve().parent.parent
        if platform.system() == "Windows":
            python_exec = project_dir / ".venv" / "Scripts" / "python.exe"
        else:
            python_exec = project_dir / ".venv" / "bin" / "python3"

        # Fallback nếu chưa có venv
        if not python_exec.exists():
            python_exec = Path(sys.executable)

        cmd = (
            f'"{python_exec}" "{project_dir / "main.py"}" '
            f'--channel {self.channel.slug} --monitor --once'
        )

        # Linux/macOS crontab line: mỗi giờ
        cron_line = f"0 * * * * cd \"{project_dir}\" && {cmd} >> \"{project_dir}/cron.log\" 2>&1"

        # Windows schtasks line
        schtasks_line = (
            f'schtasks /Create /SC HOURLY /TN "RadikoTool_{self.channel.slug}" '
            f'/TR "{cmd}" /F'
        )

        if platform.system() == "Windows":
            v.addWidget(QLabel("<b>Windows — Task Scheduler (chạy 1 lần/giờ):</b>"))
            v.addWidget(self._cmd_box(schtasks_line))
            v.addWidget(QLabel(
                "<b>Cách dùng:</b><br>"
                "1. Mở <b>Command Prompt as Administrator</b><br>"
                "2. Dán lệnh trên → Enter<br>"
                "3. Xem task: <code>schtasks /Query /TN RadikoTool_" + self.channel.slug + "</code><br>"
                "4. Xóa: <code>schtasks /Delete /TN RadikoTool_" + self.channel.slug + " /F</code>"
            ))
        else:
            v.addWidget(QLabel("<b>Linux/macOS — Crontab (chạy 1 lần/giờ):</b>"))
            v.addWidget(self._cmd_box(cron_line))
            v.addWidget(QLabel(
                "<b>Cách dùng:</b><br>"
                "1. Mở terminal, gõ: <code>crontab -e</code><br>"
                "2. Dán dòng trên vào cuối file → lưu<br>"
                "3. Xem cron đã set: <code>crontab -l</code><br>"
                "4. Xóa: <code>crontab -e</code> rồi xóa dòng đó<br><br>"
                "<b>Đổi tần suất:</b><br>"
                "• <code>0 * * * *</code> = mỗi giờ phút thứ 0<br>"
                "• <code>*/30 * * * *</code> = mỗi 30 phút<br>"
                "• <code>0 22 * * 2</code> = mỗi thứ 3 lúc 22:00 (tập radio mới hay được up lúc này)"
            ))

        # Nút copy
        btns = QDialogButtonBox(QDialogButtonBox.Close)
        btn_copy = QPushButton("📋 Copy lệnh")
        btn_copy.clicked.connect(
            lambda: QApplication.clipboard().setText(
                schtasks_line if platform.system() == "Windows" else cron_line
            )
        )
        btns.addButton(btn_copy, QDialogButtonBox.ActionRole)
        btns.rejected.connect(self.reject)
        v.addWidget(btns)

    def _cmd_box(self, text: str) -> QPlainTextEdit:
        box = QPlainTextEdit(text)
        box.setReadOnly(True)
        f = QFont("monospace")
        f.setStyleHint(QFont.Monospace)
        box.setFont(f)
        box.setFixedHeight(70)
        box.setStyleSheet("background:#1e1e1e; color:#dddddd;")
        return box


# ================================================================
# Process panel
# ================================================================
class ProcessPanel(QWidget):
    """Signal `channel_modified()` emit khi user toggle monitor."""

    channel_modified = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._channel: Channel | None = None
        self._process_worker: ProcessWorker | None = None
        self._monitor_worker: MonitorWorker | None = None
        self._build_ui()
        self.set_channel(None)

    # ---------------------------------------------------------------
    # UI
    # ---------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(4)

        # Header: tên channel + nút toggle hướng dẫn
        header = QHBoxLayout()
        self.lbl_channel = QLabel("(chưa chọn kênh)")
        self.lbl_channel.setStyleSheet("font-size:16px; font-weight:bold; padding:2px;")
        header.addWidget(self.lbl_channel, 1)

        self.btn_toggle_guide = QPushButton("▲ Ẩn hướng dẫn")
        self.btn_toggle_guide.setCheckable(True)
        self.btn_toggle_guide.setChecked(True)
        self.btn_toggle_guide.setFixedWidth(140)
        self.btn_toggle_guide.setToolTip("Bấm để ẩn/hiện hộp hướng dẫn")
        self.btn_toggle_guide.toggled.connect(self._on_toggle_guide)
        header.addWidget(self.btn_toggle_guide)
        root.addLayout(header)

        # --- Hướng dẫn nhanh (có thể thu gọn) ---
        self.guide_box = QGroupBox("Hướng dẫn nhanh")
        gv = QVBoxLayout(self.guide_box)
        gv.setContentsMargins(10, 8, 10, 8)
        gv.setSpacing(4)
        guide_text = QLabel(
            "<b>1.</b> Sidebar trái → <b>+ Thêm kênh</b><br>"
            "<b>2.</b> Tab <b>Đường dẫn</b> → copy nhạc nền (.mp3) vào 'Thư mục nhạc'<br>"
            "<b>3.</b> Tab <b>Radiko</b> → dán URL chương trình → bấm <b>Lưu</b> (Ctrl+S)<br>"
            "<b>4.</b> Dán URL <b>tập radio</b> vào ô bên dưới → bấm <b>Tạo video ngay</b><br>"
            "<b>5.</b> (tùy chọn) Bật <b>Theo dõi tự động</b> hoặc <b>Lập lịch hệ thống</b> "
            "để chạy tự động<br>"
            "<span style='color:#888'>URL tập: "
            "<code>https://radiko.jp/#!/ts/QRR/20260512220000</code> — "
            "lấy từ <a href='https://radiko.jp/'>radiko.jp</a></span>"
        )
        guide_text.setWordWrap(True)
        guide_text.setOpenExternalLinks(True)
        guide_text.setStyleSheet("padding:2px; font-size:12px;")
        guide_text.setMinimumHeight(130)
        gv.addWidget(guide_text)

        root.addWidget(self.guide_box)

        # --- Section: Làm thủ công ---
        manual_box = QGroupBox("Làm thủ công (dán URL từng tập)")
        mv = QVBoxLayout(manual_box)
        mv.setContentsMargins(8, 6, 8, 6)
        mv.setSpacing(4)

        url_row = QHBoxLayout()
        self.le_url = QLineEdit()
        self.le_url.setPlaceholderText("Dán URL tập radio vào đây — ví dụ: https://radiko.jp/#!/ts/QRR/20260512220000")
        self.le_url.setToolTip(
            "URL của 1 tập radio cụ thể.\n"
            "Cách lấy: mở radiko.jp → chọn chương trình → chọn tập → copy URL từ thanh địa chỉ trình duyệt."
        )
        self.btn_process = QPushButton("▶ Tạo video ngay")
        self.btn_process.setToolTip(
            "Tải audio → tạo thumbnail → chèn BGM → ghép video MP4.\n"
            "Có thể mất 5–30 phút tùy độ dài tập radio."
        )
        self.btn_process.setStyleSheet(
            "QPushButton { background:#2d8a4a; color:white; padding:6px 14px; font-weight:bold; }"
            "QPushButton:hover { background:#3aa85a; }"
            "QPushButton:disabled { background:#555; }"
        )
        self.btn_process.clicked.connect(self._on_process_clicked)
        url_row.addWidget(self.le_url, 1)
        url_row.addWidget(self.btn_process)
        mv.addLayout(url_row)

        root.addWidget(manual_box)

        # --- Section: Tự động ---
        auto_box = QGroupBox("Tự động (không cần dán URL)")
        av = QVBoxLayout(auto_box)
        av.setContentsMargins(8, 6, 8, 6)
        av.setSpacing(4)

        mon_row = QHBoxLayout()
        self.btn_monitor = QPushButton("🟢 Theo dõi tự động")
        self.btn_monitor.setCheckable(True)
        self.btn_monitor.setToolTip(
            "Bật/tắt theo dõi tự động trong khi app đang mở.\n"
            "Khoảng cách giữa các lần check chỉnh ở tab Radiko → 'Khoảng check'."
        )
        self.btn_monitor.clicked.connect(self._on_monitor_toggled)

        self.btn_cron = QPushButton("⏰ Lập lịch hệ thống (cron)")
        self.btn_cron.setToolTip(
            "Hiển thị lệnh cron / Task Scheduler để máy tự chạy theo lịch\n"
            "ngay cả khi app này không mở."
        )
        self.btn_cron.clicked.connect(self._show_cron_dialog)

        self.lbl_monitor_status = QLabel("Đang tắt")
        self.lbl_monitor_status.setStyleSheet("color:#888;")
        mon_row.addWidget(self.btn_monitor)
        mon_row.addWidget(self.btn_cron)
        mon_row.addWidget(self.lbl_monitor_status, 1)
        av.addLayout(mon_row)

        root.addWidget(auto_box)

        # --- Tiến trình (không bọc trong group, tiết kiệm không gian) ---
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("Đang chờ...")
        self.progress.setTextVisible(True)
        self.progress.setFixedHeight(22)
        root.addWidget(self.progress)

        # --- Splitter: Log + Outputs ---
        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter, 1)

        log_box = QGroupBox("Nhật ký")
        log_v = QVBoxLayout(log_box)
        log_v.setContentsMargins(6, 6, 6, 6)
        log_v.setSpacing(4)
        self.log = LogViewer()
        self.log.setMinimumHeight(220)
        log_v.addWidget(self.log)
        log_btn_row = QHBoxLayout()
        btn_clear = QPushButton("Xóa nhật ký")
        btn_clear.clicked.connect(self.log.clear_log)
        log_btn_row.addStretch()
        log_btn_row.addWidget(btn_clear)
        log_v.addLayout(log_btn_row)
        splitter.addWidget(log_box)

        hist_box = QGroupBox("Video đã tạo")
        hist_v = QVBoxLayout(hist_box)
        hist_v.setContentsMargins(6, 6, 6, 6)
        hist_v.setSpacing(4)
        hint = QLabel("<i>Double-click để mở vị trí file</i>")
        hint.setStyleSheet("color:#888; font-size:11px;")
        hist_v.addWidget(hint)
        self.list_outputs = QListWidget()
        self.list_outputs.setMinimumHeight(200)
        self.list_outputs.itemDoubleClicked.connect(self._on_output_double_clicked)
        hist_v.addWidget(self.list_outputs)
        hist_btn_row = QHBoxLayout()
        btn_refresh = QPushButton("↻ Làm mới")
        btn_refresh.clicked.connect(self.refresh_outputs)
        btn_open_dir = QPushButton("📂 Mở thư mục")
        btn_open_dir.clicked.connect(self._open_output_dir)
        hist_btn_row.addWidget(btn_refresh)
        hist_btn_row.addWidget(btn_open_dir)
        hist_btn_row.addStretch()
        hist_v.addLayout(hist_btn_row)
        splitter.addWidget(hist_box)

        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([600, 400])

    # ---------------------------------------------------------------
    # Channel binding
    # ---------------------------------------------------------------
    def set_channel(self, channel: Channel | None) -> None:
        if self._monitor_worker and self._monitor_worker.isRunning():
            self._stop_monitor(wait=True)

        self._channel = channel
        if channel is None:
            self.lbl_channel.setText("(chưa chọn kênh — bấm '+ Thêm kênh' ở sidebar trái)")
            self.setEnabled(False)
            self.list_outputs.clear()
            return

        self.setEnabled(True)
        self.lbl_channel.setText(f"📺 {channel.name}")
        self.refresh_outputs()

        monitor_on = channel.config.get("monitor", {}).get("enabled", False)
        self.btn_monitor.blockSignals(True)
        self.btn_monitor.setChecked(monitor_on)
        self.btn_monitor.blockSignals(False)
        self._update_monitor_label()

        if monitor_on:
            self._start_monitor()

    def refresh_outputs(self) -> None:
        self.list_outputs.clear()
        if not self._channel:
            return
        out_dir = Path(self._channel.config.get("paths", {}).get("output_dir", ""))
        if not out_dir.exists():
            return
        mp4s = sorted(out_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in mp4s:
            size_mb = p.stat().st_size / (1024 * 1024)
            mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            item = QListWidgetItem(f"{p.name}  —  {size_mb:.1f} MB  ({mtime})")
            item.setData(Qt.UserRole, str(p))
            self.list_outputs.addItem(item)

    # ---------------------------------------------------------------
    # Process URL
    # ---------------------------------------------------------------
    def _on_process_clicked(self) -> None:
        if not self._channel:
            return
        url = self.le_url.text().strip()
        if not url:
            QMessageBox.warning(
                self, "Thiếu URL",
                "Hãy dán URL của tập radio cần tạo video.\n\n"
                "URL có dạng:\nhttps://radiko.jp/#!/ts/QRR/20260512220000",
            )
            return
        if "radiko.jp" not in url:
            reply = QMessageBox.question(
                self, "URL có vẻ không đúng",
                f"URL bạn nhập không chứa 'radiko.jp':\n{url}\n\nVẫn tiếp tục?",
            )
            if reply != QMessageBox.Yes:
                return
        self._start_process(url)

    def _start_process(self, url: str) -> None:
        if self._process_worker and self._process_worker.isRunning():
            QMessageBox.information(
                self, "Đang bận",
                "Đang xử lý 1 URL khác. Hãy đợi xong rồi thử lại.",
            )
            return

        if not self._channel:
            return
        self._channel.ensure_dirs()

        overlay_path = self._channel.config.get("thumbnail", {}).get("overlay_image", "")
        overlay = Path(overlay_path) if overlay_path and Path(overlay_path).exists() else None

        self.btn_process.setEnabled(False)
        self.progress.setValue(0)
        self.progress.setFormat("Đang bắt đầu...")
        self.log.append_line(f"\n=== Xử lý URL: {url} ===", logging.INFO)

        self._process_worker = ProcessWorker(self._channel.config, url, overlay)
        self._process_worker.step_changed.connect(self._on_step_changed)
        self._process_worker.finished_ok.connect(self._on_process_ok)
        self._process_worker.finished_fail.connect(self._on_process_fail)
        self._process_worker.finished.connect(self._on_process_done)
        self._process_worker.start()

    @Slot(str, str)
    def _on_step_changed(self, step: str, _message: str) -> None:
        pct = STEP_PROGRESS.get(step, self.progress.value())
        label = STEP_LABEL_VI.get(step, step)
        self.progress.setValue(pct)
        self.progress.setFormat(f"{label}  ({pct}%)")

    @Slot(str)
    def _on_process_ok(self, output_path: str) -> None:
        self.progress.setValue(100)
        self.progress.setFormat("Hoàn tất ✓")
        QMessageBox.information(
            self, "Thành công",
            f"Đã tạo xong video:\n{output_path}\n\nDouble-click vào file ở danh sách 'Video đã tạo' để mở.",
        )
        self.refresh_outputs()

    @Slot(str)
    def _on_process_fail(self, msg: str) -> None:
        self.progress.setFormat("Thất bại ✗")
        QMessageBox.warning(self, "Thất bại", msg + "\n\nXem chi tiết ở panel Nhật ký.")

    def _on_process_done(self) -> None:
        self.btn_process.setEnabled(True)
        self._process_worker = None

    # ---------------------------------------------------------------
    # Auto Monitor
    # ---------------------------------------------------------------
    def _on_monitor_toggled(self, checked: bool) -> None:
        if not self._channel:
            return
        self._channel.config.setdefault("monitor", {})["enabled"] = checked
        self.channel_modified.emit()

        if checked:
            self._start_monitor()
        else:
            self._stop_monitor()

    def _start_monitor(self) -> None:
        if not self._channel:
            return
        program_url = self._channel.config.get("radiko", {}).get("program_url", "").strip()
        if not program_url:
            QMessageBox.warning(
                self, "Chưa cài URL chương trình",
                "Bạn cần điền 'URL chương trình' ở tab Radiko trước khi bật Theo dõi tự động.\n\n"
                "URL chương trình là URL trang chính của show (không phải URL 1 tập riêng).",
            )
            self.btn_monitor.setChecked(False)
            self._channel.config.setdefault("monitor", {})["enabled"] = False
            self.channel_modified.emit()
            return

        if self._monitor_worker and self._monitor_worker.isRunning():
            return

        self._channel.ensure_dirs()
        self._monitor_worker = MonitorWorker(self._channel.config, program_url)
        self._monitor_worker.tick.connect(lambda m: self.log.append_line(m, logging.INFO))
        self._monitor_worker.new_episode.connect(self._on_new_episode)
        self._monitor_worker.stopped.connect(self._on_monitor_stopped)
        self._monitor_worker.start()

        self._update_monitor_label()

    def _stop_monitor(self, wait: bool = False) -> None:
        if self._monitor_worker and self._monitor_worker.isRunning():
            self._monitor_worker.stop()
            if wait:
                self._monitor_worker.wait(3000)
        self._update_monitor_label()

    @Slot()
    def _on_monitor_stopped(self) -> None:
        self._monitor_worker = None
        self._update_monitor_label()

    @Slot(str, dict)
    def _on_new_episode(self, url: str, _info: dict) -> None:
        self.log.append_line(f"[Theo dõi] Phát hiện tập mới: {url}", logging.INFO)
        if self._process_worker and self._process_worker.isRunning():
            self.log.append_line(
                "[Theo dõi] Pipeline đang bận, sẽ thử lại ở lần check kế.",
                logging.WARNING,
            )
            return
        self._start_process(url)

    def _update_monitor_label(self) -> None:
        running = self._monitor_worker and self._monitor_worker.isRunning()
        if running:
            interval = self._channel.config.get("radiko", {}).get("check_interval_seconds", 3600) if self._channel else 0
            self.lbl_monitor_status.setText(f"Đang chạy (mỗi {interval} giây)")
            self.lbl_monitor_status.setStyleSheet("color:#3cb371; font-weight:bold;")
            self.btn_monitor.setText("🔴 Tắt theo dõi tự động")
        else:
            self.lbl_monitor_status.setText("Đang tắt")
            self.lbl_monitor_status.setStyleSheet("color:#888;")
            self.btn_monitor.setText("🟢 Bật theo dõi tự động")

    def _show_cron_dialog(self) -> None:
        if not self._channel:
            return
        dlg = CronCommandDialog(self._channel, self)
        dlg.exec()

    # ---------------------------------------------------------------
    # Outputs
    # ---------------------------------------------------------------
    def _on_output_double_clicked(self, item: QListWidgetItem) -> None:
        path = item.data(Qt.UserRole)
        if path:
            _open_in_explorer(Path(path))

    def _open_output_dir(self) -> None:
        if not self._channel:
            return
        out_dir = Path(self._channel.config.get("paths", {}).get("output_dir", ""))
        if out_dir.exists():
            _open_in_explorer(out_dir)
        else:
            QMessageBox.information(
                self, "Mở thư mục",
                f"Thư mục chưa tồn tại: {out_dir}\n\nHãy tạo 1 video trước để app sinh ra thư mục.",
            )

    def _on_toggle_guide(self, checked: bool) -> None:
        self.guide_box.setVisible(checked)
        self.btn_toggle_guide.setText("▲ Ẩn hướng dẫn" if checked else "▼ Hiện hướng dẫn")

    def set_guide_visible(self, visible: bool) -> None:
        self.btn_toggle_guide.setChecked(visible)
        self.guide_box.setVisible(visible)

    def shutdown(self) -> None:
        if self._monitor_worker and self._monitor_worker.isRunning():
            self._monitor_worker.stop()
            self._monitor_worker.wait(2000)
        if self._process_worker and self._process_worker.isRunning():
            self._process_worker.wait(2000)
