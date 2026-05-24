#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SRC_DIR}/.." && pwd)"
PY_SCRIPT="${PROJECT_DIR}/apply_resolve_9up_layout.py"
LUA_SRC="${SRC_DIR}/Apply 9up Preview Layout.lua"

SYSTEM_UTILITY="/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility"
USER_UTILITY="${HOME}/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility"

if [[ ! -f "${PY_SCRIPT}" ]]; then
  echo "Missing Python script: ${PY_SCRIPT}" >&2
  exit 1
fi

mkdir -p "${SYSTEM_UTILITY}" 2>/dev/null || mkdir -p "${USER_UTILITY}"

if [[ -w "${SYSTEM_UTILITY}" ]]; then
  DEST="${SYSTEM_UTILITY}/Apply 9up Preview Layout.lua"
else
  DEST="${USER_UTILITY}/Apply 9up Preview Layout.lua"
fi

python3 - "${LUA_SRC}" "${DEST}" "${PY_SCRIPT}" <<'PY'
from pathlib import Path
import sys

src = Path(sys.argv[1])
dest = Path(sys.argv[2])
py_script = Path(sys.argv[3]).resolve()

text = src.read_text(encoding="utf-8")
text = text.replace(
    'local script_path = "/Users/trine/Documents/vp_driving/sync_analysis/apply_resolve_9up_layout.py"',
    f'local script_path = "{py_script}"',
)
dest.write_text(text, encoding="utf-8")
PY

chmod 755 "${DEST}"
xattr -c "${DEST}" 2>/dev/null || true

echo "Installed Resolve script:"
echo "${DEST}"
echo
echo "Restart DaVinci Resolve, then run:"
echo "Workspace > Scripts > Utility > Apply 9up Preview Layout"
