#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

APP_NAME="VP Driving 9up TC Prep"
ZIP_NAME="VP_Driving_9up_TC_Prep_mac_$(uname -m).zip"
FFPROBE_PATH="${FFPROBE_PATH:-$(command -v ffprobe || true)}"

if [[ -z "$FFPROBE_PATH" || ! -x "$FFPROBE_PATH" ]]; then
  echo "ffprobe를 찾지 못했습니다. Homebrew가 있다면 'brew install ffmpeg' 후 다시 실행하세요." >&2
  exit 1
fi

if [[ ! -x ".venv/bin/python" ]]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install -r requirements.txt -r requirements-build.txt

rm -rf build "dist/${APP_NAME}.app" "dist/${ZIP_NAME}"

.venv/bin/python -m PyInstaller \
  --noconfirm \
  --clean \
  --windowed \
  --name "$APP_NAME" \
  --paths sync_analysis \
  --add-binary "${FFPROBE_PATH}:bin" \
  packaging/macos_entry.py

codesign --force --deep --sign - "dist/${APP_NAME}.app"
ditto -c -k --sequesterRsrc --keepParent "dist/${APP_NAME}.app" "dist/${ZIP_NAME}"

echo "앱 생성 완료: ${ROOT_DIR}/dist/${APP_NAME}.app"
echo "배포 ZIP 생성 완료: ${ROOT_DIR}/dist/${ZIP_NAME}"
