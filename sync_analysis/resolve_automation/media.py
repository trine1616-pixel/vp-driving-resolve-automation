from __future__ import annotations

from dataclasses import dataclass
import re
from pathlib import Path

from .config import CAMERA_ORDER


VIDEO_EXTENSIONS = {".mp4", ".mov", ".mxf", ".avi", ".m4v"}


@dataclass(frozen=True)
class CameraFileStatus:
    camera: str
    path: Path | None
    status: str
    duplicates: list[Path]


def camera_id(name_or_path) -> str | None:
    name = Path(name_or_path).name
    match = re.match(r"(?:CAM)?(\d+)(?:\s+|_)", name)
    return match.group(1) if match else None


def collect_numbered_media(folder: Path) -> tuple[list[Path], dict[str, Path], list[str]]:
    files = [p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS]
    by_camera: dict[str, Path] = {}
    for path in files:
        cam = camera_id(path.name)
        if cam in CAMERA_ORDER:
            by_camera[cam] = path.resolve()

    ordered = [by_camera[cam] for cam in CAMERA_ORDER if cam in by_camera]
    missing = [cam for cam in CAMERA_ORDER if cam not in by_camera]
    return ordered, by_camera, missing


def inspect_numbered_media(folder: Path) -> list[CameraFileStatus]:
    files = [p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS]
    grouped: dict[str, list[Path]] = {camera: [] for camera in CAMERA_ORDER}
    for path in files:
        cam = camera_id(path.name)
        if cam in grouped:
            grouped[cam].append(path.resolve())

    statuses: list[CameraFileStatus] = []
    for camera in CAMERA_ORDER:
        matches = sorted(grouped[camera], key=lambda p: p.name)
        if not matches:
            statuses.append(CameraFileStatus(camera=camera, path=None, status="missing", duplicates=[]))
        elif len(matches) == 1:
            statuses.append(CameraFileStatus(camera=camera, path=matches[0], status="ready", duplicates=[]))
        else:
            statuses.append(CameraFileStatus(camera=camera, path=matches[0], status="duplicate", duplicates=matches[1:]))
    return statuses
