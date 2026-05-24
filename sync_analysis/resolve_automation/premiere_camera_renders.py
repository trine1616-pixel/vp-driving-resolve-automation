from __future__ import annotations

import copy
import subprocess
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from .config import CAMERA_ORDER, DEFAULT_HEIGHT, DEFAULT_WIDTH
from .media import camera_id
from .premiere_prepare import PREMIERE_APP_NAME
from .segments import safe_filename_part


@dataclass(frozen=True)
class CameraRenderSequenceResult:
    xml_path: Path
    opened: bool
    sequence_names: list[str]
    source_sequence_name: str
    mark_in: int
    mark_out: int
    used_full_range: bool


def create_camera_render_sequences_xml(
    source_xml: Path,
    segment_name: str,
    output_dir: Path | None = None,
    source_sequence_name: str | None = None,
    mark_in: str | int | None = None,
    mark_out: str | int | None = None,
    open_in_premiere: bool = True,
) -> CameraRenderSequenceResult:
    source_xml = Path(source_xml).expanduser()
    if not source_xml.exists():
        raise FileNotFoundError(f"Premiere XML을 찾을 수 없습니다: {source_xml}")
    display_segment_name = _sequence_name_part(segment_name)
    safe_segment_name = safe_filename_part(segment_name)
    if not display_segment_name:
        raise ValueError("렌더 이름을 입력하세요.")

    tree = ET.parse(source_xml)
    source_sequence = _find_source_sequence(tree.getroot(), source_sequence_name)
    source_name = source_sequence.findtext("name") or source_xml.stem
    source_duration = _int_text(source_sequence.findtext("duration"), 0)
    resolved_mark_in = _parse_mark(mark_in, source_sequence)
    resolved_mark_out = _parse_mark(mark_out, source_sequence)
    if resolved_mark_in is None:
        resolved_mark_in = _int_text(source_sequence.findtext("in"), -1)
    if resolved_mark_out is None:
        resolved_mark_out = _int_text(source_sequence.findtext("out"), -1)
    used_full_range = resolved_mark_in < 0 or resolved_mark_out <= resolved_mark_in
    if used_full_range:
        resolved_mark_in = 0
        resolved_mark_out = source_duration
    if resolved_mark_out <= resolved_mark_in:
        raise ValueError("선택 구간 길이가 0입니다. Premiere에서 In/Out을 잡은 뒤 XML을 내보내세요.")
    sequence_duration = resolved_mark_out - resolved_mark_in

    video_items = _camera_items(source_sequence.findall("./media/video/track/clipitem"))
    audio_items = _camera_items(source_sequence.findall("./media/audio/track/clipitem"))

    root = ET.Element("xmeml", {"version": "5"})
    project = ET.SubElement(root, "project")
    ET.SubElement(project, "name").text = f"{source_name}_{display_segment_name}_camera_renders"
    children = ET.SubElement(project, "children")

    sequence_names: list[str] = []
    for camera in CAMERA_ORDER:
        video_item = video_items.get(camera)
        if video_item is None:
            continue
        clip_window = _clip_window(video_item, resolved_mark_in, resolved_mark_out)
        if clip_window is None:
            continue
        sequence_name = f"{camera}_{display_segment_name}"
        children.append(
            _build_camera_sequence(
                sequence_name=sequence_name,
                camera=camera,
                video_item=video_item,
                audio_item=audio_items.get(camera),
                clip_window=clip_window,
                sequence_duration=sequence_duration,
                mark_in=resolved_mark_in,
                source_sequence=source_sequence,
            )
        )
        sequence_names.append(sequence_name)

    if not sequence_names:
        raise ValueError("선택 구간과 겹치는 카메라 클립을 찾지 못했습니다.")

    ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="unicode")
    output_dir = Path(output_dir or source_xml.parent).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    xml_path = output_dir / f"{safe_filename_part(source_xml.stem)}_{safe_segment_name}_camera_renders.xml"
    xml_path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + body + "\n", encoding="utf-8")

    opened = False
    if open_in_premiere:
        opened = _open_with_premiere(xml_path)

    return CameraRenderSequenceResult(
        xml_path=xml_path,
        opened=opened,
        sequence_names=sequence_names,
        source_sequence_name=source_name,
        mark_in=resolved_mark_in,
        mark_out=resolved_mark_out,
        used_full_range=used_full_range,
    )


def _find_source_sequence(root: ET.Element, source_sequence_name: str | None) -> ET.Element:
    sequences = root.findall(".//sequence")
    if not sequences:
        raise ValueError("XML 안에서 Premiere 시퀀스를 찾지 못했습니다.")
    if source_sequence_name:
        for sequence in sequences:
            if sequence.findtext("name") == source_sequence_name:
                return sequence
        raise ValueError(f"시퀀스를 찾지 못했습니다: {source_sequence_name}")
    for sequence in sequences:
        name = sequence.findtext("name") or ""
        if name.endswith("_9up_preview") or "9up" in name.lower():
            return sequence
    return sequences[0]


def _camera_items(items: list[ET.Element]) -> dict[str, ET.Element]:
    found: dict[str, ET.Element] = {}
    for item in items:
        camera = _camera_from_item(item)
        if camera and camera not in found:
            found[camera] = item
    return found


def _camera_from_item(item: ET.Element) -> str | None:
    candidates = [
        item.findtext("name") or "",
        item.findtext("./file/name") or "",
        item.findtext("./file/pathurl") or "",
    ]
    for candidate in candidates:
        camera = camera_id(candidate)
        if camera in CAMERA_ORDER:
            return camera
    return None


def _clip_window(item: ET.Element, mark_in: int, mark_out: int) -> tuple[int, int, int, int] | None:
    clip_start = _int_text(item.findtext("start"), 0)
    clip_end = _int_text(item.findtext("end"), 0)
    overlap_start = max(mark_in, clip_start)
    overlap_end = min(mark_out, clip_end)
    if overlap_end <= overlap_start:
        return None
    source_in = _int_text(item.findtext("in"), 0) + (overlap_start - clip_start)
    record_start = overlap_start - mark_in
    record_end = overlap_end - mark_in
    return source_in, source_in + (overlap_end - overlap_start), record_start, record_end


def _build_camera_sequence(
    sequence_name: str,
    camera: str,
    video_item: ET.Element,
    audio_item: ET.Element | None,
    clip_window: tuple[int, int, int, int],
    sequence_duration: int,
    mark_in: int,
    source_sequence: ET.Element,
) -> ET.Element:
    source_in, source_out, record_start, record_end = clip_window
    sequence = ET.Element("sequence")
    ET.SubElement(sequence, "name").text = sequence_name
    ET.SubElement(sequence, "duration").text = str(sequence_duration)
    _append_rate_from(source_sequence, sequence)
    ET.SubElement(sequence, "in").text = "-1"
    ET.SubElement(sequence, "out").text = "-1"
    _append_timecode_from(source_sequence, sequence, mark_in)

    media = ET.SubElement(sequence, "media")
    video = ET.SubElement(media, "video")
    _append_samplecharacteristics_from(video_item, video)
    video_track = ET.SubElement(video, "track")
    video_track.append(_build_clean_video_clipitem(video_item, camera, sequence_name, source_in, source_out, record_start, record_end, audio_item is not None))
    ET.SubElement(video_track, "enabled").text = "TRUE"
    ET.SubElement(video_track, "locked").text = "FALSE"

    if audio_item is not None:
        audio = ET.SubElement(media, "audio")
        audio_track = ET.SubElement(audio, "track")
        audio_track.append(_build_clean_audio_clipitem(audio_item, video_item, camera, sequence_name, source_in, source_out, record_start, record_end))
        ET.SubElement(audio_track, "enabled").text = "TRUE"
        ET.SubElement(audio_track, "locked").text = "FALSE"

    return sequence


def _build_clean_video_clipitem(
    source_item: ET.Element,
    camera: str,
    sequence_name: str,
    source_in: int,
    source_out: int,
    record_start: int,
    record_end: int,
    has_audio: bool,
) -> ET.Element:
    clip_id = f"{sequence_name}-v-{camera}"
    item = ET.Element("clipitem", {"id": clip_id})
    _append_clean_clip_common(item, source_item, source_in, source_out, record_start, record_end)
    file_elem = copy.deepcopy(source_item.find("file"))
    if file_elem is not None:
        file_elem.set("id", f"{sequence_name}-video-file-{camera}")
        item.append(file_elem)
    ET.SubElement(item, "compositemode").text = "normal"
    _append_link(item, clip_id, "video")
    if has_audio:
        _append_link(item, f"{sequence_name}-a-{camera}", "audio", 1)
    ET.SubElement(item, "comments")
    return item


def _build_clean_audio_clipitem(
    source_item: ET.Element,
    video_item: ET.Element,
    camera: str,
    sequence_name: str,
    source_in: int,
    source_out: int,
    record_start: int,
    record_end: int,
) -> ET.Element:
    clip_id = f"{sequence_name}-a-{camera}"
    item = ET.Element("clipitem", {"id": clip_id})
    _append_clean_clip_common(item, source_item, source_in, source_out, record_start, record_end)
    file_elem = copy.deepcopy(source_item.find("file"))
    if file_elem is None or not file_elem.findtext("pathurl"):
        file_elem = copy.deepcopy(video_item.find("file"))
    if file_elem is not None:
        file_elem.set("id", f"{sequence_name}-audio-file-{camera}")
        item.append(file_elem)
    source = ET.SubElement(item, "sourcetrack")
    ET.SubElement(source, "mediatype").text = "audio"
    ET.SubElement(source, "trackindex").text = source_item.findtext("./sourcetrack/trackindex") or "1"
    _append_link(item, f"{sequence_name}-v-{camera}", "video")
    _append_link(item, clip_id, "audio", 1)
    ET.SubElement(item, "comments")
    return item


def _append_clean_clip_common(
    item: ET.Element,
    source_item: ET.Element,
    source_in: int,
    source_out: int,
    record_start: int,
    record_end: int,
) -> None:
    ET.SubElement(item, "name").text = _original_name(source_item)
    ET.SubElement(item, "duration").text = source_item.findtext("duration") or str(source_out)
    _append_rate_from(source_item, item)
    ET.SubElement(item, "start").text = str(record_start)
    ET.SubElement(item, "end").text = str(record_end)
    ET.SubElement(item, "enabled").text = source_item.findtext("enabled") or "TRUE"
    ET.SubElement(item, "in").text = str(source_in)
    ET.SubElement(item, "out").text = str(source_out)


def _original_name(item: ET.Element) -> str:
    name = item.findtext("./file/name") or item.findtext("name") or "clip"
    if name.startswith("CAM"):
        parts = name.split(maxsplit=1)
        if len(parts) == 2 and camera_id(parts[0] + "_"):
            return parts[1]
    return name


def _append_samplecharacteristics_from(source_item: ET.Element, video_parent: ET.Element) -> None:
    sample = source_item.find("./file/media/video/samplecharacteristics")
    if sample is not None:
        video_parent.append(copy.deepcopy(sample))
        return
    sample = ET.SubElement(video_parent, "samplecharacteristics")
    _append_rate_from(source_item, sample)
    ET.SubElement(sample, "width").text = str(DEFAULT_WIDTH)
    ET.SubElement(sample, "height").text = str(DEFAULT_HEIGHT)
    ET.SubElement(sample, "anamorphic").text = "FALSE"
    ET.SubElement(sample, "pixelaspectratio").text = "square"
    ET.SubElement(sample, "fielddominance").text = "none"


def _append_rate_from(source: ET.Element, target: ET.Element) -> None:
    rate = source.find("rate")
    if rate is not None:
        target.append(copy.deepcopy(rate))
        return
    rate = ET.SubElement(target, "rate")
    ET.SubElement(rate, "timebase").text = "60"
    ET.SubElement(rate, "ntsc").text = "TRUE"


def _append_timecode_from(source_sequence: ET.Element, target_sequence: ET.Element, frame_offset: int = 0) -> None:
    timecode = source_sequence.find("timecode")
    if timecode is None:
        return

    copied = copy.deepcopy(timecode)
    start_frame = _int_text(source_sequence.findtext("./timecode/frame"), 0)
    target_frame = start_frame + max(0, frame_offset)
    display_format = copied.findtext("displayformat") or "NDF"
    drop_frame = display_format.upper() == "DF" or ";" in (copied.findtext("string") or "")
    copied.find("frame").text = str(target_frame)
    copied.find("string").text = _frames_to_timecode_string(target_frame, _sequence_fps(source_sequence), drop_frame)
    copied.find("displayformat").text = "DF" if drop_frame else "NDF"
    target_sequence.append(copied)


def _append_link(parent: ET.Element, clip_ref: str, media_type: str, track_index: int | None = None) -> None:
    link = ET.SubElement(parent, "link")
    ET.SubElement(link, "linkclipref").text = clip_ref
    ET.SubElement(link, "mediatype").text = media_type
    if track_index is not None:
        ET.SubElement(link, "trackindex").text = str(track_index)


def _int_text(text: str | None, default: int) -> int:
    try:
        return int(text) if text is not None else default
    except ValueError:
        return default


def _parse_mark(value: str | int | None, sequence: ET.Element) -> int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    text = value.strip()
    if not text:
        return None
    if text.isdigit():
        return int(text)
    separator = ";" if ";" in text else ":"
    parts = text.replace(";", ":").split(":")
    if len(parts) != 4 or not all(part.isdigit() for part in parts):
        raise ValueError(f"In/Out 값은 프레임 숫자 또는 HH:MM:SS:FF 형식이어야 합니다: {value}")
    hours, minutes, seconds, frames = [int(part) for part in parts]
    fps = _sequence_fps(sequence)
    source_drop_frame = (sequence.findtext("./timecode/displayformat") or "").upper() == "DF"
    drop_frames = round(fps * 0.066666)
    if (separator == ";" or source_drop_frame) and seconds == 0 and frames < drop_frames and minutes % 10 != 0:
        frames = drop_frames
    absolute = ((hours * 3600 + minutes * 60 + seconds) * fps) + frames
    if separator == ";" or source_drop_frame:
        total_minutes = hours * 60 + minutes
        absolute -= drop_frames * (total_minutes - total_minutes // 10)
    sequence_start = _int_text(sequence.findtext("./timecode/frame"), 0)
    if sequence_start and absolute >= sequence_start:
        return absolute - sequence_start
    return absolute


def _sequence_fps(sequence: ET.Element) -> int:
    return max(1, _int_text(sequence.findtext("./rate/timebase"), 60))


def _frames_to_timecode_string(frame: int, fps: int, drop_frame: bool) -> str:
    frame = max(0, int(frame))
    fps = max(1, int(fps))
    if not drop_frame:
        total_seconds, frames = divmod(frame, fps)
        minutes_total, seconds = divmod(total_seconds, 60)
        hours, minutes = divmod(minutes_total, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}:{frames:02d}"

    nominal = _drop_frame_to_nominal(frame, fps)
    total_seconds, frames = divmod(nominal, fps)
    minutes_total, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes_total, 60)
    return f"{hours:02d};{minutes:02d};{seconds:02d};{frames:02d}"


def _drop_frame_to_nominal(frame: int, fps: int) -> int:
    drop_frames = round(fps * 0.066666)

    def real_frame_for_nominal(nominal: int) -> int:
        total_minutes = nominal // (fps * 60)
        return nominal - drop_frames * (total_minutes - total_minutes // 10)

    low = frame
    high = frame + drop_frames * ((frame // (fps * 60)) + 10)
    while real_frame_for_nominal(high) < frame:
        high *= 2
    while low < high:
        mid = (low + high) // 2
        if real_frame_for_nominal(mid) < frame:
            low = mid + 1
        else:
            high = mid
    return low


def _open_with_premiere(xml_path: Path) -> bool:
    result = subprocess.run(
        ["open", "-a", PREMIERE_APP_NAME, str(xml_path)],
        text=True,
        capture_output=True,
    )
    return result.returncode == 0


def _sequence_name_part(text: str) -> str:
    return " ".join(text.replace("/", "_").replace("\\", "_").split())
