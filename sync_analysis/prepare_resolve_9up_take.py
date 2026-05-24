#!/usr/bin/env python3
import argparse
from pathlib import Path

from resolve_automation.config import DEFAULT_HEIGHT, DEFAULT_WIDTH
from resolve_automation.take import prepare_9up_take


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path, help="Folder containing numbered camera clips.")
    parser.add_argument("--timeline-name", default=None)
    parser.add_argument("--bin-name", default=None)
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--no-layout", action="store_true", help="Only stack clips; do not apply 9up layout.")
    args = parser.parse_args()

    result = prepare_9up_take(
        folder=args.folder,
        timeline_name=args.timeline_name,
        bin_name=args.bin_name,
        width=args.width,
        height=args.height,
        apply_layout=not args.no_layout,
    )

    print(f"Created timeline: {result.timeline_name}")
    print(f"Source bin: {result.bin_name}")
    print("Imported cameras:", ", ".join(result.imported_cameras))
    if result.missing_cameras:
        print("Missing cameras:", ", ".join(result.missing_cameras))
    print()
    print("Next manual step in Resolve:")
    print("1. Select all video/audio clips in this timeline.")
    print("2. Run Clip > Auto Align Clips > Based on Waveform.")
    print("3. Run Apply 9up Preview Layout again if the layout needs refreshing.")


if __name__ == "__main__":
    main()
