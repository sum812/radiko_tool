"""
workers.py - QThread workers cho pipeline & monitor, plus Qt log handler.
"""

import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QThread, Signal

from pipeline import RadikoPipeline
from monitor import ProgramMonitor


# ================================================================
# Log handler bridging stdlib logging → Qt signals
# ================================================================
class QtLogHandler(logging.Handler, QObject):
    """
    Một logging.Handler emit ra Qt signal để hiển thị trong GUI.

    Dùng:
        handler = QtLogHandler()
        handler.log_signal.connect(log_widget.append_line)
        logging.getLogger().addHandler(handler)
    """

    log_signal = Signal(str, int)  # (formatted_message, levelno)

    def __init__(self):
        logging.Handler.__init__(self)
        QObject.__init__(self)
        self.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        ))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            self.log_signal.emit(msg, record.levelno)
        except Exception:
            self.handleError(record)


# ================================================================
# Process worker - chạy 1 URL qua pipeline
# ================================================================
class ProcessWorker(QThread):
    """
    Chạy RadikoPipeline.process_url trong thread riêng.

    Signals:
        step_changed(step_name, message)
        finished_ok(output_path_str)
        finished_fail(error_message)
    """

    step_changed = Signal(str, str)
    finished_ok = Signal(str)
    finished_fail = Signal(str)

    def __init__(
        self,
        config: dict,
        url: str,
        overlay_image: Optional[Path] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.config = config
        self.url = url
        self.overlay_image = overlay_image

    def run(self) -> None:
        try:
            pipeline = RadikoPipeline(
                self.config,
                overlay_image=self.overlay_image,
                progress_callback=lambda step, msg: self.step_changed.emit(step, msg),
            )
            result = pipeline.process_url(self.url)
            if result is None:
                self.finished_fail.emit("Pipeline failed. Xem log để biết chi tiết.")
            else:
                self.finished_ok.emit(str(result))
        except Exception as e:
            self.finished_fail.emit(f"Lỗi: {e}")


# ================================================================
# Monitor worker - polling URL theo interval
# ================================================================
class MonitorWorker(QThread):
    """
    Chạy ProgramMonitor.run_loop trong thread.

    Có cờ `_stop_flag` để dừng gracefully (vì run_loop dùng sleep, ta thay
    bằng vòng lặp riêng có kiểm tra stop).

    Signals:
        new_episode(url, info_dict)
        tick(message)
        stopped()
    """

    new_episode = Signal(str, dict)
    tick = Signal(str)
    stopped = Signal()

    def __init__(self, config: dict, program_url: str, parent=None):
        super().__init__(parent)
        self.config = config
        self.program_url = program_url
        self._stop_flag = False
        self.interval = int(config.get("radiko", {}).get("check_interval_seconds", 3600))

    def stop(self) -> None:
        self._stop_flag = True

    def run(self) -> None:
        monitor = ProgramMonitor(self.config)

        def callback(url: str, info: dict) -> bool:
            # Đẩy sự kiện new episode về main thread; main thread sẽ trigger ProcessWorker.
            self.new_episode.emit(url, info or {})
            # Return True để monitor đánh dấu đã xử lý (best effort - thực tế xử lý xảy ra ở main thread).
            return True

        while not self._stop_flag:
            self.tick.emit(f"[{datetime.now().strftime('%H:%M:%S')}] Checking for new episodes...")
            try:
                monitor.run_once(self.program_url, callback)
            except Exception as e:
                self.tick.emit(f"Monitor check failed: {e}")

            # Sleep theo từng giây để có thể stop nhanh
            for _ in range(self.interval):
                if self._stop_flag:
                    break
                time.sleep(1)

        self.stopped.emit()
