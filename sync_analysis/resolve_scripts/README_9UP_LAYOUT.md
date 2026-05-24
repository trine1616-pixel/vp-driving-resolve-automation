# DaVinci Resolve 9up Preview Layout

This tool applies a fixed 3x3 driving-plate monitoring layout to a DaVinci Resolve timeline named `9up_preview`.

It reads each video clip name, detects the camera number at the start, then sets Zoom and Position automatically.

## Layout

```text
10 / 12 / 02
09 / 14 / 03
08 / 06 / 04
```

Default timeline resolution:

```text
3840 x 2880
```

Default clip zoom:

```text
0.333333
```

## Files

Copy these files to the same relative folder on the target machine:

```text
sync_analysis/apply_resolve_9up_layout.py
sync_analysis/resolve_scripts/Apply 9up Preview Layout.lua
sync_analysis/resolve_scripts/install_9up_layout_mac.sh
```

## Install On Mac

1. Quit DaVinci Resolve completely.
2. Open Terminal.
3. Run:

```bash
cd /path/to/vp_driving/sync_analysis/resolve_scripts
chmod +x install_9up_layout_mac.sh
./install_9up_layout_mac.sh
```

4. Reopen DaVinci Resolve.
5. Run:

```text
Workspace > Scripts > Utility > Apply 9up Preview Layout
```

If the menu item does not appear, check:

```text
DaVinci Resolve > Preferences > System > General > External scripting using
```

Set it to `Local` if available, save, and restart Resolve.

## Manual Terminal Run

If the Resolve menu does not show the script, run it from Terminal while Resolve is open:

```bash
RESOLVE_SCRIPT_API="/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting" \
RESOLVE_SCRIPT_LIB="/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so" \
PYTHONPATH="/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules" \
python3 /path/to/vp_driving/sync_analysis/apply_resolve_9up_layout.py \
  --timeline-name 9up_preview \
  --width 3840 \
  --height 2880
```

## Required Resolve Timeline

Before running the script:

1. Create or open a timeline named `9up_preview`.
2. Put the synced camera clips on video tracks.
3. Make sure clip names begin with camera numbers, for example:

```text
02_DJI_...
CAM02 02_DJI_...
```

Both forms are supported.

## Change Resolution

For a lighter preview, use `1920 x 1440`:

```bash
python3 /path/to/apply_resolve_9up_layout.py --width 1920 --height 1440
```

The script computes positions automatically from the resolution.
