"""
video_maker.py - Ghép image + main audio + BGM thành MP4 bằng ffmpeg
"""

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class VideoMaker:
    """
    Tạo video từ:
      - 1 ảnh tĩnh (thumbnail 1920x1080)
      - Main audio (MP3 từ radiko - có thể dài hàng giờ)
      - BGM loop (MP3 50-55s, lặp để cover toàn bộ video, volume thấp)

    Output: MP4 H264/AAC 1920x1080
    """

    def __init__(self, config: dict):
        video_cfg = config.get("video", {})
        bgm_cfg = config.get("bgm", {})
        paths_cfg = config.get("paths", {})

        self.width = video_cfg.get("width", 1920)
        self.height = video_cfg.get("height", 1080)
        self.fps = video_cfg.get("fps", 1)
        self.video_codec = video_cfg.get("video_codec", "libx264")
        self.audio_codec = video_cfg.get("audio_codec", "aac")
        self.audio_bitrate = video_cfg.get("audio_bitrate", "192k")
        self.video_preset = video_cfg.get("video_preset", "fast")
        self.bgm_volume_db = bgm_cfg.get("volume_db", -15)

        self.output_dir = Path(paths_cfg.get("output_dir", "./output"))
        self.temp_dir = Path(paths_cfg.get("temp_dir", "./temp"))
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def create(
        self,
        thumbnail_path: Path,
        main_audio_path: Path,
        bgm_path: Optional[Path],
        output_filename: str,
    ) -> Optional[Path]:
        """
        Tạo video.

        Args:
            thumbnail_path: Ảnh tĩnh (JPG/PNG)
            main_audio_path: Audio chính (MP3)
            bgm_path: BGM clip (MP3, 50-55s) - None thì không có BGM
            output_filename: Tên file output (chỉ tên, không cần path)

        Returns:
            Path file MP4 đã tạo, hoặc None nếu thất bại
        """
        output_path = self.output_dir / output_filename

        if bgm_path and Path(bgm_path).exists():
            return self._create_with_bgm(
                thumbnail_path, main_audio_path, bgm_path, output_path
            )
        else:
            logger.warning("No BGM provided. Creating video without BGM.")
            return self._create_no_bgm(thumbnail_path, main_audio_path, output_path)

    # ---------------------------------------------------------------
    # FFmpeg pipelines
    # ---------------------------------------------------------------
    def _create_with_bgm(
        self,
        thumb: Path,
        main_audio: Path,
        bgm: Path,
        output: Path,
    ) -> Optional[Path]:
        """
        Pipeline ffmpeg:
          - Input 0: image (loop)
          - Input 1: main audio
          - Input 2: bgm (loop đến khi hết main audio)
          - filter_complex:
              [2:a] volume adjust → [bgm_vol]
              [1:a][bgm_vol] amix (duration=first) → [mixed]
          - Encode: video H264 + audio AAC
        """
        bgm_volume_factor = self._db_to_factor(self.bgm_volume_db)

        filter_complex = (
            f"[2:a]volume={bgm_volume_factor:.4f}[bgm_adj];"
            f"[1:a][bgm_adj]amix=inputs=2:duration=first:dropout_transition=2[aout]"
        )

        cmd = [
            "ffmpeg", "-y",
            # Input 0: image loop
            "-loop", "1",
            "-framerate", str(self.fps),
            "-i", str(thumb),
            # Input 1: main audio
            "-i", str(main_audio),
            # Input 2: BGM loop
            "-stream_loop", "-1",       # Loop BGM vô hạn
            "-i", str(bgm),
            # Filter
            "-filter_complex", filter_complex,
            # Mapping
            "-map", "0:v",
            "-map", "[aout]",
            # Video encode
            "-c:v", self.video_codec,
            "-preset", self.video_preset,
            "-crf", "23",
            "-vf", f"scale={self.width}:{self.height}:force_original_aspect_ratio=decrease,"
                   f"pad={self.width}:{self.height}:(ow-iw)/2:(oh-ih)/2:color=black",
            "-pix_fmt", "yuv420p",
            # Audio encode
            "-c:a", self.audio_codec,
            "-b:a", self.audio_bitrate,
            "-ar", "44100",
            # Kết thúc khi hết main audio
            "-shortest",
            str(output),
        ]

        return self._run_ffmpeg(cmd, output)

    def _create_no_bgm(
        self,
        thumb: Path,
        main_audio: Path,
        output: Path,
    ) -> Optional[Path]:
        """Pipeline đơn giản: image + audio, không có BGM."""
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1",
            "-framerate", str(self.fps),
            "-i", str(thumb),
            "-i", str(main_audio),
            "-c:v", self.video_codec,
            "-preset", self.video_preset,
            "-crf", "23",
            "-vf", f"scale={self.width}:{self.height}:force_original_aspect_ratio=decrease,"
                   f"pad={self.width}:{self.height}:(ow-iw)/2:(oh-ih)/2:color=black",
            "-pix_fmt", "yuv420p",
            "-c:a", self.audio_codec,
            "-b:a", self.audio_bitrate,
            "-ar", "44100",
            "-map", "0:v",
            "-map", "1:a",
            "-shortest",
            str(output),
        ]
        return self._run_ffmpeg(cmd, output)

    def _run_ffmpeg(self, cmd: list, output: Path) -> Optional[Path]:
        """Chạy ffmpeg command, trả về output path nếu thành công."""
        logger.info(f"Creating video: {output.name}")
        logger.debug(f"ffmpeg cmd: {' '.join(cmd)}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=7200,   # 2 giờ timeout
                encoding="utf-8",
            )

            if result.returncode != 0:
                logger.error(f"ffmpeg failed (code {result.returncode}):")
                # Chỉ log 1000 ký tự cuối của stderr (tránh spam log)
                logger.error(result.stderr[-1000:])
                return None

            if not output.exists():
                logger.error(f"ffmpeg succeeded but output not found: {output}")
                return None

            size_mb = output.stat().st_size / (1024 * 1024)
            logger.info(f"Video created: {output} ({size_mb:.1f} MB)")
            return output

        except FileNotFoundError:
            logger.error("ffmpeg not found. Please install ffmpeg.")
            raise
        except subprocess.TimeoutExpired:
            logger.error("ffmpeg timed out (>2 hours)")
            return None

    # ---------------------------------------------------------------
    # Utils
    # ---------------------------------------------------------------
    @staticmethod
    def _db_to_factor(db: float) -> float:
        """Convert dB → volume factor (linear). -15dB ≈ 0.178."""
        return 10 ** (db / 20)

    def cleanup_temp(self, *paths: Path) -> None:
        """Xóa file tạm sau khi xong."""
        for p in paths:
            try:
                if p and Path(p).exists():
                    Path(p).unlink()
                    logger.debug(f"Cleaned up: {p}")
            except Exception as e:
                logger.warning(f"Could not delete temp file {p}: {e}")
