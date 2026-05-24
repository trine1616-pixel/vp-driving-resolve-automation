#!/usr/bin/env python3
import argparse

from resolve_automation.config import DEFAULT_HEIGHT, DEFAULT_TIMELINE_NAME, DEFAULT_WIDTH, DEFAULT_ZOOM
from resolve_automation.layout import apply_9up_layout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--zoom", type=float, default=DEFAULT_ZOOM)
    parser.add_argument("--timeline-name", default=DEFAULT_TIMELINE_NAME)
    args = parser.parse_args()

    result = apply_9up_layout(
        timeline_name=args.timeline_name,
        width=args.width,
        height=args.height,
        zoom=args.zoom,
    )

    print(f"Timeline: {result.timeline_name}")
    print(f"Resolution: {args.width}x{args.height}")
    print(f"Zoom: {args.zoom:.6f}")
    print("Applied:")
    for cam, track, name, pan, tilt in sorted(result.applied):
        print(f"  CAM{cam} track={track} pan={pan:.1f} tilt={tilt:.1f} {name}")
    if result.skipped:
        print("Skipped:")
        for name in result.skipped:
            print(f"  {name}")


if __name__ == "__main__":
    main()
