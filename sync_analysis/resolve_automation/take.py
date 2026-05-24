from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import (
    DEFAULT_HEIGHT,
    DEFAULT_TIMELINE_START_FRAME,
    DEFAULT_WIDTH,
    SYNC_TRACK_ORDER,
)
from .layout import apply_9up_layout
from .media import camera_id, collect_numbered_media
from .resolve_api import connect, find_or_create_bin, unique_timeline_name


@dataclass
class PrepareTakeResult:
    timeline_name: str
    bin_name: str
    imported_cameras: list[str]
    missing_cameras: list[str]


def prepare_9up_take(
    folder: Path,
    timeline_name: str | None = None,
    bin_name: str | None = None,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    apply_layout: bool = True,
) -> PrepareTakeResult:
    files, _by_camera, missing = collect_numbered_media(folder)
    if not files:
        raise ValueError(f"No numbered camera media found in: {folder}")

    sync_order = {camera: index for index, camera in enumerate(SYNC_TRACK_ORDER)}
    files = sorted(files, key=lambda path: sync_order.get(camera_id(path.name) or "", len(sync_order)))

    base_name = timeline_name or Path(folder).name
    source_bin_name = bin_name or f"{base_name}_sources"

    ctx = connect()
    ctx.project.SetSetting("timelineResolutionWidth", str(width))
    ctx.project.SetSetting("timelineResolutionHeight", str(height))

    source_bin = find_or_create_bin(ctx.media_pool, ctx.root_folder, source_bin_name)
    ctx.media_pool.SetCurrentFolder(source_bin)

    existing = {
        (item.GetClipProperty() or {}).get("File Path"): item
        for item in source_bin.GetClipList() or []
    }

    imported_items = []
    for path in files:
        item = existing.get(str(path))
        if item is None:
            imported = ctx.media_pool.ImportMedia([str(path)])
            if not imported:
                raise RuntimeError(f"Failed to import: {path}")
            item = imported[0]
        imported_items.append((camera_id(path.name), item))

    final_timeline_name = unique_timeline_name(ctx.project, base_name)
    timeline = ctx.media_pool.CreateEmptyTimeline(final_timeline_name)
    if timeline is None:
        raise RuntimeError(f"Failed to create timeline: {final_timeline_name}")

    ctx.project.SetCurrentTimeline(timeline)
    while timeline.GetTrackCount("video") < len(imported_items):
        timeline.AddTrack("video")
    while timeline.GetTrackCount("audio") < len(imported_items):
        timeline.AddTrack("audio")

    clip_infos = []
    for track_index, (cam, item) in enumerate(imported_items, start=1):
        props = item.GetClipProperty() or {}
        frames_value = props.get("Frames")
        clip_info = {
            "mediaPoolItem": item,
            "startFrame": 0,
            "recordFrame": DEFAULT_TIMELINE_START_FRAME,
            "trackIndex": track_index,
        }
        if isinstance(frames_value, str) and frames_value.isdigit():
            clip_info["endFrame"] = int(frames_value) - 1
        clip_infos.append(clip_info)
        timeline.SetTrackName("video", track_index, f"CAM{cam}")
        timeline.SetTrackName("audio", track_index, f"CAM{cam}")

    if not ctx.media_pool.AppendToTimeline(clip_infos):
        raise RuntimeError("AppendToTimeline failed.")

    if apply_layout:
        apply_9up_layout(final_timeline_name, width=width, height=height)

    timeline.SetCurrentTimecode("01:00:00:00")
    ctx.resolve.OpenPage("edit")
    ctx.resolve.GetProjectManager().SaveProject()

    return PrepareTakeResult(
        timeline_name=final_timeline_name,
        bin_name=source_bin_name,
        imported_cameras=[cam for cam, _ in imported_items if cam],
        missing_cameras=missing,
    )
