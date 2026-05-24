from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .resolve_api import connect, set_current_timeline
from .segments import safe_filename_part


PREMIERE_XML_FORMAT = "Premiere XML (FCP 7 XML)"


@dataclass
class TimelineExportResult:
    timeline_name: str
    path: Path
    format_name: str


def export_premiere_xml(timeline_name: str, target_dir: Path, take_name: str | None = None) -> TimelineExportResult:
    target_dir = Path(target_dir).expanduser()
    target_dir.mkdir(parents=True, exist_ok=True)

    ctx = connect()
    timeline = set_current_timeline(ctx.project, timeline_name)
    ctx.project.SetCurrentTimeline(timeline)

    base_name = safe_filename_part(take_name or timeline.GetName())
    output_path = target_dir / f"{base_name}_premiere_sync.xml"
    if not timeline.Export(str(output_path), ctx.resolve.EXPORT_FCP_7_XML):
        raise RuntimeError(f"Premiere XML 내보내기 실패: {output_path}")

    ctx.resolve.GetProjectManager().SaveProject()
    return TimelineExportResult(
        timeline_name=timeline.GetName(),
        path=output_path,
        format_name=PREMIERE_XML_FORMAT,
    )
