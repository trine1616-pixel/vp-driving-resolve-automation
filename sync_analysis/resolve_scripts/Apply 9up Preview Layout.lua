local script_path = "/Users/trine/Documents/vp_driving/sync_analysis/apply_resolve_9up_layout.py"

local cmd = string.format([[
RESOLVE_SCRIPT_API="/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting" \
RESOLVE_SCRIPT_LIB="/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so" \
PYTHONPATH="/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules" \
python3 %q \
  --timeline-name "9up_preview" \
  --width 3840 \
  --height 2880
]], script_path)

os.execute(cmd)
