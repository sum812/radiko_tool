"""channel_sidebar.py - Sidebar trái: danh sách kênh + nút Thêm/Đổi tên/Xóa."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from channel import Channel, ChannelManager


class ChannelSidebar(QWidget):
    """
    Signal:
        channel_selected(slug)
        channels_changed()
    """

    channel_selected = Signal(str)
    channels_changed = Signal()

    def __init__(self, manager: ChannelManager, parent=None):
        super().__init__(parent)
        self.manager = manager
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)

        title = QLabel("<b>Danh sách kênh</b>")
        title.setStyleSheet("padding:4px;")
        v.addWidget(title)

        hint = QLabel(
            "<i>● = đang theo dõi tự động<br>○ = chưa bật theo dõi</i>"
        )
        hint.setStyleSheet("color:#888; font-size:11px; padding:2px 4px;")
        v.addWidget(hint)

        self.list = QListWidget()
        self.list.setToolTip("Click để chọn kênh và xem/sửa cấu hình bên phải")
        self.list.currentItemChanged.connect(self._on_current_changed)
        v.addWidget(self.list, 1)

        row = QHBoxLayout()
        self.btn_new = QPushButton("+ Thêm kênh")
        self.btn_new.setToolTip("Tạo kênh mới (mỗi kênh = 1 show)")
        self.btn_rename = QPushButton("Đổi tên")
        self.btn_rename.setToolTip("Đổi tên kênh đang chọn")
        self.btn_delete = QPushButton("Xóa")
        self.btn_delete.setToolTip("Xóa kênh đang chọn")

        self.btn_new.setStyleSheet(
            "QPushButton { background:#2d8a4a; color:white; font-weight:bold; padding:6px; }"
            "QPushButton:hover { background:#3aa85a; }"
        )

        self.btn_new.clicked.connect(self._on_new)
        self.btn_rename.clicked.connect(self._on_rename)
        self.btn_delete.clicked.connect(self._on_delete)
        row.addWidget(self.btn_new)
        row.addWidget(self.btn_rename)
        row.addWidget(self.btn_delete)
        v.addLayout(row)

    # ---------------------------------------------------------------
    def refresh(self, select_slug: str | None = None) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        channels = self.manager.list_channels()
        to_select_row = -1
        for i, ch in enumerate(channels):
            item = QListWidgetItem(self._format_label(ch))
            item.setData(Qt.UserRole, ch.slug)
            self.list.addItem(item)
            if select_slug and ch.slug == select_slug:
                to_select_row = i

        self.list.blockSignals(False)

        if not channels:
            self.channel_selected.emit("")
            return

        if to_select_row < 0:
            to_select_row = 0
        self.list.setCurrentRow(to_select_row)
        slug = self.list.item(to_select_row).data(Qt.UserRole)
        self.channel_selected.emit(slug)

    def update_current_label(self) -> None:
        item = self.list.currentItem()
        if not item:
            return
        slug = item.data(Qt.UserRole)
        ch = self.manager.get_channel(slug)
        if ch:
            item.setText(self._format_label(ch))

    @staticmethod
    def _format_label(ch: Channel) -> str:
        mon = ch.config.get("monitor", {}).get("enabled", False)
        prefix = "● " if mon else "○ "
        return f"{prefix}{ch.name}"

    # ---------------------------------------------------------------
    def _on_current_changed(self, current, _previous) -> None:
        if current is None:
            return
        slug = current.data(Qt.UserRole)
        self.channel_selected.emit(slug)

    def _on_new(self) -> None:
        name, ok = QInputDialog.getText(
            self, "Thêm kênh mới",
            "Tên kênh (ví dụ: 'Chuumori Future'):",
        )
        if not ok or not name.strip():
            return
        try:
            ch = self.manager.create_channel(name.strip())
        except FileExistsError as e:
            QMessageBox.warning(self, "Đã tồn tại", str(e))
            return
        self.channels_changed.emit()
        self.refresh(select_slug=ch.slug)

    def _on_rename(self) -> None:
        item = self.list.currentItem()
        if not item:
            QMessageBox.information(self, "Đổi tên", "Hãy chọn 1 kênh ở danh sách trước.")
            return
        old_slug = item.data(Qt.UserRole)
        ch = self.manager.get_channel(old_slug)
        if not ch:
            return
        new_name, ok = QInputDialog.getText(
            self, "Đổi tên kênh", "Tên mới:", text=ch.name
        )
        if not ok or not new_name.strip() or new_name.strip() == ch.name:
            return
        try:
            new_ch = self.manager.rename_channel(old_slug, new_name.strip())
        except FileExistsError as e:
            QMessageBox.warning(self, "Đã tồn tại", str(e))
            return
        if new_ch:
            self.channels_changed.emit()
            self.refresh(select_slug=new_ch.slug)

    def _on_delete(self) -> None:
        item = self.list.currentItem()
        if not item:
            QMessageBox.information(self, "Xóa kênh", "Hãy chọn 1 kênh ở danh sách trước.")
            return
        slug = item.data(Qt.UserRole)
        reply = QMessageBox.question(
            self,
            "Xóa kênh",
            f"Xóa kênh '{slug}'?\n\n"
            "• <b>Yes</b> = xóa cả thư mục dữ liệu (nhạc / output / temp)\n"
            "• <b>No</b> = chỉ xóa file cấu hình, giữ lại dữ liệu\n"
            "• <b>Cancel</b> = hủy",
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            QMessageBox.No,
        )
        if reply == QMessageBox.Cancel:
            return
        delete_data = reply == QMessageBox.Yes
        self.manager.delete_channel(slug, delete_data=delete_data)
        self.channels_changed.emit()
        self.refresh()
