"""
main_window.py - QMainWindow tổng.

Layout:
    [Sidebar trái | Splitter: ProcessPanel (trên) + ChannelEditor (dưới)]
"""

import logging
from pathlib import Path

import yaml
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSplitter,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QLabel,
    QWidget,
)

from channel import Channel, ChannelManager

from .channel_editor import ChannelEditor
from .channel_sidebar import ChannelSidebar
from .process_panel import ProcessPanel
from .workers import QtLogHandler


APP_CONFIG = "app_config.yaml"


def _load_app_config() -> dict:
    p = Path(APP_CONFIG)
    if not p.exists():
        return {"channels_dir": "./channels", "gui": {}}
    with open(p, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


# ================================================================
# Help dialog - hướng dẫn đầy đủ
# ================================================================
HELP_HTML = """
<h2>📘 Hướng dẫn sử dụng Radiko Tool</h2>

<h3>🎯 App này làm gì?</h3>
<p>Tự động biến 1 tập radio trên <a href="https://radiko.jp/">radiko.jp</a> thành video MP4
gồm: <b>audio gốc</b> + <b>1 ảnh thumbnail có ngày tháng</b> + <b>nhạc nền random 50–55 giây</b>
(không lặp giữa các tập). Phù hợp upload YouTube.</p>

<h3>🚀 Bắt đầu nhanh (5 bước)</h3>
<ol>
  <li><b>Tạo kênh:</b> Bấm <b>➕ Thêm kênh</b> ở sidebar trái, đặt tên (ví dụ <i>"Chuumori Future"</i>).
      Mỗi kênh = 1 show. App sẽ tự tạo thư mục riêng cho kênh đó.</li>
  <li><b>Chuẩn bị nhạc nền:</b> Mở tab <b>📂 Đường dẫn</b> bên dưới, bấm 📁 cạnh "Thư mục nhạc nền"
      để mở folder, copy các file <code>.mp3</code> vào đó. App sẽ tự cắt random 50–55s mỗi lần.</li>
  <li><b>Nhập URL chương trình:</b> Mở tab <b>🎙️ Radiko</b>, dán URL chương trình từ trình duyệt.
      Bấm <b>💾 Lưu</b> (hoặc Ctrl+S).</li>
  <li><b>Tạo video thủ công:</b> Dán URL 1 tập radio cụ thể vào ô trên cùng → bấm
      <b>▶ Tạo video ngay</b>. Đợi 5–30 phút (tùy độ dài tập). File MP4 xuất hiện ở danh sách
      "Video đã tạo" bên phải.</li>
  <li><b>Tạo video tự động:</b> Có 2 cách (xem mục Auto bên dưới).</li>
</ol>

<h3>🔗 URL Radiko lấy ở đâu?</h3>
<p>Vào trang <a href="https://radiko.jp/">radiko.jp</a> hoặc
<a href="https://news.radiko.jp/">news.radiko.jp</a>:</p>
<ul>
  <li><b>URL 1 tập radio cụ thể</b> (dùng cho "Tạo video ngay"):<br>
      <code>https://radiko.jp/#!/ts/QRR/20260512220000</code><br>
      Trong đó: <code>QRR</code> = mã đài (Bunka Hōsō), 14 số sau = năm-tháng-ngày-giờ-phút-giây
      của tập radio.</li>
  <li><b>URL chương trình</b> (dùng cho Theo dõi tự động):<br>
      <code>https://radiko.jp/#!/prog/QRR/...</code> — URL trang chính của show, không có dấu thời gian.</li>
</ul>
<p>Cách lấy: mở trình duyệt → vào trang chương trình → copy URL trên thanh địa chỉ.</p>

<h3>✋ Làm thủ công</h3>
<p>Bạn dán URL từng tập rồi bấm "Tạo video ngay". Phù hợp khi muốn kiểm soát từng video,
hoặc xử lý tập cũ.</p>

<h3>🤖 Tự động (Auto Monitor)</h3>
<p>App tự check trang chương trình theo định kỳ, khi phát hiện tập mới upload → tự chạy pipeline.
Có 2 cách bật:</p>
<ul>
  <li><b>Theo dõi trong app:</b> Bấm <b>🟢 Theo dõi tự động</b>. Chỉ hoạt động khi GUI đang mở.
      Khoảng check chỉnh ở tab Radiko → "Khoảng check".</li>
  <li><b>Lập lịch hệ thống (cron):</b> Bấm <b>⏰ Lập lịch hệ thống</b>. Dialog hiện ra với lệnh
      crontab (Linux/macOS) hoặc Task Scheduler (Windows). Dán vào terminal/cmd 1 lần, sau đó
      máy tự chạy theo lịch <b>kể cả khi không mở GUI</b>. Phù hợp khi để máy chạy 24/7.</li>
</ul>

<h3>🎵 BGM (nhạc nền) hoạt động ra sao?</h3>
<ul>
  <li>App quét tất cả file nhạc trong "Thư mục nhạc nền".</li>
  <li>Mỗi bài chia thành nhiều "đoạn" 50–55s không trùng nhau.</li>
  <li>Mỗi lần tạo video → random 1 đoạn chưa dùng, cắt ra và chèn vào video.</li>
  <li>App lưu lịch sử ở file <code>bgm_history.json</code>. Khi hết đoạn → reset, dùng lại từ đầu.</li>
  <li>Âm lượng nhạc nền chỉnh ở tab "🎵 Nhạc nền" → "Âm lượng nhạc nền" (số âm = nhỏ hơn).</li>
</ul>

<h3>🛡️ Tài khoản Premium</h3>
<p>Nếu show cần tài khoản trả phí, bạn cần export cookie từ trình duyệt:</p>
<ol>
  <li>Cài extension <b>EditThisCookie</b> (Chrome) hoặc <b>cookies.txt</b> (Firefox).</li>
  <li>Đăng nhập radiko.jp.</li>
  <li>Export cookie ra file <code>.txt</code> (định dạng Netscape).</li>
  <li>Mở tab <b>Radiko</b> → chọn file đó ở "Cookie file (premium)".</li>
</ol>

<h3>⌨️ Phím tắt</h3>
<ul>
  <li><b>Ctrl+S</b> — Lưu cấu hình kênh đang chọn</li>
  <li><b>F1</b> — Mở hướng dẫn này</li>
</ul>

<h3>❓ Lỗi thường gặp</h3>
<ul>
  <li><b>"yt-dlp not found"</b> — chạy lại <code>setup.sh</code> / <code>setup.bat</code></li>
  <li><b>"ffmpeg not found"</b> — Linux: <code>sudo apt install ffmpeg</code> /
      Windows: <code>winget install Gyan.FFmpeg</code></li>
  <li><b>Video không có nhạc nền</b> — kiểm tra "Thư mục nhạc nền" có file đủ dài
      (≥ "Độ dài tối thiểu" ở tab BGM)</li>
  <li><b>"No BGM available even after reset"</b> — thư mục nhạc trống hoặc tất cả file đều ngắn
      hơn min_duration</li>
</ul>
"""


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Hướng dẫn sử dụng")
        self.resize(720, 600)

        v = QVBoxLayout(self)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QLabel(HELP_HTML)
        content.setWordWrap(True)
        content.setOpenExternalLinks(True)
        content.setTextInteractionFlags(Qt.TextBrowserInteraction)
        content.setStyleSheet("padding:12px; font-size:13px;")
        scroll.setWidget(content)
        v.addWidget(scroll)

        btns = QDialogButtonBox(QDialogButtonBox.Close)
        btns.rejected.connect(self.reject)
        v.addWidget(btns)


# ================================================================
# Main window
# ================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Radiko Tool — Tự động tạo video từ radiko.jp")
        self.setMinimumSize(900, 600)
        self.resize(1400, 800)

        self.app_config = _load_app_config()
        self.manager = ChannelManager(self.app_config.get("channels_dir", "./channels"))

        self._current_channel: Channel | None = None
        self._dirty = False

        self._build_ui()
        self._setup_logging()
        self._setup_actions()

        # Restore guide visibility (mặc định: hiện)
        guide_visible = self.app_config.get("gui", {}).get("show_guide", True)
        self.process_panel.set_guide_visible(bool(guide_visible))

        default_slug = self.app_config.get("gui", {}).get("default_channel", "")
        self.sidebar.refresh(select_slug=default_slug or None)

        # Hiện help lần đầu (nếu chưa có channel nào)
        if not self.manager.list_channels():
            self._show_help()

    # ---------------------------------------------------------------
    def _build_ui(self) -> None:
        self.sidebar = ChannelSidebar(self.manager)
        self.sidebar.setMinimumWidth(200)
        self.sidebar.setMaximumWidth(280)
        self.sidebar.channel_selected.connect(self._on_channel_selected)
        self.sidebar.channels_changed.connect(self._refresh_sidebar_after_change)

        self.process_panel = ProcessPanel()
        self.process_panel.channel_modified.connect(self._on_channel_modified)

        self.editor = ChannelEditor()
        self.editor.modified.connect(self._on_channel_modified)

        # Group editor trong 1 box có title rõ ràng
        editor_wrap = QWidget()
        ew = QVBoxLayout(editor_wrap)
        ew.setContentsMargins(6, 2, 6, 4)
        ew.setSpacing(2)
        editor_title = QLabel("<b>Cấu hình kênh</b>  <i>(Ctrl+S để lưu)</i>")
        editor_title.setStyleSheet("padding:2px; font-size:12px;")
        ew.addWidget(editor_title)
        ew.addWidget(self.editor)

        # Bọc 2 panel trong scroll area — nếu không đủ chỗ thì có thanh cuộn,
        # không bao giờ bị ẩn nội dung.
        process_scroll = QScrollArea()
        process_scroll.setWidgetResizable(True)
        process_scroll.setFrameShape(QFrame.NoFrame)
        process_scroll.setWidget(self.process_panel)

        editor_scroll = QScrollArea()
        editor_scroll.setWidgetResizable(True)
        editor_scroll.setFrameShape(QFrame.NoFrame)
        editor_scroll.setWidget(editor_wrap)

        right_splitter = QSplitter(Qt.Vertical)
        right_splitter.addWidget(process_scroll)
        right_splitter.addWidget(editor_scroll)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)
        right_splitter.setSizes([600, 350])

        main_splitter = QSplitter(Qt.Horizontal)
        main_splitter.addWidget(self.sidebar)
        main_splitter.addWidget(right_splitter)
        main_splitter.setStretchFactor(0, 0)
        main_splitter.setStretchFactor(1, 1)

        wrap = QWidget()
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(main_splitter)
        self.setCentralWidget(wrap)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Sẵn sàng. Bấm F1 để xem hướng dẫn.")

    def _setup_logging(self) -> None:
        self.log_handler = QtLogHandler()
        self.log_handler.log_signal.connect(self.process_panel.log.append_line)

        root_logger = logging.getLogger()
        root_logger.setLevel(logging.INFO)
        if not any(isinstance(h, QtLogHandler) for h in root_logger.handlers):
            root_logger.addHandler(self.log_handler)

    def _setup_actions(self) -> None:
        toolbar = QToolBar("Thanh công cụ")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        act_save = QAction("💾 Lưu cấu hình", self)
        act_save.setShortcut(QKeySequence.Save)
        act_save.setToolTip("Lưu thay đổi của kênh đang chọn (Ctrl+S)")
        act_save.triggered.connect(self._save_current_channel)
        toolbar.addAction(act_save)

        act_reload = QAction("↻ Tải lại", self)
        act_reload.setToolTip("Bỏ thay đổi chưa lưu, load lại từ file")
        act_reload.triggered.connect(self._reload_current_channel)
        toolbar.addAction(act_reload)

        toolbar.addSeparator()

        act_open_dir = QAction("📂 Mở thư mục kênh", self)
        act_open_dir.setToolTip("Mở thư mục dữ liệu của kênh đang chọn")
        act_open_dir.triggered.connect(self._open_channel_folder)
        toolbar.addAction(act_open_dir)

        toolbar.addSeparator()

        act_help = QAction("❓ Hướng dẫn", self)
        act_help.setShortcut(QKeySequence.HelpContents)  # F1
        act_help.setToolTip("Xem hướng dẫn đầy đủ (F1)")
        act_help.triggered.connect(self._show_help)
        toolbar.addAction(act_help)

    # ---------------------------------------------------------------
    def _on_channel_selected(self, slug: str) -> None:
        if self._dirty and self._current_channel:
            reply = QMessageBox.question(
                self, "Có thay đổi chưa lưu",
                f"Kênh '{self._current_channel.name}' có thay đổi chưa lưu. Lưu lại?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                self._save_current_channel()
        self._dirty = False

        if not slug:
            self._current_channel = None
            self.editor.load_channel(None)
            self.process_panel.set_channel(None)
            self.statusBar().showMessage("Chưa chọn kênh. Bấm '➕ Thêm kênh' ở sidebar trái để bắt đầu.")
            return

        ch = self.manager.get_channel(slug)
        if not ch:
            return

        self._current_channel = ch
        ch.ensure_dirs()
        self.editor.load_channel(ch)
        self.process_panel.set_channel(ch)
        self.statusBar().showMessage(f"Đang chọn: {ch.name}  ({ch.file_path})")

    def _refresh_sidebar_after_change(self) -> None:
        self.statusBar().showMessage("Đã cập nhật danh sách kênh", 2000)

    # ---------------------------------------------------------------
    def _on_channel_modified(self) -> None:
        self._dirty = True
        if self._current_channel:
            self.statusBar().showMessage(
                f"* {self._current_channel.name} — có thay đổi (Ctrl+S để lưu)"
            )

    def _save_current_channel(self) -> None:
        if not self._current_channel:
            return
        self.editor.commit_to_channel()
        self._current_channel.save()
        self._current_channel.ensure_dirs()
        self._dirty = False
        self.sidebar.update_current_label()
        self.statusBar().showMessage(
            f"✓ Đã lưu: {self._current_channel.file_path}", 3000
        )
        self.process_panel.refresh_outputs()

    def _reload_current_channel(self) -> None:
        if not self._current_channel:
            return
        slug = self._current_channel.slug
        self._dirty = False
        self._on_channel_selected(slug)

    def _open_channel_folder(self) -> None:
        if not self._current_channel:
            QMessageBox.information(self, "Mở thư mục", "Chưa chọn kênh nào.")
            return
        from .process_panel import _open_in_explorer
        out_dir = Path(self._current_channel.config.get("paths", {}).get("output_dir", ""))
        target = out_dir.parent if out_dir.exists() else self._current_channel.file_path.parent
        _open_in_explorer(target)

    def _show_help(self) -> None:
        dlg = HelpDialog(self)
        dlg.exec()

    # ---------------------------------------------------------------
    def closeEvent(self, event) -> None:
        if self._dirty and self._current_channel:
            reply = QMessageBox.question(
                self, "Thoát?",
                "Có thay đổi chưa lưu. Lưu trước khi thoát?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            )
            if reply == QMessageBox.Cancel:
                event.ignore()
                return
            if reply == QMessageBox.Yes:
                self._save_current_channel()

        # Lưu trạng thái guide visibility
        try:
            self.app_config.setdefault("gui", {})["show_guide"] = (
                self.process_panel.guide_box.isVisible()
            )
            with open(APP_CONFIG, "w", encoding="utf-8") as f:
                yaml.safe_dump(self.app_config, f, allow_unicode=True, sort_keys=False)
        except Exception as e:
            logging.warning(f"Could not save app_config: {e}")

        self.process_panel.shutdown()
        event.accept()
