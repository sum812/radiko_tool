#!/bin/bash
# ============================================================
#  Radiko Tool - Setup Script (Linux / macOS)
# ============================================================

set -e

cd "$(dirname "$0")"

echo "=== Radiko Tool Setup ==="
echo ""

# --- Python ---
if ! command -v python3 &>/dev/null; then
    echo "[ERROR] Python 3 not found. Install from https://python.org"
    exit 1
fi
echo "[OK] Python: $(python3 --version)"

# --- ffmpeg ---
if ! command -v ffmpeg &>/dev/null; then
    echo "[WARN] ffmpeg not found."
    if command -v apt-get &>/dev/null; then
        echo "  → Installing ffmpeg via apt..."
        sudo apt-get update && sudo apt-get install -y ffmpeg
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y ffmpeg
    elif command -v pacman &>/dev/null; then
        sudo pacman -S --noconfirm ffmpeg
    elif command -v brew &>/dev/null; then
        echo "  → Installing ffmpeg via homebrew..."
        brew install ffmpeg
    else
        echo "[ERROR] Please install ffmpeg manually: https://ffmpeg.org/download.html"
        exit 1
    fi
fi
echo "[OK] ffmpeg: $(ffmpeg -version 2>&1 | head -1)"

# --- venv + ensurepip (Debian/Ubuntu tách ensurepip ra python$VER-venv) ---
PY_VER="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if ! python3 -c "import ensurepip" 2>/dev/null; then
    echo "[WARN] ensurepip thiếu (cần để tạo venv). Cài python$PY_VER-venv..."
    if command -v apt-get &>/dev/null; then
        sudo apt-get update
        sudo apt-get install -y "python$PY_VER-venv" || sudo apt-get install -y python3-venv || {
            echo "[ERROR] Không cài được python$PY_VER-venv qua apt."
            echo "  Thử: sudo apt install python$PY_VER-venv python$PY_VER-dev"
            echo "  Hoặc downgrade về Python 3.13 (PySide6 có thể chưa support 3.14)"
            exit 1
        }
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y python3-virtualenv
    else
        echo "[ERROR] Không nhận diện được package manager. Cài venv thủ công."
        exit 1
    fi
fi

# --- Qt runtime deps (Linux only) ---
# PySide6 cần một vài lib hệ thống trên minimal Linux
if [[ "$(uname -s)" == "Linux" ]] && command -v apt-get &>/dev/null; then
    echo ""
    echo "=== Checking Qt runtime libs ==="
    sudo apt-get install -y --no-install-recommends \
        libxcb-cursor0 libxcb-xinerama0 libxkbcommon-x11-0 \
        libgl1 libegl1 libfontconfig1 libdbus-1-3 \
        2>/dev/null || echo "[WARN] Một số lib không cài được (có thể đã có sẵn)"
fi

# --- venv ---
VENV_DIR=".venv"
if [ ! -f "$VENV_DIR/bin/activate" ]; then
    if [ -d "$VENV_DIR" ]; then
        echo "[WARN] $VENV_DIR tồn tại nhưng broken (thiếu bin/activate). Xóa và tạo lại..."
        rm -rf "$VENV_DIR"
    fi
    echo ""
    echo "=== Creating virtualenv: $VENV_DIR ==="
    python3 -m venv "$VENV_DIR" || {
        echo "[ERROR] Tạo venv thất bại. Thử thủ công:"
        echo "  sudo apt install python$PY_VER-venv"
        exit 1
    }
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
echo "[OK] venv: $(which python3)"

# --- Python packages ---
echo ""
echo "=== Installing Python packages ==="
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt

# --- Directories ---
echo ""
echo "=== Creating directories ==="
mkdir -p channels output temp
echo "[OK] Directories created: channels/, output/, temp/"

echo ""
echo "=== Setup complete! ==="
echo ""
echo "Next steps:"
echo "  1. Chạy GUI:   ./run_gui.sh"
echo "  2. Hoặc CLI:   ./.venv/bin/python main.py --list-channels"
echo "  3. Tạo channel:  ./.venv/bin/python main.py --create-channel \"My Show\""
echo ""
