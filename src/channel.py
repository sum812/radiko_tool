"""
channel.py - Quản lý nhiều channel (mỗi channel = 1 show).

Mỗi channel = 1 file YAML trong thư mục channels/.
Cấu trúc giống config.yaml cũ nhưng có thêm field `name`.
"""

import re
import shutil
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

logger = logging.getLogger(__name__)


CHANNELS_DIR_DEFAULT = "channels"


def _slugify(name: str) -> str:
    """Convert tên channel → slug an toàn cho filename."""
    s = re.sub(r"[^\w\-]+", "_", name.strip(), flags=re.UNICODE)
    s = re.sub(r"_+", "_", s).strip("_")
    return s or "channel"


def default_channel_config(name: str, channels_dir: Path) -> dict:
    """
    Tạo config dict mặc định cho 1 channel mới.

    Paths được scope vào channels_dir/<slug>/ để mỗi channel độc lập.
    """
    slug = _slugify(name)
    base = channels_dir / slug

    return {
        "name": name,
        "radiko": {
            "program_url": "",
            "cookie_file": "",
            "check_interval_seconds": 3600,
        },
        "paths": {
            "music_dir": str(base / "music"),
            "output_dir": str(base / "output"),
            "bgm_history_file": str(base / "bgm_history.json"),
            "temp_dir": str(base / "temp"),
        },
        "thumbnail": {
            "width": 1920,
            "height": 1080,
            "program_name": "FUTURE",
            "channel_name": name,
            "hashtag": "",
            "bg_color_outer": "#0a0020",
            "bg_color_inner": "#4a0080",
            "ray_color": "#7a10c0",
            "ray_count": 40,
            "font_path": "",
            "overlay_image": "",
        },
        "bgm": {
            "min_duration": 50,
            "max_duration": 55,
            "volume_db": -15,
            "extensions": [".mp3", ".wav", ".flac", ".m4a", ".aac"],
        },
        "video": {
            "width": 1920,
            "height": 1080,
            "fps": 1,
            "video_codec": "libx264",
            "audio_codec": "aac",
            "audio_bitrate": "192k",
            "video_preset": "fast",
            "output_filename_format": "{date}_{title}.mp4",
        },
        "monitor": {
            "enabled": False,
            "log_file": str(base / "radiko_tool.log"),
        },
    }


@dataclass
class Channel:
    """1 channel = 1 file YAML."""

    file_path: Path
    config: dict

    @property
    def name(self) -> str:
        return self.config.get("name") or self.file_path.stem

    @property
    def slug(self) -> str:
        return self.file_path.stem

    def save(self) -> None:
        """Lưu lại config ra file."""
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(
                self.config,
                f,
                allow_unicode=True,
                sort_keys=False,
                default_flow_style=False,
            )
        logger.info(f"Channel saved: {self.file_path}")

    def ensure_dirs(self) -> None:
        """Tạo các thư mục paths nếu chưa có."""
        paths = self.config.get("paths", {})
        for key in ("music_dir", "output_dir", "temp_dir"):
            d = paths.get(key)
            if d:
                Path(d).mkdir(parents=True, exist_ok=True)
        # bgm_history_file: tạo parent
        hist = paths.get("bgm_history_file")
        if hist:
            Path(hist).parent.mkdir(parents=True, exist_ok=True)


class ChannelManager:
    """
    Load / save tất cả channel trong thư mục channels/.
    """

    def __init__(self, channels_dir: str | Path = CHANNELS_DIR_DEFAULT):
        self.channels_dir = Path(channels_dir)
        self.channels_dir.mkdir(parents=True, exist_ok=True)

    def list_channels(self) -> list[Channel]:
        """Liệt kê tất cả file *.yaml ngay trong channels_dir (không recurse)."""
        result: list[Channel] = []
        for p in sorted(self.channels_dir.glob("*.yaml")):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}
                result.append(Channel(file_path=p, config=cfg))
            except Exception as e:
                logger.error(f"Failed to load channel {p}: {e}")
        return result

    def get_channel(self, slug: str) -> Optional[Channel]:
        path = self.channels_dir / f"{slug}.yaml"
        if not path.exists():
            return None
        with open(path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        return Channel(file_path=path, config=cfg)

    def create_channel(self, name: str) -> Channel:
        """Tạo channel mới với config mặc định."""
        slug = _slugify(name)
        path = self.channels_dir / f"{slug}.yaml"
        if path.exists():
            raise FileExistsError(f"Channel '{slug}' đã tồn tại: {path}")

        cfg = default_channel_config(name, self.channels_dir)
        ch = Channel(file_path=path, config=cfg)
        ch.save()
        ch.ensure_dirs()
        return ch

    def delete_channel(self, slug: str, delete_data: bool = False) -> bool:
        """
        Xóa channel.

        Args:
            delete_data: True → xóa luôn thư mục music/output/temp của channel.
        """
        path = self.channels_dir / f"{slug}.yaml"
        if not path.exists():
            return False

        if delete_data:
            ch = self.get_channel(slug)
            if ch:
                data_dir = self.channels_dir / slug
                if data_dir.exists() and data_dir.is_dir():
                    shutil.rmtree(data_dir, ignore_errors=True)

        path.unlink()
        return True

    def rename_channel(self, old_slug: str, new_name: str) -> Optional[Channel]:
        """Đổi tên channel (cả display name và slug/file)."""
        ch = self.get_channel(old_slug)
        if ch is None:
            return None

        new_slug = _slugify(new_name)
        new_path = self.channels_dir / f"{new_slug}.yaml"
        if new_path.exists() and new_path != ch.file_path:
            raise FileExistsError(f"Channel '{new_slug}' đã tồn tại.")

        ch.config["name"] = new_name
        # Lưu file mới rồi xóa file cũ
        new_ch = Channel(file_path=new_path, config=ch.config)
        new_ch.save()
        if ch.file_path != new_path:
            ch.file_path.unlink()
        return new_ch
