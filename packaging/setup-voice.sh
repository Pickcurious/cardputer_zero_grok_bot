#!/bin/sh
# Install the optional Vosk engine and the small English model.
# Run as the device user. Root is used only if unzip or python3-venv is missing.
set -eu

MODEL_URL="https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
MODEL_NAME="vosk-model-small-en-us-0.15"
MODEL_ROOT="${HOME}/.config/grok-bots/vosk-model"
VENV="${HOME}/.local/share/grok-bots/venv"
# Refuse only when real RAM is under 32 MB, or RAM plus swap is under 350 MB.
# Under 300 MB of real RAM is a warning: the first model load will be slow.
FLOOR_RAM_KB=32768
WARN_RAM_KB=307200
MIN_TOTAL_KB=358400
# Zip is about 40 MB. Unpacked model plus the venv need headroom.
MIN_DISK_KB=250000
MIN_DISK_MODEL_PRESENT_KB=80000

say() {
  printf '%s\n' "$*"
}

if [ "$(id -u)" -eq 0 ]; then
  say "Run this as your device user, not root."
  say "Example: /usr/share/grok-bots/setup-voice.sh"
  exit 1
fi

if [ -z "${HOME:-}" ] || [ ! -d "$HOME" ]; then
  say "HOME is not a directory. Log in as the device user and run this again."
  exit 1
fi

mem_kb() {
  awk '/^MemAvailable:/ { print $2; exit }' /proc/meminfo
}

swap_kb() {
  awk '/^SwapFree:/ { print $2; exit }' /proc/meminfo
}

disk_kb() {
  df -Pk "$1" | awk 'NR==2 { print $4 }'
}

model_ready() {
  [ -f "$MODEL_ROOT/conf/model.conf" ] && return 0
  [ -f "$MODEL_ROOT/$MODEL_NAME/conf/model.conf" ] && return 0
  return 1
}

venv_ready() {
  [ -x "$VENV/bin/python3" ]
}

say "[1/4] Checking free memory and disk"
if [ ! -r /proc/meminfo ]; then
  say "Cannot read /proc/meminfo."
  exit 1
fi
RAM_KB=$(mem_kb || true)
if [ -z "$RAM_KB" ]; then
  say "MemAvailable is missing from /proc/meminfo."
  exit 1
fi
SWAP_KB=$(swap_kb || true)
if [ -z "$SWAP_KB" ]; then
  SWAP_KB=0
fi
TOTAL_KB=$((RAM_KB + SWAP_KB))
DISK_KB=$(disk_kb "$HOME" || true)
if [ -z "$DISK_KB" ]; then
  say "Cannot read free disk space for $HOME."
  exit 1
fi
say "RAM available: ${RAM_KB} kB. Swap free: ${SWAP_KB} kB. Disk free on home: ${DISK_KB} kB."
if [ "$RAM_KB" -lt "$FLOOR_RAM_KB" ]; then
  say "Not enough real RAM. Have ${RAM_KB} kB free, need at least ${FLOOR_RAM_KB} kB even with swap."
  exit 1
fi
if [ "$TOTAL_KB" -lt "$MIN_TOTAL_KB" ]; then
  say "Not enough memory. RAM plus swap is ${TOTAL_KB} kB, need at least ${MIN_TOTAL_KB} kB."
  exit 1
fi
if [ "$RAM_KB" -lt "$WARN_RAM_KB" ]; then
  say "Warning: under 300 MB of real RAM is free. Swap will be used. The first load will be slow."
fi
if model_ready && venv_ready; then
  NEED_DISK=$MIN_DISK_MODEL_PRESENT_KB
else
  NEED_DISK=$MIN_DISK_KB
fi
if [ "$DISK_KB" -lt "$NEED_DISK" ]; then
  say "Not enough free disk. Have ${DISK_KB} kB, need at least ${NEED_DISK} kB."
  exit 1
fi

say "[2/4] Checking unzip and python3-venv"
need_pkgs=""
if ! command -v unzip >/dev/null 2>&1; then
  need_pkgs="$need_pkgs unzip"
fi
if ! command -v espeak-ng >/dev/null 2>&1; then
  need_pkgs="$need_pkgs espeak-ng"
fi
if ! python3 -c 'import ensurepip' >/dev/null 2>&1; then
  need_pkgs="$need_pkgs python3-venv"
fi
if [ -n "$need_pkgs" ]; then
  say "Installing with sudo:${need_pkgs}"
  sudo apt-get update
  # shellcheck disable=SC2086
  sudo apt-get install -y $need_pkgs
fi
if ! python3 -c 'import ensurepip' >/dev/null 2>&1; then
  say "python3-venv is still missing. Install it, then run this script again."
  exit 1
fi

say "[3/4] Installing the vosk Python package"
mkdir -p "$HOME/.local/share/grok-bots"
if venv_ready; then
  say "Using the existing venv at $VENV"
else
  say "Creating $VENV"
  python3 -m venv "$VENV"
fi
"$VENV/bin/python3" -m pip install --disable-pip-version-check vosk
"$VENV/bin/python3" -c 'import vosk; print("vosk import ok")'

say "[4/4] Installing the speech model"
mkdir -p "$MODEL_ROOT"
if model_ready; then
  say "Speech model already present in $MODEL_ROOT"
else
  zip=$(mktemp "${TMPDIR:-/tmp}/vosk-small.XXXXXX.zip")
  cleanup() {
    rm -f "$zip"
  }
  trap cleanup EXIT
  say "Downloading $MODEL_URL"
  python3 - "$MODEL_URL" "$zip" << 'PY'
import sys
import urllib.request

url, dest = sys.argv[1], sys.argv[2]

def hook(block, block_size, total):
    if not total or total < 0:
        return
    got = min(total, block * block_size)
    pct = got * 100 // total
    sys.stdout.write("\rDownloading model... %d%%" % pct)
    sys.stdout.flush()

urllib.request.urlretrieve(url, dest, hook)
sys.stdout.write("\n")
PY
  if command -v unzip >/dev/null 2>&1; then
    unzip -o -q "$zip" -d "$MODEL_ROOT"
  else
    say "unzip is not installed. Unpacking with Python."
    python3 - "$zip" "$MODEL_ROOT" << 'PY'
import sys
import zipfile

zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])
PY
  fi
  rm -f "$zip"
  trap - EXIT
fi

if ! model_ready; then
  say "The model unpacked, but conf/model.conf is not in $MODEL_ROOT."
  exit 1
fi

say "Speech engine and model are installed."
say "Model: $MODEL_ROOT"
say "Python: $VENV/bin/python3"
say "Quit Grok Bots if it is open (hold ESC), open it again, and hold Tab."
say "The footer No speech model means this model directory is missing."
say "The footer No speech engine means this venv does not import vosk."
say "Alt or Opt reads the latest bot reply aloud (espeak-ng, ES8389 speaker)."
