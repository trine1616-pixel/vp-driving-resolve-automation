from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET

from .config import CAMERA_ORDER, DEFAULT_HEIGHT, DEFAULT_WIDTH, LAYOUT_GRID
from .media import camera_id, collect_numbered_media
from .segments import safe_filename_part


PREMIERE_APP_NAME = "Adobe Premiere Pro 2026"


@dataclass(frozen=True)
class PremiereClipInfo:
    camera: str
    path: Path
    name: str
    duration_frames: int
    timeline_start: int
    timecode: str
    timecode_frame: int
    fps: Fraction
    width: int
    height: int
    audio_channels: int
    drop_frame: bool


@dataclass(frozen=True)
class PremierePrepareResult:
    xml_path: Path
    project_path: Path
    opened: bool
    clips: list[PremiereClipInfo]
    missing_cameras: list[str]


def prepare_premiere_9up_xml(
    folder: Path,
    output_dir: Path | None = None,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    open_in_premiere: bool = True,
) -> PremierePrepareResult:
    folder = Path(folder).expanduser()
    files, _by_camera, missing = collect_numbered_media(folder)
    if not files:
        raise ValueError(f"No numbered camera media found in: {folder}")

    clips = _collect_clip_infos(files)
    take_name = folder.name
    output_dir = Path(output_dir or folder / "outputs").expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    xml_path = output_dir / f"{safe_filename_part(take_name)}_premiere_9up.xml"
    project_path = output_dir / f"{safe_filename_part(take_name)}_premiere_9up.prproj"

    xml_text = build_premiere_9up_xml(take_name, clips, width=width, height=height)
    xml_path.write_text(xml_text, encoding="utf-8")

    opened = False
    if open_in_premiere:
        opened = _open_with_premiere(xml_path)

    return PremierePrepareResult(
        xml_path=xml_path,
        project_path=project_path,
        opened=opened,
        clips=clips,
        missing_cameras=missing,
    )


def build_premiere_9up_xml(
    take_name: str,
    clips: list[PremiereClipInfo],
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
) -> str:
    if not clips:
        raise ValueError("Premiere XML을 만들 클립이 없습니다.")

    sequence_duration = max(clip.timeline_start + clip.duration_frames for clip in clips)
    first_clip = min(clips, key=lambda clip: clip.timecode_frame)
    start_tc = first_clip.timecode.replace(";", ":")
    start_tc_frame = first_clip.timecode_frame

    root = ET.Element("xmeml", {"version": "5"})
    project = ET.SubElement(root, "project")
    ET.SubElement(project, "name").text = f"{take_name}_premiere_prepare"
    children = ET.SubElement(project, "children")

    children.append(
        _build_sequence(
            name=f"{take_name}_9up_preview",
            clips=clips,
            duration=sequence_duration,
            start_timecode=start_tc,
            start_timecode_frame=start_tc_frame,
            width=width,
            height=height,
            apply_9up=True,
            include_audio=True,
        )
    )

    ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="unicode")
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + body + "\n"


def _collect_clip_infos(files: list[Path]) -> list[PremiereClipInfo]:
    raw_infos = []
    for path in files:
        metadata = _probe_media(path)
        tc = metadata["timecode"]
        raw_infos.append((path, metadata, timecode_to_frames(tc)))

    first_frame = min(frame for _path, _metadata, frame in raw_infos)
    order = {camera: index for index, camera in enumerate(CAMERA_ORDER)}
    clips: list[PremiereClipInfo] = []

    for path, metadata, frame in raw_infos:
        cam = camera_id(path.name)
        if not cam:
            continue
        fps = metadata["fps"]
        duration_frames = round(float(metadata["duration_seconds"]) * float(fps))
        clips.append(
            PremiereClipInfo(
                camera=cam,
                path=path.resolve(),
                name=path.name,
                duration_frames=duration_frames,
                timeline_start=frame - first_frame,
                timecode=metadata["timecode"],
                timecode_frame=frame,
                fps=fps,
                width=metadata["width"],
                height=metadata["height"],
                audio_channels=metadata["audio_channels"],
                drop_frame=";" in metadata["timecode"],
            )
        )

    return sorted(clips, key=lambda clip: order.get(clip.camera, len(order)))


def _probe_media(path: Path) -> dict:
    result = subprocess.run(
        [
            _ffprobe_command(),
            *_ffprobe_base_args(),
            str(path),
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    data = json.loads(result.stdout)
    video_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not video_stream:
        raise ValueError(f"Video stream not found: {path}")

    tags = video_stream.get("tags") or {}
    format_tags = (data.get("format") or {}).get("tags") or {}
    timecode = tags.get("timecode") or format_tags.get("timecode")
    if not timecode:
        raise ValueError(f"Timecode not found: {path}")

    return {
        "timecode": timecode,
        "fps": Fraction(video_stream.get("r_frame_rate", "60000/1001")),
        "duration_seconds": Fraction(str(video_stream.get("duration") or (data.get("format") or {}).get("duration"))),
        "width": int(video_stream.get("width") or DEFAULT_WIDTH),
        "height": int(video_stream.get("height") or DEFAULT_HEIGHT),
        "audio_channels": int((audio_stream or {}).get("channels") or 0),
    }


def _ffprobe_command() -> str:
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        for relative in ("bin/ffprobe", "ffprobe"):
            candidate = Path(bundle_root) / relative
            if candidate.exists():
                return str(candidate)
    return "ffprobe"


def _ffprobe_base_args() -> list[str]:
    return [
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
    ]


def timecode_to_frames(timecode: str) -> int:
    drop_frame = ";" in timecode
    parts = timecode.replace(";", ":").split(":")
    if len(parts) != 4:
        raise ValueError(f"Unsupported timecode: {timecode}")
    hours, minutes, seconds, frames = [int(part) for part in parts]
    fps = 60
    total_minutes = hours * 60 + minutes
    frame_number = ((hours * 3600 + minutes * 60 + seconds) * fps) + frames
    if drop_frame:
        frame_number -= 4 * (total_minutes - total_minutes // 10)
    return frame_number


def _build_sequence(
    name: str,
    clips: list[PremiereClipInfo],
    duration: int,
    start_timecode: str,
    start_timecode_frame: int,
    width: int,
    height: int,
    apply_9up: bool,
    include_audio: bool,
) -> ET.Element:
    sequence = ET.Element("sequence")
    ET.SubElement(sequence, "name").text = name
    ET.SubElement(sequence, "duration").text = str(duration)
    _append_rate(sequence)
    ET.SubElement(sequence, "in").text = "-1"
    ET.SubElement(sequence, "out").text = "-1"
    _append_timecode(sequence, start_timecode, start_timecode_frame, drop_frame=True)

    media = ET.SubElement(sequence, "media")
    video = ET.SubElement(media, "video")
    _append_samplecharacteristics(video, width, height)

    for track_index, clip in enumerate(clips, start=1):
        track = ET.SubElement(video, "track")
        track.append(_build_video_clipitem(clip, name, track_index, apply_9up))
        ET.SubElement(track, "enabled").text = "TRUE"
        ET.SubElement(track, "locked").text = "FALSE"

    if include_audio:
        audio = ET.SubElement(media, "audio")
        for track_index, clip in enumerate(clips, start=1):
            track = ET.SubElement(audio, "track")
            track.append(_build_audio_clipitem(clip, name, track_index))
            ET.SubElement(track, "enabled").text = "TRUE"
            ET.SubElement(track, "locked").text = "FALSE"

    return sequence


def _build_video_clipitem(clip: PremiereClipInfo, sequence_name: str, track_index: int, apply_9up: bool) -> ET.Element:
    clip_id = f"{sequence_name}-v-{clip.camera}"
    item = ET.Element("clipitem", {"id": clip_id})
    _append_clip_common(item, clip, clip_id)
    item.append(_build_file(clip, f"{sequence_name}-file-{clip.camera}", include_details=True))
    ET.SubElement(item, "compositemode").text = "normal"
    if apply_9up:
        item.append(_build_basic_motion_filter(clip))
    item.append(_build_opacity_filter(clip.duration_frames))
    _append_link(item, clip_id, "video")
    if clip.audio_channels:
        _append_link(item, f"{sequence_name}-a-{clip.camera}", "audio", track_index)
    ET.SubElement(item, "comments")
    return item


def _build_audio_clipitem(clip: PremiereClipInfo, sequence_name: str, track_index: int) -> ET.Element:
    clip_id = f"{sequence_name}-a-{clip.camera}"
    item = ET.Element("clipitem", {"id": clip_id})
    _append_clip_common(item, clip, clip_id)
    item.append(_build_file(clip, f"{sequence_name}-audio-file-{clip.camera}", include_details=True))
    source = ET.SubElement(item, "sourcetrack")
    ET.SubElement(source, "mediatype").text = "audio"
    ET.SubElement(source, "trackindex").text = "1"
    item.append(_build_audio_levels_filter(clip.duration_frames))
    item.append(_build_audio_pan_filter(clip.duration_frames))
    _append_link(item, f"{sequence_name}-v-{clip.camera}", "video")
    _append_link(item, clip_id, "audio", track_index)
    ET.SubElement(item, "comments")
    return item


def _append_clip_common(parent: ET.Element, clip: PremiereClipInfo, name: str) -> None:
    ET.SubElement(parent, "name").text = clip.name
    ET.SubElement(parent, "duration").text = str(clip.duration_frames)
    _append_rate(parent)
    ET.SubElement(parent, "start").text = str(clip.timeline_start)
    ET.SubElement(parent, "end").text = str(clip.timeline_start + clip.duration_frames)
    ET.SubElement(parent, "enabled").text = "TRUE"
    ET.SubElement(parent, "in").text = "0"
    ET.SubElement(parent, "out").text = str(clip.duration_frames)


def _build_file(clip: PremiereClipInfo, file_id: str, include_details: bool) -> ET.Element:
    file_elem = ET.Element("file", {"id": file_id})
    if not include_details:
        return file_elem
    ET.SubElement(file_elem, "duration").text = str(clip.duration_frames)
    _append_rate(file_elem)
    ET.SubElement(file_elem, "name").text = clip.name
    ET.SubElement(file_elem, "pathurl").text = clip.path.as_uri()
    _append_timecode(file_elem, clip.timecode.replace(";", ":"), clip.timecode_frame, clip.drop_frame)
    media = ET.SubElement(file_elem, "media")
    video = ET.SubElement(media, "video")
    ET.SubElement(video, "duration").text = str(clip.duration_frames)
    sample = ET.SubElement(video, "samplecharacteristics")
    _append_rate(sample)
    ET.SubElement(sample, "width").text = str(clip.width)
    ET.SubElement(sample, "height").text = str(clip.height)
    if clip.audio_channels:
        audio = ET.SubElement(media, "audio")
        ET.SubElement(audio, "channelcount").text = str(clip.audio_channels)
    return file_elem


def _append_rate(parent: ET.Element) -> None:
    rate = ET.SubElement(parent, "rate")
    ET.SubElement(rate, "timebase").text = "60"
    ET.SubElement(rate, "ntsc").text = "TRUE"


def _append_samplecharacteristics(parent: ET.Element, width: int, height: int) -> None:
    sample = ET.SubElement(parent, "samplecharacteristics")
    _append_rate(sample)
    ET.SubElement(sample, "width").text = str(width)
    ET.SubElement(sample, "height").text = str(height)
    ET.SubElement(sample, "anamorphic").text = "FALSE"
    ET.SubElement(sample, "pixelaspectratio").text = "square"
    ET.SubElement(sample, "fielddominance").text = "none"


def _append_timecode(parent: ET.Element, timecode: str, frame: int, drop_frame: bool) -> None:
    tc = ET.SubElement(parent, "timecode")
    ET.SubElement(tc, "string").text = timecode
    ET.SubElement(tc, "frame").text = str(frame)
    ET.SubElement(tc, "displayformat").text = "DF" if drop_frame else "NDF"
    _append_rate(tc)


def _build_basic_motion_filter(clip: PremiereClipInfo) -> ET.Element:
    filt = ET.Element("filter")
    ET.SubElement(filt, "enabled").text = "TRUE"
    ET.SubElement(filt, "start").text = "0"
    ET.SubElement(filt, "end").text = str(clip.duration_frames)
    effect = ET.SubElement(filt, "effect")
    ET.SubElement(effect, "name").text = "Basic Motion"
    ET.SubElement(effect, "effectid").text = "basic"
    ET.SubElement(effect, "effecttype").text = "motion"
    ET.SubElement(effect, "mediatype").text = "video"
    ET.SubElement(effect, "effectcategory").text = "motion"
    _append_scalar_parameter(effect, "Scale", "scale", "33.3333", "0", "10000")
    grid_x, grid_y = LAYOUT_GRID[clip.camera]
    center = ET.SubElement(effect, "parameter")
    ET.SubElement(center, "name").text = "Center"
    ET.SubElement(center, "parameterid").text = "center"
    value = ET.SubElement(center, "value")
    ET.SubElement(value, "horiz").text = _format_decimal(grid_x / 3)
    ET.SubElement(value, "vert").text = _format_decimal(-grid_y / 3)
    _append_scalar_parameter(effect, "Rotation", "rotation", "0", "-100000", "100000")
    anchor = ET.SubElement(effect, "parameter")
    ET.SubElement(anchor, "name").text = "Anchor Point"
    ET.SubElement(anchor, "parameterid").text = "centerOffset"
    anchor_value = ET.SubElement(anchor, "value")
    ET.SubElement(anchor_value, "horiz").text = "0"
    ET.SubElement(anchor_value, "vert").text = "0"
    return filt


def _build_opacity_filter(duration: int) -> ET.Element:
    filt = ET.Element("filter")
    ET.SubElement(filt, "enabled").text = "TRUE"
    ET.SubElement(filt, "start").text = "0"
    ET.SubElement(filt, "end").text = str(duration)
    effect = ET.SubElement(filt, "effect")
    ET.SubElement(effect, "name").text = "Opacity"
    ET.SubElement(effect, "effectid").text = "opacity"
    ET.SubElement(effect, "effecttype").text = "motion"
    ET.SubElement(effect, "mediatype").text = "video"
    ET.SubElement(effect, "effectcategory").text = "motion"
    _append_scalar_parameter(effect, "opacity", "opacity", "100", "0", "100")
    return filt


def _build_audio_levels_filter(duration: int) -> ET.Element:
    filt = ET.Element("filter")
    ET.SubElement(filt, "enabled").text = "TRUE"
    ET.SubElement(filt, "start").text = "0"
    ET.SubElement(filt, "end").text = str(duration)
    effect = ET.SubElement(filt, "effect")
    ET.SubElement(effect, "name").text = "Audio Levels"
    ET.SubElement(effect, "effectid").text = "audiolevels"
    ET.SubElement(effect, "effecttype").text = "audiolevels"
    ET.SubElement(effect, "mediatype").text = "audio"
    ET.SubElement(effect, "effectcategory").text = "audiolevels"
    _append_scalar_parameter(effect, "Level", "level", "1", "1e-05", "31.6228")
    return filt


def _build_audio_pan_filter(duration: int) -> ET.Element:
    filt = ET.Element("filter")
    ET.SubElement(filt, "enabled").text = "TRUE"
    ET.SubElement(filt, "start").text = "0"
    ET.SubElement(filt, "end").text = str(duration)
    effect = ET.SubElement(filt, "effect")
    ET.SubElement(effect, "name").text = "Audio Pan"
    ET.SubElement(effect, "effectid").text = "audiopan"
    ET.SubElement(effect, "effecttype").text = "audiopan"
    ET.SubElement(effect, "mediatype").text = "audio"
    ET.SubElement(effect, "effectcategory").text = "audiopan"
    _append_scalar_parameter(effect, "Pan", "pan", "0", "-1", "1")
    return filt


def _append_scalar_parameter(effect: ET.Element, name: str, parameter_id: str, value: str, minimum: str, maximum: str) -> None:
    param = ET.SubElement(effect, "parameter")
    ET.SubElement(param, "name").text = name
    ET.SubElement(param, "parameterid").text = parameter_id
    ET.SubElement(param, "value").text = value
    ET.SubElement(param, "valuemin").text = minimum
    ET.SubElement(param, "valuemax").text = maximum


def _append_link(parent: ET.Element, clip_ref: str, media_type: str, track_index: int | None = None) -> None:
    link = ET.SubElement(parent, "link")
    ET.SubElement(link, "linkclipref").text = clip_ref
    ET.SubElement(link, "mediatype").text = media_type
    if track_index is not None:
        ET.SubElement(link, "trackindex").text = str(track_index)


def _format_decimal(value: float) -> str:
    if abs(value) < 0.000001:
        return "0"
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _open_with_premiere(xml_path: Path) -> bool:
    result = subprocess.run(
        ["open", "-a", PREMIERE_APP_NAME, str(xml_path)],
        text=True,
        capture_output=True,
    )
    return result.returncode == 0
