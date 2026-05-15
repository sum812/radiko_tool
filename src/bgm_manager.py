"""
bgm_manager.py - Quản lý BGM: chọn ngẫu nhiên đoạn 50-55s, không trùng lặp
"""

import json
import logging
import random
import subprocess
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class BGMManager:
    """
    - Quét thư mục nhạc để lấy danh sách file
    - Mỗi lần gọi pick_bgm() trả về 1 đoạn 50-55s unique
    - Lưu lịch sử đã dùng vào JSON (segment tracking)
    - Reset history khi đã dùng hết tất cả segment của tất cả bài

    Chiến lược tránh trùng:
      - Mỗi bài nhạc có thể cho ra nhiều segment (mỗi segment cách nhau ít nhất min_duration giây)
      - Segment đã dùng được ghi vào history file
      - Nếu hết segment mới → reset history và bắt đầu lại từ đầu (với log warning)
    """

    def __init__(self, config: dict):
        bgm_cfg = config.get("bgm", {})
        paths_cfg = config.get("paths", {})

        self.music_dir = Path(paths_cfg.get("music_dir", "./music"))
        self.history_file = Path(paths_cfg.get("bgm_history_file", "./bgm_history.json"))
        self.min_duration = bgm_cfg.get("min_duration", 50)
        self.max_duration = bgm_cfg.get("max_duration", 55)
        self.extensions = [ext.lower() for ext in bgm_cfg.get("extensions", [".mp3", ".wav", ".flac", ".m4a", ".aac"])]

        self.music_dir.mkdir(parents=True, exist_ok=True)

        # Load history
        self._history = self._load_history()

    # ---------------------------------------------------------------
    # Public API
    # ---------------------------------------------------------------
    def pick_bgm(self, temp_dir: Path) -> Optional[Path]:
        """
        Chọn ngẫu nhiên 1 đoạn BGM chưa dùng, cắt ra file tạm.

        Returns:
            Path file BGM .mp3 (50-55s) hoặc None nếu không có nhạc
        """
        temp_dir = Path(temp_dir)
        temp_dir.mkdir(parents=True, exist_ok=True)

        # Lấy danh sách tất cả file nhạc
        music_files = self._scan_music_dir()
        if not music_files:
            logger.error(f"No music files found in: {self.music_dir}")
            return None

        # Tạo pool tất cả segments có thể dùng
        available = self._get_available_segments(music_files)

        if not available:
            # Đã hết → reset history và dùng lại
            logger.warning("All BGM segments have been used. Resetting history...")
            self._history = {"used_segments": [], "reset_count": self._history.get("reset_count", 0) + 1}
            self._save_history()
            available = self._get_available_segments(music_files)

        if not available:
            logger.error("No BGM available even after reset. Check music folder.")
            return None

        # Pick random segment
        chosen = random.choice(available)
        file_path = Path(chosen["file"])
        start = chosen["start"]
        duration = random.randint(self.min_duration, self.max_duration)

        # Cap duration nếu segment gần cuối file (file ngắn)
        total_dur = self._get_audio_duration(file_path)
        max_possible = int(total_dur - start)
        if max_possible < duration:
            duration = max(self.min_duration, max_possible)

        logger.info(f"BGM selected: {file_path.name} [{start}s - {start + duration}s]")

        # Cắt đoạn bằng ffmpeg
        output_path = temp_dir / f"bgm_{file_path.stem}_{start}.mp3"
        success = self._cut_audio(file_path, start, duration, output_path)

        if not success:
            logger.error(f"Failed to cut BGM: {file_path}")
            return None

        # Ghi vào history
        self._history.setdefault("used_segments", []).append({
            "file": str(file_path),
            "start": start,
            "duration": duration,
        })
        self._save_history()

        return output_path

    def get_all_stats(self) -> dict:
        """Trả về thống kê: bao nhiêu segment đã dùng, còn bao nhiêu."""
        music_files = self._scan_music_dir()
        total_available = sum(
            len(self._get_file_segments(f))
            for f in music_files
        )
        used = len(self._history.get("used_segments", []))
        return {
            "total_segments": total_available,
            "used_segments": used,
            "remaining": max(0, total_available - used),
            "reset_count": self._history.get("reset_count", 0),
        }

    # ---------------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------------
    def _scan_music_dir(self) -> list[Path]:
        """Quét thư mục nhạc, trả về list Path."""
        files = []
        for ext in self.extensions:
            files.extend(self.music_dir.rglob(f"*{ext}"))
        return sorted(files)

    def _get_audio_duration(self, file_path: Path) -> float:
        """Dùng ffprobe để lấy độ dài file (giây)."""
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(file_path),
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            return float(result.stdout.strip())
        except Exception:
            return 0.0

    def _get_file_segments(self, file_path: Path) -> list[dict]:
        """
        Tính tất cả các điểm bắt đầu hợp lệ cho file nhạc.
        Mỗi segment cách nhau self.min_duration giây.
        """
        total_dur = self._get_audio_duration(file_path)
        if total_dur < self.min_duration:
            return []

        segments = []
        step = self.min_duration  # Mỗi segment không overlap
        # Chỉ cần file đủ min_duration kể từ start là dùng được (sẽ cap duration trong pick_bgm)
        max_start = total_dur - self.min_duration

        start = 0.0
        while start <= max_start:
            segments.append({
                "file": str(file_path),
                "start": int(start),
            })
            start += step

        return segments

    def _get_available_segments(self, music_files: list[Path]) -> list[dict]:
        """
        Trả về tất cả segment chưa có trong history.
        """
        used_set = set(
            (seg["file"], seg["start"])
            for seg in self._history.get("used_segments", [])
        )

        available = []
        for f in music_files:
            for seg in self._get_file_segments(f):
                key = (seg["file"], seg["start"])
                if key not in used_set:
                    available.append(seg)

        return available

    def _cut_audio(
        self,
        input_path: Path,
        start: int,
        duration: int,
        output_path: Path,
    ) -> bool:
        """Dùng ffmpeg để cắt đoạn audio."""
        cmd = [
            "ffmpeg",
            "-y",                       # Overwrite
            "-ss", str(start),          # Seek trước -i để nhanh hơn
            "-i", str(input_path),
            "-t", str(duration),
            "-c:a", "libmp3lame",
            "-q:a", "2",               # VBR quality ~190kbps
            "-ar", "44100",
            str(output_path),
        ]
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.returncode != 0:
                logger.error(f"ffmpeg cut failed: {result.stderr[-500:]}")
                return False
            return True
        except FileNotFoundError:
            logger.error("ffmpeg not found. Please install ffmpeg.")
            raise
        except subprocess.TimeoutExpired:
            logger.error("ffmpeg cut timed out")
            return False

    def _load_history(self) -> dict:
        """Load history từ JSON file."""
        if self.history_file.exists():
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"Could not load BGM history: {e}. Starting fresh.")
        return {"used_segments": [], "reset_count": 0}

    def _save_history(self) -> None:
        """Lưu history ra JSON file."""
        try:
            self.history_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(self._history, f, indent=2, ensure_ascii=False)
        except IOError as e:
            logger.error(f"Could not save BGM history: {e}")
