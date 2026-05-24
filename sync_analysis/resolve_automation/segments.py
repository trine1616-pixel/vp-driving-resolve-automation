from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .config import DEFAULT_FPS


CURRENT_RENDER_SETTINGS = "현재 Resolve 렌더 설정"


@dataclass
class Segment:
    take_name: str
    timeline_name: str
    segment_name: str
    in_timecode: str
    out_timecode: str
    duration: str
    render_preset: str
    created_at: str
    mark_in: int
    mark_out: int


def segments_file_for_take(take_folder: Path, take_name: str | None = None) -> Path:
    name = take_name or Path(take_folder).name
    return Path(take_folder) / f"{name}_segments.json"


def load_segments(path: Path) -> list[Segment]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Segment(**item) for item in data.get("segments", [])]


def save_segments(path: Path, take_name: str, timeline_name: str, segments: list[Segment]) -> None:
    payload = {
        "take_name": take_name,
        "timeline_name": timeline_name,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "segments": [asdict(segment) for segment in segments],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def frames_to_timecode(frame: int, fps: float = DEFAULT_FPS) -> str:
    fps_int = max(1, round(fps))
    total_seconds, frames = divmod(max(0, int(frame)), fps_int)
    minutes_total, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes_total, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}:{frames:02d}"


def duration_label(mark_in: int, mark_out: int, fps: float = DEFAULT_FPS) -> str:
    frames = max(0, int(mark_out) - int(mark_in) + 1)
    fps_int = max(1, round(fps))
    total_seconds, frame_part = divmod(frames, fps_int)
    minutes_total, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes_total, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}:{frame_part:02d}"


def safe_filename_part(text: str) -> str:
    cleaned = re.sub(r"[^\w가-힣.-]+", "_", text.strip(), flags=re.UNICODE)
    return cleaned.strip("_") or "segment"


def render_filename(take_name: str, index: int, segment_name: str) -> str:
    return f"{safe_filename_part(take_name)}_{index:02d}_{safe_filename_part(segment_name)}_9up_preview"
