#!/usr/bin/env python3
"""
Radiko Tool - CLI
Tự động download audio từ radiko.jp và tạo video có thumbnail + BGM.

Multi-channel: mỗi show là 1 file YAML trong thư mục channels/.

Usage:
    # Liệt kê channels
    python main.py --list-channels

    # Tạo channel mới
    python main.py --create-channel "Chuumori Future"

    # Xử lý 1 URL với channel cụ thể
    python main.py --channel chuumori_future --process "https://radiko.jp/#!/ts/QRR/20260512220000"

    # Monitor tự động channel
    python main.py --channel chuumori_future --monitor

    # Tạo thumbnail thử
    python main.py --channel chuumori_future --thumbnail-only --date 2026-05-12

    # Stats BGM của channel
    python main.py --channel chuumori_future --bgm-stats
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

# Thêm src/ vào path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from channel import ChannelManager, Channel
from pipeline import RadikoPipeline
from thumbnail import ThumbnailGenerator
from bgm_manager import BGMManager
from monitor import ProgramMonitor


# ================================================================
# Logging
# ================================================================
def setup_logging(log_file: str = None, verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    handlers = [logging.StreamHandler(sys.stdout)]
    if log_file:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
    )


# ================================================================
# Channel resolver
# ================================================================
def resolve_channel(mgr: ChannelManager, slug: str) -> Channel:
    ch = mgr.get_channel(slug)
    if ch is None:
        available = [c.slug for c in mgr.list_channels()]
        print(f"[ERROR] Channel '{slug}' không tồn tại.")
        if available:
            print(f"  Available: {', '.join(available)}")
        else:
            print("  Chưa có channel nào. Tạo bằng: --create-channel \"<name>\"")
        sys.exit(1)
    return ch


# ================================================================
# Commands
# ================================================================
def cmd_list_channels(mgr: ChannelManager) -> None:
    channels = mgr.list_channels()
    if not channels:
        print("Chưa có channel nào. Tạo bằng: python main.py --create-channel \"<name>\"")
        return
    print(f"=== Channels ({len(channels)}) ===")
    for ch in channels:
        url = ch.config.get("radiko", {}).get("program_url", "")
        monitor_on = ch.config.get("monitor", {}).get("enabled", False)
        flag = "[MON]" if monitor_on else "     "
        print(f"  {flag} {ch.slug:30s} → {ch.name}")
        if url:
            print(f"           url: {url}")


def cmd_create_channel(mgr: ChannelManager, name: str) -> None:
    try:
        ch = mgr.create_channel(name)
        print(f"[OK] Created channel: {ch.slug} ({ch.name})")
        print(f"     File: {ch.file_path}")
        print(f"     Music dir: {ch.config['paths']['music_dir']}")
        print(f"     Output dir: {ch.config['paths']['output_dir']}")
        print()
        print("Bước tiếp theo:")
        print(f"  1. Bỏ file nhạc vào: {ch.config['paths']['music_dir']}")
        print(f"  2. Sửa program_url trong: {ch.file_path}")
        print(f"  3. python main.py --channel {ch.slug} --process <radiko_url>")
    except FileExistsError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)


def cmd_process_url(ch: Channel, url: str, overlay: str = None) -> None:
    ch.ensure_dirs()
    overlay_path = Path(overlay) if overlay else _channel_overlay(ch)
    pipeline = RadikoPipeline(ch.config, overlay_image=overlay_path)
    result = pipeline.process_url(url)
    sys.exit(0 if result else 1)


def cmd_monitor(ch: Channel, once: bool = False, overlay: str = None) -> None:
    program_url = ch.config.get("radiko", {}).get("program_url", "")
    if not program_url:
        print(f"[ERROR] Channel '{ch.slug}' chưa có program_url. Sửa trong: {ch.file_path}")
        sys.exit(1)

    ch.ensure_dirs()
    overlay_path = Path(overlay) if overlay else _channel_overlay(ch)
    pipeline = RadikoPipeline(ch.config, overlay_image=overlay_path)
    monitor = ProgramMonitor(ch.config)

    def on_new_episode(url, info):
        return pipeline.process_url(url, meta=info) is not None

    if once:
        monitor.run_once(program_url, on_new_episode)
    else:
        try:
            monitor.run_loop(program_url, on_new_episode)
        except KeyboardInterrupt:
            print("\n[INFO] Monitor stopped.")


def cmd_thumbnail_only(ch: Channel, date_str: str = None, overlay: str = None) -> None:
    if date_str:
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            print(f"[ERROR] Invalid date format: {date_str}. Use YYYY-MM-DD")
            sys.exit(1)
    else:
        date = datetime.now()

    ch.ensure_dirs()
    gen = ThumbnailGenerator(ch.config)
    overlay_path = Path(overlay) if overlay else _channel_overlay(ch)
    output = gen.generate(date=date, overlay_image=overlay_path)
    print(f"Thumbnail created: {output}")


def cmd_bgm_stats(ch: Channel) -> None:
    ch.ensure_dirs()
    mgr = BGMManager(ch.config)
    stats = mgr.get_all_stats()
    print(f"\n=== BGM Statistics: {ch.name} ===")
    print(f"  Music dir:         {ch.config['paths']['music_dir']}")
    print(f"  Total segments:    {stats['total_segments']}")
    print(f"  Used segments:     {stats['used_segments']}")
    print(f"  Remaining:         {stats['remaining']}")
    print(f"  History resets:    {stats['reset_count']}")
    print()


def _channel_overlay(ch: Channel) -> Path | None:
    """Lấy overlay_image từ config nếu có."""
    p = ch.config.get("thumbnail", {}).get("overlay_image", "")
    if p and Path(p).exists():
        return Path(p)
    return None


# ================================================================
# Entry
# ================================================================
def main():
    parser = argparse.ArgumentParser(
        description="Radiko Tool - Multi-channel CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument("--channels-dir", default="channels",
                        help="Thư mục chứa channel YAML (default: channels/)")
    parser.add_argument("--channel", help="Slug của channel (xem bằng --list-channels)")
    parser.add_argument("--verbose", "-v", action="store_true")
    parser.add_argument("--overlay", help="Override overlay image path")

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list-channels", action="store_true")
    mode.add_argument("--create-channel", metavar="NAME")
    mode.add_argument("--process", metavar="URL", help="Xử lý 1 URL")
    mode.add_argument("--monitor", action="store_true")
    mode.add_argument("--thumbnail-only", action="store_true")
    mode.add_argument("--bgm-stats", action="store_true")

    parser.add_argument("--once", action="store_true", help="(--monitor) Chỉ check 1 lần")
    parser.add_argument("--date", help="(--thumbnail-only) YYYY-MM-DD")

    args = parser.parse_args()

    mgr = ChannelManager(args.channels_dir)

    # Commands không cần channel
    if args.list_channels:
        setup_logging(verbose=args.verbose)
        cmd_list_channels(mgr)
        return
    if args.create_channel:
        setup_logging(verbose=args.verbose)
        cmd_create_channel(mgr, args.create_channel)
        return

    # Các command còn lại cần channel
    if not args.channel:
        print("[ERROR] Cần --channel <slug>. Xem channels bằng --list-channels.")
        sys.exit(1)

    ch = resolve_channel(mgr, args.channel)

    log_file = ch.config.get("monitor", {}).get("log_file") if args.monitor else None
    setup_logging(log_file=log_file, verbose=args.verbose)

    if args.process:
        cmd_process_url(ch, args.process, overlay=args.overlay)
    elif args.monitor:
        cmd_monitor(ch, once=args.once, overlay=args.overlay)
    elif args.thumbnail_only:
        cmd_thumbnail_only(ch, date_str=args.date, overlay=args.overlay)
    elif args.bgm_stats:
        cmd_bgm_stats(ch)


if __name__ == "__main__":
    main()
