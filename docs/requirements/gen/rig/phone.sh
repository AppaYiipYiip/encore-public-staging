#!/bin/bash
# Helpers for the phone part of the screenshot rig. Usage: source phone.sh ; shot NAME ; ui tap "text" ...
export MSYS_NO_PATHCONV=1 ANDROID_SERIAL=emulator-5554
ADB="/c/dev/android-sdk/platform-tools/adb.exe -s emulator-5554"
UI="python -I C:/Users/marwa/Desktop/better audio player/encore-live/tools/journeys/ui.py"
RAW="C:/dev/encore-shots-rig/raw"
shot() { $ADB exec-out screencap -p > "$RAW/$1.png"; echo "saved $1 ($(wc -c < "$RAW/$1.png") bytes)"; }
ui() { python -I -X utf8 "C:/Users/marwa/Desktop/better audio player/encore-live/tools/journeys/ui.py" "$@"; }
t() { ui tap "$@" >/dev/null 2>&1 || echo "  (tap failed: $*)"; sleep 2; }
d() { ui dump 2>&1 | head -${1:-24} | cut -c1-110; }
s() { sleep 1.5; shot "$1" >/dev/null; echo "shot $1"; }
