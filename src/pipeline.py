"""
pipeline.py - Full pipeline: URL → audio → thumbnail → BGM → video

Tách ra từ main.py để cả CLI lẫn GUI cùng tái sử dụng.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from downloader import RadikoDownloader
from thumbnail import ThumbnailGenerator
from bgm_manager import BGMManager
from video_maker import VideoMaker

logger = logging.getLogger("pipeline")


# Step labels dùng cho progress callback
STEP_DOWNLOAD = "download"
STEP_THUMBNAIL = "thumbnail"
STEP_BGM = "bgm"
STEP_VIDEO = "video"
STEP_DONE = "done"


class RadikoPipeline:
    """
    Pipeline xử lý 1 URL radiko thành video MP4.

    Có hỗ trợ progress_callback(step, message) để GUI hook vào.
    """

    def __init__(
        self,
        config: dict,
        overlay_image: Optional[Path] = None,
        progress_callback: Optional[Callable[[str, str], None]] = None,
    ):
        self.config = config
        self.overlay_image = overlay_image
        self.progress_callback = progress_callback

        self.downloader = RadikoDownloader(config)
        self.thumb_gen = ThumbnailGenerator(config)
        self.bgm_mgr = BGMManager(config)
        self.video_maker = VideoMaker(config)

        self.temp_dir = Path(config.get("paths", {}).get("temp_dir", "./temp"))
        self.output_dir = Path(config.get("paths", {}).get("output_dir", "./output"))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _progress(self, step: str, message: str) -> None:
        logger.info(message)
        if self.progress_callback:
            try:
                self.progress_callback(step, message)
            except Exception as e:
                logger.warning(f"progress_callback error: {e}")

    def process_url(self, url: str, meta: Optional[dict] = None) -> Optional[Path]:
        """
        Xử lý 1 URL.

        Returns:
            Path file MP4 đã tạo, hoặc None nếu fail.
        """
        logger.info("=" * 60)
        logger.info(f"Processing: {url}")
        logger.info("=" * 60)

        temp_files: list[Path] = []

        try:
            # Step 1: Download
            self._progress(STEP_DOWNLOAD, "[1/4] Downloading audio...")
            audio_info = self.downloader.download_audio(url, self.temp_dir)
            if audio_info is None:
                logger.error("Audio download failed. Aborting.")
                return None

            mp3_path = audio_info["mp3_path"]
            episode_date = audio_info.get("date") or datetime.now()
            title = audio_info.get("safe_title", "radiko")
            temp_files.append(mp3_path)

            self._progress(
                STEP_DOWNLOAD,
                f"  → Audio: {mp3_path.name} ({episode_date.strftime('%Y-%m-%d')})",
            )

            # Step 2: Thumbnail
            self._progress(STEP_THUMBNAIL, "[2/4] Generating thumbnail...")
            thumb_path = self.temp_dir / f"thumb_{episode_date.strftime('%Y%m%d')}.jpg"
            thumb_path = self.thumb_gen.generate(
                date=episode_date,
                output_path=thumb_path,
                overlay_image=self.overlay_image,
            )
            temp_files.append(thumb_path)
            self._progress(STEP_THUMBNAIL, f"  → Thumbnail: {thumb_path.name}")

            # Step 3: BGM
            self._progress(STEP_BGM, "[3/4] Selecting BGM...")
            bgm_path = self.bgm_mgr.pick_bgm(self.temp_dir)
            if bgm_path:
                temp_files.append(bgm_path)
                self._progress(STEP_BGM, f"  → BGM: {bgm_path.name}")
            else:
                self._progress(STEP_BGM, "  → No BGM available. Proceeding without BGM.")

            # Step 4: Video
            self._progress(STEP_VIDEO, "[4/4] Creating video...")
            date_str = episode_date.strftime("%Y%m%d")
            output_filename = f"{date_str}_{title}.mp4"

            video_path = self.video_maker.create(
                thumbnail_path=thumb_path,
                main_audio_path=mp3_path,
                bgm_path=bgm_path,
                output_filename=output_filename,
            )

            if video_path is None:
                logger.error("Video creation failed.")
                return None

            size_mb = video_path.stat().st_size / (1024 * 1024)
            self._progress(STEP_DONE, f"✓ Done! {video_path} ({size_mb:.1f} MB)")
            return video_path

        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
            return None

        finally:
            logger.debug("Cleaning up temp files...")
            self.video_maker.cleanup_temp(*temp_files)
