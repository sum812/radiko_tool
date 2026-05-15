# Cấu trúc
```
radiko_tool/
├── app_config.yaml             # global config (channels_dir, GUI prefs)
├── config.yaml                 # (file cũ - không còn được dùng, có thể xóa)
├── channels/
│   └── example_chuumori.yaml   # template cho 1 channel
├── main.py                     # CLI multi-channel
├── gui.py                      # GUI entry (PySide6)
├── gui_app/
│   ├── workers.py              # QThread: ProcessWorker, MonitorWorker, QtLogHandler
│   ├── log_viewer.py           # log widget có color theo level
│   ├── channel_editor.py       # 5 tab edit config: Radiko/Thumbnail/BGM/Video/Paths
│   ├── channel_sidebar.py      # list channels + New/Rename/Delete
│   ├── process_panel.py        # URL input + Auto monitor + progress + log + output list
│   └── main_window.py          # QMainWindow ghép tất cả
├── src/
│   ├── pipeline.py             # tách từ main.py - dùng chung CLI + GUI
│   ├── channel.py              # Channel + ChannelManager (load/save/rename/delete)
│   ├── bgm_manager.py          # đã fix edge case file ngắn 50-55s
│   ├── downloader.py, thumbnail.py, video_maker.py, monitor.py
├── setup.sh / setup.bat        # cài deps + tạo venv (Linux/Win)
├── run_gui.sh / run_gui.bat    # launcher
└── requirements.txt            # + PySide6
```

# Cách chạy
## Linux:

```
./setup.sh         # 1 lần
./run_gui.sh       # mở GUI
```

## Windows:
```
setup.bat          # 1 lần
run_gui.bat        # mở GUI
```

## CLI vẫn dùng được:
```
.venv/bin/python main.py --list-channels
.venv/bin/python main.py --create-channel "Chuumori Future"
.venv/bin/python main.py --channel chuumori_future --process "https://radiko.jp/#!/ts/QRR/..."
```

# Quy trình dùng GUI

Mở GUI → click + New ở sidebar trái → đặt tên channel.
Tab Paths xem music_dir rồi copy file nhạc vào folder đó.
Tab Radiko dán program_url → Ctrl+S lưu.
Dán URL tập radiko vào ô trên → click ▶ Process now → xem progress + log.
Bật ⏵ Start Auto Monitor nếu muốn tự động check tập mới mỗi N giây.
Double-click vào file trong list "Outputs" để mở file manager đến vị trí video.