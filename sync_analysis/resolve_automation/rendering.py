from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .config import DEFAULT_HEIGHT, DEFAULT_WIDTH
from .resolve_api import connect, set_current_timeline
from .segments import (
    CURRENT_RENDER_SETTINGS,
    Segment,
    duration_label,
    frames_to_timecode,
    render_filename,
)


@dataclass
class CurrentMarkResult:
    timeline_name: str
    mark_in: int
    mark_out: int
    in_timecode: str
    out_timecode: str
    duration: str


@dataclass
class RenderQueueResult:
    job_ids: list[str]
    started: bool


def current_timeline_name() -> str:
    ctx = connect()
    timeline = ctx.project.GetCurrentTimeline()
    if timeline is None:
        raise RuntimeError("현재 Resolve 타임라인을 찾을 수 없습니다.")
    return timeline.GetName()


def read_current_mark(timeline_name: str | None = None) -> CurrentMarkResult:
    ctx = connect()
    timeline = set_current_timeline(ctx.project, timeline_name) if timeline_name else ctx.project.GetCurrentTimeline()
    if timeline is None:
        raise RuntimeError("현재 Resolve 타임라인을 찾을 수 없습니다.")

    marks = timeline.GetMarkInOut() or {}
    selected = marks.get("video") or marks.get("all") or marks.get("audio")
    if not selected or "in" not in selected or "out" not in selected:
        raise RuntimeError("현재 타임라인에 In/Out이 설정되어 있지 않습니다.")

    mark_in = int(selected["in"])
    mark_out = int(selected["out"])
    if mark_out <= mark_in:
        raise RuntimeError("Out 지점이 In 지점보다 뒤에 있어야 합니다.")

    return CurrentMarkResult(
        timeline_name=timeline.GetName(),
        mark_in=mark_in,
        mark_out=mark_out,
        in_timecode=frames_to_timecode(mark_in),
        out_timecode=frames_to_timecode(mark_out),
        duration=duration_label(mark_in, mark_out),
    )


def segment_from_current_mark(
    take_name: str,
    segment_name: str,
    render_preset: str = CURRENT_RENDER_SETTINGS,
    timeline_name: str | None = None,
) -> Segment:
    mark = read_current_mark(timeline_name)
    return Segment(
        take_name=take_name,
        timeline_name=mark.timeline_name,
        segment_name=segment_name,
        in_timecode=mark.in_timecode,
        out_timecode=mark.out_timecode,
        duration=mark.duration,
        render_preset=render_preset or CURRENT_RENDER_SETTINGS,
        created_at=datetime.now().isoformat(timespec="seconds"),
        mark_in=mark.mark_in,
        mark_out=mark.mark_out,
    )


def queue_segments_for_render(
    segments: list[Segment],
    target_dir: Path,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    start_rendering: bool = False,
) -> RenderQueueResult:
    if not segments:
        raise ValueError("렌더 큐에 넣을 구간이 없습니다.")

    target_dir = Path(target_dir).expanduser()
    target_dir.mkdir(parents=True, exist_ok=True)

    ctx = connect()
    ctx.resolve.OpenPage("deliver")
    job_ids: list[str] = []

    for index, segment in enumerate(segments, start=1):
        timeline = set_current_timeline(ctx.project, segment.timeline_name)
        ctx.project.SetCurrentTimeline(timeline)

        if segment.render_preset and segment.render_preset != CURRENT_RENDER_SETTINGS:
            if not ctx.project.LoadRenderPreset(segment.render_preset):
                raise RuntimeError(f"렌더 프리셋을 불러오지 못했습니다: {segment.render_preset}")

        ctx.project.SetCurrentRenderMode(1)
        settings = {
            "SelectAllFrames": False,
            "MarkIn": int(segment.mark_in),
            "MarkOut": int(segment.mark_out),
            "TargetDir": str(target_dir),
            "CustomName": render_filename(segment.take_name, index, segment.segment_name),
            "UniqueFilenameStyle": 1,
            "ExportVideo": True,
            "ExportAudio": True,
            "FormatWidth": int(width),
            "FormatHeight": int(height),
        }
        if not ctx.project.SetRenderSettings(settings):
            raise RuntimeError(f"렌더 설정 적용 실패: {segment.segment_name}")

        job_id = ctx.project.AddRenderJob()
        if not job_id:
            raise RuntimeError(f"렌더 작업 등록 실패: {segment.segment_name}")
        job_ids.append(job_id)

    started = False
    if start_rendering:
        started = bool(ctx.project.StartRendering(job_ids, False))
        if not started:
            raise RuntimeError("렌더 시작에 실패했습니다.")

    ctx.resolve.GetProjectManager().SaveProject()
    return RenderQueueResult(job_ids=job_ids, started=started)
