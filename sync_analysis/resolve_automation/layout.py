from __future__ import annotations

from dataclasses import dataclass

from .config import DEFAULT_HEIGHT, DEFAULT_TIMELINE_NAME, DEFAULT_WIDTH, DEFAULT_ZOOM, LAYOUT_GRID
from .media import camera_id
from .resolve_api import connect, set_current_timeline


@dataclass
class LayoutResult:
    timeline_name: str
    applied: list[tuple[str, int, str, float, float]]
    skipped: list[str]


def apply_9up_layout(
    timeline_name: str = DEFAULT_TIMELINE_NAME,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    zoom: float = DEFAULT_ZOOM,
) -> LayoutResult:
    ctx = connect()
    timeline = set_current_timeline(ctx.project, timeline_name)

    ctx.project.SetSetting("timelineResolutionWidth", str(width))
    ctx.project.SetSetting("timelineResolutionHeight", str(height))

    cell_x = width / 3
    cell_y = height / 3
    applied: list[tuple[str, int, str, float, float]] = []
    skipped: list[str] = []

    for track_index in range(1, timeline.GetTrackCount("video") + 1):
        for item in timeline.GetItemListInTrack("video", track_index) or []:
            name = item.GetName()
            cam = camera_id(name)
            if cam not in LAYOUT_GRID:
                skipped.append(name)
                continue

            grid_x, grid_y = LAYOUT_GRID[cam]
            pan = grid_x * cell_x
            tilt = grid_y * cell_y

            item.SetProperty("ZoomGang", True)
            item.SetProperty("ZoomX", zoom)
            item.SetProperty("ZoomY", zoom)
            item.SetProperty("Pan", pan)
            item.SetProperty("Tilt", tilt)
            if not name.startswith(f"CAM{cam} "):
                item.SetName(f"CAM{cam} {name}")
            applied.append((cam, track_index, name, pan, tilt))

    ctx.resolve.OpenPage("edit")
    ctx.resolve.GetProjectManager().SaveProject()
    return LayoutResult(timeline_name=timeline.GetName(), applied=applied, skipped=skipped)

