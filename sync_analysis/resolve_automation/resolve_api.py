from __future__ import annotations

from dataclasses import dataclass

from .config import configure_resolve_environment


class ResolveConnectionError(RuntimeError):
    pass


@dataclass
class ResolveContext:
    resolve: object
    project: object
    media_pool: object
    root_folder: object


def connect() -> ResolveContext:
    configure_resolve_environment()
    try:
        import DaVinciResolveScript as dvr_script
    except ImportError as exc:
        raise ResolveConnectionError(f"Resolve scripting module import failed: {exc}") from exc

    resolve = dvr_script.scriptapp("Resolve")
    if resolve is None:
        raise ResolveConnectionError("DaVinci Resolve is not running or scripting is disabled.")

    project_manager = resolve.GetProjectManager()
    project = project_manager.GetCurrentProject() if project_manager else None
    if project is None:
        raise ResolveConnectionError("No current Resolve project is open.")

    media_pool = project.GetMediaPool()
    root_folder = media_pool.GetRootFolder()
    return ResolveContext(resolve=resolve, project=project, media_pool=media_pool, root_folder=root_folder)


def timeline_by_name(project, name: str):
    for index in range(1, project.GetTimelineCount() + 1):
        timeline = project.GetTimelineByIndex(index)
        if timeline and timeline.GetName() == name:
            return timeline
    return None


def set_current_timeline(project, name: str):
    timeline = timeline_by_name(project, name)
    if timeline is None:
        raise ValueError(f"Timeline not found: {name}")
    project.SetCurrentTimeline(timeline)
    return timeline


def unique_timeline_name(project, base: str) -> str:
    existing = {project.GetTimelineByIndex(i).GetName() for i in range(1, project.GetTimelineCount() + 1)}
    if base not in existing:
        return base
    suffix = 2
    while f"{base}_{suffix:02d}" in existing:
        suffix += 1
    return f"{base}_{suffix:02d}"


def find_or_create_bin(media_pool, root_folder, name: str):
    for folder in root_folder.GetSubFolderList() or []:
        if folder.GetName() == name:
            return folder
    folder = media_pool.AddSubFolder(root_folder, name)
    if folder is None:
        raise RuntimeError(f"Failed to create Media Pool bin: {name}")
    return folder

