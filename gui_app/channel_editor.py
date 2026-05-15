"""
channel_editor.py - Form chỉnh sửa cấu hình của 1 kênh.

5 tab: Radiko / Thumbnail / Nhạc nền / Video / Đường dẫn.
Mỗi field đều có tooltip giải thích tác dụng.
"""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from channel import Channel


def _path_picker(line_edit: QLineEdit, mode: str = "dir", parent=None) -> QWidget:
    """Widget = LineEdit + nút Duyệt..."""
    wrap = QWidget()
    h = QHBoxLayout(wrap)
    h.setContentsMargins(0, 0, 0, 0)
    h.addWidget(line_edit)
    btn = QPushButton("📁")
    btn.setFixedWidth(36)
    btn.setToolTip("Duyệt chọn đường dẫn")

    def browse():
        if mode == "dir":
            p = QFileDialog.getExistingDirectory(parent, "Chọn thư mục", line_edit.text() or ".")
        else:
            p, _ = QFileDialog.getOpenFileName(parent, "Chọn file", line_edit.text() or ".")
        if p:
            line_edit.setText(p)

    btn.clicked.connect(browse)
    h.addWidget(btn)
    return wrap


def _help_label(text: str) -> QLabel:
    """Label hướng dẫn nhỏ, xám, in nghiêng."""
    lbl = QLabel(text)
    lbl.setStyleSheet("color:#888; font-size:11px; padding:2px 4px 8px 4px;")
    lbl.setWordWrap(True)
    lbl.setOpenExternalLinks(True)
    return lbl


class ChannelEditor(QWidget):
    """Form 2 chiều với channel.config. Emit `modified` khi user thay đổi."""

    modified = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._channel: Channel | None = None
        self._loading = False
        self._build_ui()

    # ---------------------------------------------------------------
    # UI
    # ---------------------------------------------------------------
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self.tabs.addTab(self._wrap_scroll(self._build_radiko_tab()), "Radiko")
        self.tabs.addTab(self._wrap_scroll(self._build_thumbnail_tab()), "Thumbnail")
        self.tabs.addTab(self._wrap_scroll(self._build_bgm_tab()), "Nhạc nền")
        self.tabs.addTab(self._wrap_scroll(self._build_video_tab()), "Video")
        self.tabs.addTab(self._wrap_scroll(self._build_paths_tab()), "Đường dẫn")

    @staticmethod
    def _wrap_scroll(widget: QWidget) -> QScrollArea:
        """Bọc widget trong scroll area để form dài không bị cắt."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(widget)
        return scroll

    # ----- Tab Radiko -----
    def _build_radiko_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)

        v.addWidget(_help_label(
            "URL chương trình lấy từ trang <a href='https://radiko.jp/'>radiko.jp</a>. "
            "Khi bạn mở 1 chương trình → copy URL trên thanh địa chỉ. "
            "URL chương trình dùng cho Theo dõi tự động; còn URL từng tập (chứa <code>/ts/</code>) "
            "thì dán trực tiếp ở ô 'Tạo video ngay'."
        ))

        f = QFormLayout()
        self.le_program_url = QLineEdit()
        self.le_program_url.setPlaceholderText("https://radiko.jp/#!/prog/QRR/... hoặc https://radiko.jp/#!/ts/QRR/...")
        self.le_program_url.setToolTip(
            "URL trang chương trình hoặc URL 1 tập.\n"
            "Vd: https://radiko.jp/#!/ts/QRR/20260512220000\n"
            "(QRR = mã đài Bunka Hōsō; mã đài khác xem trên radiko.jp)"
        )

        self.le_cookie_file = QLineEdit()
        self.le_cookie_file.setPlaceholderText("Để trống nếu chương trình free")
        self.le_cookie_file.setToolTip(
            "Cookie file (định dạng Netscape) cho tài khoản Radiko Premium.\n"
            "Cách lấy: cài extension 'EditThisCookie' (Chrome) hoặc 'cookies.txt' (Firefox),\n"
            "đăng nhập radiko.jp, export cookie ra file .txt, chọn file đó ở đây.\n"
            "Để TRỐNG nếu nội dung bạn tải miễn phí (free timefree)."
        )

        self.sb_check_interval = QSpinBox()
        self.sb_check_interval.setRange(60, 86400)
        self.sb_check_interval.setSuffix(" giây")
        self.sb_check_interval.setToolTip(
            "Khoảng cách giữa 2 lần check tập mới khi bật Theo dõi tự động.\n"
            "Khuyến nghị: 3600 (1 giờ) hoặc 1800 (30 phút).\n"
            "KHÔNG nên đặt quá ngắn để tránh bị radiko chặn."
        )

        f.addRow("URL chương trình:", self.le_program_url)
        f.addRow("Cookie file (premium):", _path_picker(self.le_cookie_file, "file", self))
        f.addRow("Khoảng check (auto):", self.sb_check_interval)
        v.addLayout(f)
        v.addStretch()

        self._wire([self.le_program_url, self.le_cookie_file], self.sb_check_interval)
        return w

    # ----- Tab Thumbnail -----
    def _build_thumbnail_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)

        v.addWidget(_help_label(
            "Ảnh tĩnh hiển thị suốt video. App sẽ tự vẽ nền tím + tia + ngày tháng. "
            "Nếu bạn có ảnh người dẫn / logo, chọn ở 'Ảnh overlay' để ghép vào."
        ))

        f = QFormLayout()
        self.le_program_name = QLineEdit()
        self.le_program_name.setToolTip("Dòng chữ phụ dưới ngày, vd: FUTURE")
        self.le_channel_name = QLineEdit()
        self.le_channel_name.setToolTip("Tên kênh hiển thị góc phải trên, vd: チュウモリ")
        self.le_hashtag = QLineEdit()
        self.le_hashtag.setToolTip("Hashtag góc phải dưới, vd: #むかいの喋り方")

        self.sb_th_w = QSpinBox(); self.sb_th_w.setRange(640, 7680); self.sb_th_w.setSuffix(" px")
        self.sb_th_h = QSpinBox(); self.sb_th_h.setRange(360, 4320); self.sb_th_h.setSuffix(" px")
        self.sb_th_w.setToolTip("Chiều rộng ảnh (khuyên 1920 cho FullHD)")
        self.sb_th_h.setToolTip("Chiều cao ảnh (khuyên 1080 cho FullHD)")

        self.le_bg_outer = QLineEdit()
        self.le_bg_outer.setToolTip("Màu nền viền ngoài, định dạng hex. Vd: #0a0020 (tím rất tối)")
        self.le_bg_inner = QLineEdit()
        self.le_bg_inner.setToolTip("Màu nền tâm, hex. Vd: #4a0080 (tím sáng)")
        self.le_ray_color = QLineEdit()
        self.le_ray_color.setToolTip("Màu các tia sáng tỏa ra từ tâm, hex.")
        self.sb_ray_count = QSpinBox(); self.sb_ray_count.setRange(0, 200)
        self.sb_ray_count.setToolTip("Số lượng tia. 0 = không có tia.")

        self.le_font_path = QLineEdit()
        self.le_font_path.setPlaceholderText("Để trống = dùng font hệ thống")
        self.le_font_path.setToolTip(
            "Đường dẫn file font .ttf/.otf để vẽ chữ.\n"
            "Để trống thì app tự tìm font hệ thống (DejaVu/Arial/...)."
        )
        self.le_overlay_image = QLineEdit()
        self.le_overlay_image.setPlaceholderText("Để trống nếu không có ảnh người/logo")
        self.le_overlay_image.setToolTip(
            "Ảnh PNG/JPG có nền trong suốt (người dẫn / logo) để ghép vào góc trái.\n"
            "Có thể để trống."
        )

        f.addRow("Tên chương trình:", self.le_program_name)
        f.addRow("Tên kênh:", self.le_channel_name)
        f.addRow("Hashtag:", self.le_hashtag)
        f.addRow("Rộng:", self.sb_th_w)
        f.addRow("Cao:", self.sb_th_h)
        f.addRow("Màu nền ngoài:", self.le_bg_outer)
        f.addRow("Màu nền trong:", self.le_bg_inner)
        f.addRow("Màu tia:", self.le_ray_color)
        f.addRow("Số tia:", self.sb_ray_count)
        f.addRow("File font:", _path_picker(self.le_font_path, "file", self))
        f.addRow("Ảnh overlay (người/logo):", _path_picker(self.le_overlay_image, "file", self))
        v.addLayout(f)
        v.addStretch()

        self._wire(
            [
                self.le_program_name, self.le_channel_name, self.le_hashtag,
                self.le_bg_outer, self.le_bg_inner, self.le_ray_color,
                self.le_font_path, self.le_overlay_image,
            ],
            self.sb_th_w, self.sb_th_h, self.sb_ray_count,
        )
        return w

    # ----- Tab BGM -----
    def _build_bgm_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)

        v.addWidget(_help_label(
            "Mỗi lần tạo video, app sẽ chọn ngẫu nhiên 1 đoạn nhạc 50-55 giây từ thư mục nhạc "
            "(set ở tab Đường dẫn) và lặp lại để cover toàn video. App ghi nhớ đoạn đã dùng để "
            "không lặp — chỉ reset khi đã dùng hết tất cả đoạn của tất cả bài."
        ))

        f = QFormLayout()
        self.sb_bgm_min = QSpinBox(); self.sb_bgm_min.setRange(5, 600); self.sb_bgm_min.setSuffix(" giây")
        self.sb_bgm_min.setToolTip("Độ dài tối thiểu của đoạn nhạc nền. Mặc định 50s.")
        self.sb_bgm_max = QSpinBox(); self.sb_bgm_max.setRange(5, 600); self.sb_bgm_max.setSuffix(" giây")
        self.sb_bgm_max.setToolTip(
            "Độ dài tối đa của đoạn nhạc nền. Mặc định 55s.\n"
            "App sẽ random giữa min và max."
        )
        self.sb_bgm_vol = QSpinBox(); self.sb_bgm_vol.setRange(-60, 20); self.sb_bgm_vol.setSuffix(" dB")
        self.sb_bgm_vol.setToolTip(
            "Âm lượng nhạc nền so với audio chính (đơn vị dB, số ÂM = nhỏ hơn).\n"
            "Vd: -15 dB = nhạc nền nhỏ rõ rệt so với giọng nói.\n"
            "Vd: -25 dB = nhạc nền rất nhỏ."
        )
        self.le_bgm_exts = QLineEdit()
        self.le_bgm_exts.setToolTip(
            "Định dạng file nhạc được nhận. Phân cách bằng dấu phẩy.\n"
            "Vd: .mp3,.wav,.flac,.m4a,.aac"
        )

        f.addRow("Độ dài tối thiểu:", self.sb_bgm_min)
        f.addRow("Độ dài tối đa:", self.sb_bgm_max)
        f.addRow("Âm lượng nhạc nền:", self.sb_bgm_vol)
        f.addRow("Định dạng file (phẩy):", self.le_bgm_exts)
        v.addLayout(f)
        v.addStretch()

        self._wire([self.le_bgm_exts], self.sb_bgm_min, self.sb_bgm_max, self.sb_bgm_vol)
        return w

    # ----- Tab Video -----
    def _build_video_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)

        v.addWidget(_help_label(
            "Cài đặt kỹ thuật cho file MP4. Người mới có thể để mặc định "
            "(1920x1080, libx264, AAC 192k, preset fast)."
        ))

        f = QFormLayout()
        self.sb_v_w = QSpinBox(); self.sb_v_w.setRange(320, 7680); self.sb_v_w.setSuffix(" px")
        self.sb_v_h = QSpinBox(); self.sb_v_h.setRange(180, 4320); self.sb_v_h.setSuffix(" px")
        self.sb_v_fps = QSpinBox(); self.sb_v_fps.setRange(1, 60)
        self.sb_v_fps.setToolTip(
            "FPS video. Vì là ảnh tĩnh nên 1 fps là đủ (file nhỏ, nhanh).\n"
            "Tăng lên nếu YouTube cần (vd 24-30)."
        )
        self.cmb_v_codec = QComboBox(); self.cmb_v_codec.addItems(["libx264", "libx265", "libvpx-vp9"])
        self.cmb_v_codec.setToolTip("Codec video. libx264 = phổ thông nhất, tương thích mọi nơi.")
        self.cmb_a_codec = QComboBox(); self.cmb_a_codec.addItems(["aac", "libmp3lame", "libopus"])
        self.cmb_a_codec.setToolTip("Codec audio. aac = tương thích YouTube.")
        self.le_a_bitrate = QLineEdit()
        self.le_a_bitrate.setToolTip("Bitrate audio output. Vd: 192k, 256k, 320k.")
        self.cmb_preset = QComboBox()
        self.cmb_preset.addItems(["ultrafast", "superfast", "veryfast", "faster", "fast",
                                  "medium", "slow", "slower", "veryslow"])
        self.cmb_preset.setToolTip(
            "Preset encode ffmpeg. Càng 'slow' → file nhỏ hơn nhưng encode lâu hơn.\n"
            "'fast' là cân bằng tốt cho ảnh tĩnh + audio."
        )
        self.le_output_fmt = QLineEdit()
        self.le_output_fmt.setToolTip(
            "Định dạng tên file output.\n"
            "Placeholder: {date}, {title}\n"
            "Vd: {date}_{title}.mp4 → 20260512_chuumori.mp4"
        )

        f.addRow("Rộng:", self.sb_v_w)
        f.addRow("Cao:", self.sb_v_h)
        f.addRow("FPS:", self.sb_v_fps)
        f.addRow("Codec video:", self.cmb_v_codec)
        f.addRow("Codec audio:", self.cmb_a_codec)
        f.addRow("Bitrate audio:", self.le_a_bitrate)
        f.addRow("Preset encode:", self.cmb_preset)
        f.addRow("Tên file output:", self.le_output_fmt)
        v.addLayout(f)
        v.addStretch()

        self._wire(
            [self.le_a_bitrate, self.le_output_fmt],
            self.sb_v_w, self.sb_v_h, self.sb_v_fps,
        )
        self.cmb_v_codec.currentTextChanged.connect(self._on_modified)
        self.cmb_a_codec.currentTextChanged.connect(self._on_modified)
        self.cmb_preset.currentTextChanged.connect(self._on_modified)
        return w

    # ----- Tab Paths -----
    def _build_paths_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)

        v.addWidget(_help_label(
            "Mỗi kênh có thư mục riêng. <b>Thư mục nhạc</b> là nơi bạn copy file .mp3 nhạc nền vào. "
            "<b>Thư mục output</b> là nơi app lưu file MP4 hoàn chỉnh."
        ))

        f = QFormLayout()
        self.le_music_dir = QLineEdit()
        self.le_music_dir.setToolTip("Thư mục chứa file nhạc nền (.mp3, .wav,...). Bạn copy nhạc vào đây.")
        self.le_output_dir = QLineEdit()
        self.le_output_dir.setToolTip("Thư mục lưu file MP4 hoàn chỉnh.")
        self.le_temp_dir = QLineEdit()
        self.le_temp_dir.setToolTip("Thư mục tạm (audio gốc, ảnh thumbnail,...). App tự xóa sau khi xong.")
        self.le_history_file = QLineEdit()
        self.le_history_file.setToolTip(
            "File JSON lưu lịch sử các đoạn nhạc đã dùng (để tránh trùng lặp).\n"
            "Xóa file này = reset, app sẽ pick lại từ đầu."
        )
        self.cb_monitor_enabled = QCheckBox("Tự khởi động Theo dõi khi mở app")
        self.cb_monitor_enabled.setToolTip(
            "Nếu bật: mỗi lần mở app, kênh này tự bắt đầu Theo dõi tự động ngay.\n"
            "(Bạn có thể bật/tắt nhanh bằng nút ở panel chính.)"
        )
        self.le_log_file = QLineEdit()
        self.le_log_file.setToolTip("File log của kênh này (ghi lại các lần xử lý).")

        f.addRow("Thư mục nhạc nền:", _path_picker(self.le_music_dir, "dir", self))
        f.addRow("Thư mục output (MP4):", _path_picker(self.le_output_dir, "dir", self))
        f.addRow("Thư mục tạm:", _path_picker(self.le_temp_dir, "dir", self))
        f.addRow("File lịch sử BGM:", _path_picker(self.le_history_file, "file", self))
        f.addRow("File log:", _path_picker(self.le_log_file, "file", self))
        f.addRow("", self.cb_monitor_enabled)
        v.addLayout(f)
        v.addStretch()

        self._wire(
            [self.le_music_dir, self.le_output_dir, self.le_temp_dir,
             self.le_history_file, self.le_log_file],
        )
        self.cb_monitor_enabled.toggled.connect(self._on_modified)
        return w

    def _wire(self, line_edits: list[QLineEdit], *spin_boxes) -> None:
        for le in line_edits:
            le.textChanged.connect(self._on_modified)
        for sb in spin_boxes:
            sb.valueChanged.connect(self._on_modified)

    def _on_modified(self) -> None:
        if not self._loading:
            self.modified.emit()

    # ---------------------------------------------------------------
    # Load / Save
    # ---------------------------------------------------------------
    def load_channel(self, channel: Channel | None) -> None:
        self._channel = channel
        self._loading = True
        try:
            if channel is None:
                self.setEnabled(False)
                return
            self.setEnabled(True)
            c = channel.config

            r = c.get("radiko", {})
            self.le_program_url.setText(r.get("program_url", ""))
            self.le_cookie_file.setText(r.get("cookie_file", ""))
            self.sb_check_interval.setValue(int(r.get("check_interval_seconds", 3600)))

            t = c.get("thumbnail", {})
            self.le_program_name.setText(t.get("program_name", ""))
            self.le_channel_name.setText(t.get("channel_name", ""))
            self.le_hashtag.setText(t.get("hashtag", ""))
            self.sb_th_w.setValue(int(t.get("width", 1920)))
            self.sb_th_h.setValue(int(t.get("height", 1080)))
            self.le_bg_outer.setText(t.get("bg_color_outer", "#0a0020"))
            self.le_bg_inner.setText(t.get("bg_color_inner", "#4a0080"))
            self.le_ray_color.setText(t.get("ray_color", "#7a10c0"))
            self.sb_ray_count.setValue(int(t.get("ray_count", 40)))
            self.le_font_path.setText(t.get("font_path", ""))
            self.le_overlay_image.setText(t.get("overlay_image", ""))

            b = c.get("bgm", {})
            self.sb_bgm_min.setValue(int(b.get("min_duration", 50)))
            self.sb_bgm_max.setValue(int(b.get("max_duration", 55)))
            self.sb_bgm_vol.setValue(int(b.get("volume_db", -15)))
            self.le_bgm_exts.setText(",".join(b.get("extensions", [".mp3", ".wav"])))

            v = c.get("video", {})
            self.sb_v_w.setValue(int(v.get("width", 1920)))
            self.sb_v_h.setValue(int(v.get("height", 1080)))
            self.sb_v_fps.setValue(int(v.get("fps", 1)))
            self._set_combo(self.cmb_v_codec, v.get("video_codec", "libx264"))
            self._set_combo(self.cmb_a_codec, v.get("audio_codec", "aac"))
            self.le_a_bitrate.setText(v.get("audio_bitrate", "192k"))
            self._set_combo(self.cmb_preset, v.get("video_preset", "fast"))
            self.le_output_fmt.setText(v.get("output_filename_format", "{date}_{title}.mp4"))

            p = c.get("paths", {})
            self.le_music_dir.setText(p.get("music_dir", ""))
            self.le_output_dir.setText(p.get("output_dir", ""))
            self.le_temp_dir.setText(p.get("temp_dir", ""))
            self.le_history_file.setText(p.get("bgm_history_file", ""))

            m = c.get("monitor", {})
            self.cb_monitor_enabled.setChecked(bool(m.get("enabled", False)))
            self.le_log_file.setText(m.get("log_file", ""))
        finally:
            self._loading = False

    @staticmethod
    def _set_combo(cmb: QComboBox, value: str) -> None:
        idx = cmb.findText(value)
        if idx >= 0:
            cmb.setCurrentIndex(idx)
        else:
            cmb.addItem(value)
            cmb.setCurrentText(value)

    def commit_to_channel(self) -> None:
        if not self._channel:
            return
        c = self._channel.config

        c.setdefault("radiko", {})
        c["radiko"]["program_url"] = self.le_program_url.text().strip()
        c["radiko"]["cookie_file"] = self.le_cookie_file.text().strip()
        c["radiko"]["check_interval_seconds"] = self.sb_check_interval.value()

        c.setdefault("thumbnail", {})
        c["thumbnail"]["program_name"] = self.le_program_name.text()
        c["thumbnail"]["channel_name"] = self.le_channel_name.text()
        c["thumbnail"]["hashtag"] = self.le_hashtag.text()
        c["thumbnail"]["width"] = self.sb_th_w.value()
        c["thumbnail"]["height"] = self.sb_th_h.value()
        c["thumbnail"]["bg_color_outer"] = self.le_bg_outer.text()
        c["thumbnail"]["bg_color_inner"] = self.le_bg_inner.text()
        c["thumbnail"]["ray_color"] = self.le_ray_color.text()
        c["thumbnail"]["ray_count"] = self.sb_ray_count.value()
        c["thumbnail"]["font_path"] = self.le_font_path.text().strip()
        c["thumbnail"]["overlay_image"] = self.le_overlay_image.text().strip()

        c.setdefault("bgm", {})
        c["bgm"]["min_duration"] = self.sb_bgm_min.value()
        c["bgm"]["max_duration"] = self.sb_bgm_max.value()
        c["bgm"]["volume_db"] = self.sb_bgm_vol.value()
        exts = [e.strip() for e in self.le_bgm_exts.text().split(",") if e.strip()]
        c["bgm"]["extensions"] = [e if e.startswith(".") else "." + e for e in exts]

        c.setdefault("video", {})
        c["video"]["width"] = self.sb_v_w.value()
        c["video"]["height"] = self.sb_v_h.value()
        c["video"]["fps"] = self.sb_v_fps.value()
        c["video"]["video_codec"] = self.cmb_v_codec.currentText()
        c["video"]["audio_codec"] = self.cmb_a_codec.currentText()
        c["video"]["audio_bitrate"] = self.le_a_bitrate.text().strip() or "192k"
        c["video"]["video_preset"] = self.cmb_preset.currentText()
        c["video"]["output_filename_format"] = self.le_output_fmt.text() or "{date}_{title}.mp4"

        c.setdefault("paths", {})
        c["paths"]["music_dir"] = self.le_music_dir.text().strip()
        c["paths"]["output_dir"] = self.le_output_dir.text().strip()
        c["paths"]["temp_dir"] = self.le_temp_dir.text().strip()
        c["paths"]["bgm_history_file"] = self.le_history_file.text().strip()

        c.setdefault("monitor", {})
        c["monitor"]["enabled"] = self.cb_monitor_enabled.isChecked()
        c["monitor"]["log_file"] = self.le_log_file.text().strip()
