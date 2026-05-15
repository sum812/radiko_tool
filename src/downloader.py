"""
downloader.py - Download audio từ radiko.jp bằng yt-dlp
"""

import os
import re
import json
import logging
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class RadikoDownloader:
    """
    Wrapper yt-dlp để download audio từ radiko.jp.
    - Tự động detect title, date từ metadata
    - Convert sang MP3
    - Hỗ trợ cookie file cho premium account
    """

    def __init__(self, config: dict):
        self.config = config
        self.cookie_file = config.get("radiko", {}).get("cookie_file", "")
        self.temp_dir = Path(config.get("paths", {}).get("temp_dir", "./temp"))
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def _build_ytdlp_cmd(self, url: str, output_path: str, audio_only: bool = True) -> list:
        """Build yt-dlp command với các option cần thiết."""
        cmd = ["yt-dlp"]

        # Cookie file (cho radiko premium)
        if self.cookie_file and Path(self.cookie_file).exists():
            cmd += ["--cookies", self.cookie_file]

        if audio_only:
            cmd += [
                "-x",                          # Extract audio
                "--audio-format", "mp3",       # Convert sang MP3
                "--audio-quality", "0",        # Best quality
            ]
        else:
            cmd += [
                "-f", "bestaudio",
            ]

        cmd += [
            "--no-playlist",
            "--write-info-json",               # Lưu metadata
            "-o", output_path,
            url,
        ]

        return cmd

    def get_info(self, url: str) -> Optional[dict]:
        """
        Lấy metadata của video/audio mà không download.
        Returns dict với: title, upload_date, duration, id, ...
        """
        cmd = ["yt-dlp", "--dump-json", "--no-playlist"]
        if self.cookie_file and Path(self.cookie_file).exists():
            cmd += ["--cookies", self.cookie_file]
        cmd.append(url)

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
                encoding="utf-8",
            )
            if result.returncode != 0:
                logger.error(f"yt-dlp info failed: {result.stderr}")
                return None

            # yt-dlp có thể trả về nhiều dòng JSON (playlist), lấy dòng đầu
            first_line = result.stdout.strip().split("\n")[0]
            return json.loads(first_line)

        except subprocess.TimeoutExpired:
            logger.error("yt-dlp info timed out")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse yt-dlp JSON: {e}")
            return None
        except FileNotFoundError:
            logger.error("yt-dlp not found. Run: pip install yt-dlp")
            raise

    def download_audio(self, url: str, output_dir: Optional[Path] = None) -> Optional[dict]:
        """
        Download audio từ URL, convert sang MP3.

        Returns:
            dict với keys:
                - mp3_path: Path file MP3 đã download
                - title: Tiêu đề chương trình
                - date: datetime object của ngày phát sóng
                - duration: Độ dài (giây)
                - episode_id: ID unique của tập (để track đã xử lý)
        """
        if output_dir is None:
            output_dir = self.temp_dir

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Lấy metadata trước
        logger.info(f"Fetching metadata: {url}")
        info = self.get_info(url)

        if info is None:
            logger.error("Could not fetch metadata, attempting blind download...")
            info = {}

        # Parse metadata
        title = info.get("title", "radiko_audio")
        episode_id = info.get("id", self._url_to_id(url))
        duration = info.get("duration", 0)

        # Parse upload_date: "20260512" → datetime
        upload_date_str = info.get("upload_date", "")
        episode_date = self._parse_date(upload_date_str)

        # Sanitize title cho filename
        safe_title = self._sanitize_filename(title)
        date_str = episode_date.strftime("%Y%m%d") if episode_date else "unknown"
        output_template = str(output_dir / f"{date_str}_{safe_title}.%(ext)s")

        # Download
        cmd = self._build_ytdlp_cmd(url, output_template, audio_only=True)
        logger.info(f"Downloading: {title}")
        logger.debug(f"Command: {' '.join(cmd)}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3600,   # 1 giờ timeout cho radio dài
                encoding="utf-8",
            )

            if result.returncode != 0:
                logger.error(f"yt-dlp download failed:\n{result.stderr}")
                return None

            # Tìm file MP3 vừa tạo
            mp3_files = list(output_dir.glob(f"{date_str}_{safe_title}*.mp3"))
            if not mp3_files:
                # Fallback: tìm MP3 mới nhất trong thư mục
                mp3_files = sorted(
                    output_dir.glob("*.mp3"),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )

            if not mp3_files:
                logger.error("Downloaded file not found (no .mp3 in output dir)")
                return None

            mp3_path = mp3_files[0]
            logger.info(f"Download complete: {mp3_path}")

            return {
                "mp3_path": mp3_path,
                "title": title,
                "safe_title": safe_title,
                "date": episode_date,
                "duration": duration,
                "episode_id": episode_id,
                "url": url,
            }

        except subprocess.TimeoutExpired:
            logger.error("Download timed out (>1 hour)")
            return None
        except FileNotFoundError:
            logger.error("yt-dlp not found. Run: pip install yt-dlp")
            raise

    def get_audio_duration(self, audio_path: Path) -> float:
        """Dùng ffprobe để lấy độ dài file audio (giây)."""
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json",
            str(audio_path),
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            data = json.loads(result.stdout)
            return float(data["format"]["duration"])
        except Exception as e:
            logger.warning(f"Could not get duration for {audio_path}: {e}")
            return 0.0

    @staticmethod
    def _parse_date(date_str: str) -> Optional[datetime]:
        """Parse yt-dlp date format YYYYMMDD → datetime."""
        if not date_str or len(date_str) < 8:
            return datetime.now()
        try:
            return datetime.strptime(date_str[:8], "%Y%m%d")
        except ValueError:
            return datetime.now()

    @staticmethod
    def _sanitize_filename(name: str) -> str:
        """Loại bỏ ký tự đặc biệt khỏi tên file."""
        # Thay ký tự không hợp lệ bằng _
        safe = re.sub(r'[\\/*?:"<>|#\n\r\t]', "_", name)
        # Rút gọn nếu quá dài
        return safe[:80].strip("_. ")

    @staticmethod
    def _url_to_id(url: str) -> str:
        """Tạo ID từ URL (hash ngắn) khi không có metadata."""
        import hashlib
        return hashlib.md5(url.encode()).hexdigest()[:12]
