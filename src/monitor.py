"""
monitor.py - Auto-monitor radiko program, phát hiện tập mới
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests

logger = logging.getLogger(__name__)


class ProgramMonitor:
    """
    Theo dõi chương trình radiko.jp để phát hiện tập mới.

    Radiko không có RSS chuẩn cho timefree/on-demand content,
    nên tool dùng 2 chiến lược:
      1. Radiko API v3 (timefree schedule) - lấy danh sách chương trình đã phát
      2. Fallback: yt-dlp --dump-json để check URL có valid không

    State được lưu vào JSON file để track tập đã xử lý.
    """

    RADIKO_PROGRAM_API = "https://radiko.jp/v3/program/station/weekly/{station_id}.xml"
    RADIKO_AREA_API = "https://radiko.jp/v3/program/now/JP13.xml"  # Tokyo area

    def __init__(self, config: dict):
        self.config = config
        monitor_cfg = config.get("monitor", {})
        paths_cfg = config.get("paths", {})

        self.check_interval = config.get("radiko", {}).get("check_interval_seconds", 3600)
        self.state_file = Path(paths_cfg.get("output_dir", "./output")) / "monitor_state.json"
        self.state_file.parent.mkdir(parents=True, exist_ok=True)

        self._state = self._load_state()

    def run_once(self, program_url: str, pipeline_callback) -> bool:
        """
        Kiểm tra 1 lần xem có tập mới không.
        Nếu có → gọi pipeline_callback(url, info)

        Returns:
            True nếu xử lý ít nhất 1 tập mới
        """
        new_episodes = self._check_for_new_episodes(program_url)

        if not new_episodes:
            logger.info("No new episodes found.")
            return False

        processed = 0
        for ep in new_episodes:
            ep_id = ep.get("id", ep.get("url", ""))
            if ep_id in self._state.get("processed_ids", []):
                logger.info(f"Episode already processed: {ep_id}")
                continue

            logger.info(f"New episode found: {ep.get('title', ep_id)}")
            try:
                success = pipeline_callback(ep.get("url", program_url), ep)
                if success:
                    self._mark_processed(ep_id)
                    processed += 1
            except Exception as e:
                logger.error(f"Pipeline failed for {ep_id}: {e}", exc_info=True)

        return processed > 0

    def run_loop(self, program_url: str, pipeline_callback) -> None:
        """
        Chạy vòng lặp vô hạn, kiểm tra định kỳ theo check_interval.
        Ctrl+C để dừng.
        """
        logger.info(f"Starting monitor loop. Check interval: {self.check_interval}s")
        logger.info("Press Ctrl+C to stop.")

        while True:
            logger.info(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Checking for new episodes...")
            try:
                self.run_once(program_url, pipeline_callback)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                logger.error(f"Monitor check failed: {e}", exc_info=True)

            logger.info(f"Next check in {self.check_interval}s...")
            time.sleep(self.check_interval)

    # ---------------------------------------------------------------
    # Episode detection
    # ---------------------------------------------------------------
    def _check_for_new_episodes(self, program_url: str) -> list[dict]:
        """
        Detect new episodes từ URL.

        Hỗ trợ 2 dạng URL radiko:
          - Timefree URL: https://radiko.jp/#!/ts/QRR/20260512220000
          - Program URL: https://radiko.jp/#!/prog/QRR/...

        Với single URL: check xem đã xử lý chưa.
        Với program page: parse để lấy list tập.
        """
        # Case 1: Single episode URL (timefree)
        if "/ts/" in program_url or "/#!/ts/" in program_url:
            episode_id = self._url_to_id(program_url)
            if episode_id not in self._state.get("processed_ids", []):
                return [{"url": program_url, "id": episode_id}]
            return []

        # Case 2: Program listing page → dùng yt-dlp playlist
        episodes = self._get_playlist_episodes(program_url)
        return episodes

    def _get_playlist_episodes(self, url: str) -> list[dict]:
        """Dùng yt-dlp --flat-playlist để lấy danh sách tập."""
        import subprocess
        import json as _json

        cookie_file = self.config.get("radiko", {}).get("cookie_file", "")
        cmd = ["yt-dlp", "--flat-playlist", "--dump-json", "--no-warnings"]
        if cookie_file and Path(cookie_file).exists():
            cmd += ["--cookies", cookie_file]
        cmd.append(url)

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=60, encoding="utf-8"
            )
            episodes = []
            for line in result.stdout.strip().split("\n"):
                line = line.strip()
                if not line:
                    continue
                try:
                    info = _json.loads(line)
                    episodes.append({
                        "url": info.get("url", info.get("webpage_url", url)),
                        "id": info.get("id", self._url_to_id(url)),
                        "title": info.get("title", ""),
                        "upload_date": info.get("upload_date", ""),
                    })
                except _json.JSONDecodeError:
                    continue
            return episodes
        except Exception as e:
            logger.warning(f"Could not fetch playlist: {e}")
            return []

    # ---------------------------------------------------------------
    # State management
    # ---------------------------------------------------------------
    def _mark_processed(self, episode_id: str) -> None:
        """Đánh dấu tập đã xử lý."""
        self._state.setdefault("processed_ids", [])
        if episode_id not in self._state["processed_ids"]:
            self._state["processed_ids"].append(episode_id)
            self._state["last_processed"] = datetime.now().isoformat()
            self._save_state()

    def _load_state(self) -> dict:
        if self.state_file.exists():
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"processed_ids": [], "last_processed": None}

    def _save_state(self) -> None:
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self._state, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Could not save monitor state: {e}")

    @staticmethod
    def _url_to_id(url: str) -> str:
        import hashlib
        return hashlib.md5(url.encode()).hexdigest()[:16]
