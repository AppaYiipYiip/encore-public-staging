#!/bin/bash
# One step on the rig phone per call, so a picture run can be driven one command at a time:
#   bash p.sh tap "text"        tap the element whose label contains the text, wait 2 s, print the first lines of the new screen
#   bash p.sh xy X Y            tap a position (a screen cannot be read by name while a song plays), wait 2 s
#   bash p.sh swipe             swipe the page up (scroll down) once
#   bash p.sh back              the Back key, wait 2 s, print the screen
#   bash p.sh dump [N]          print the first N (default 30) tappable and visible elements
#   bash p.sh shot NAME         save the screen as C:/dev/encore-shots-rig/raw/NAME.png (look at it before keeping it: keep_shots.py)
source "$(dirname "$0")/phone.sh"
cmd=$1; shift
case "$cmd" in
  tap)   ui tap "$@" | cut -c1-110; sleep 2; d 26 ;;
  xy)    ui tapxy "$@" >/dev/null; sleep 2; d 26 ;;
  swipe) $ADB shell input swipe 540 1700 540 600 300; sleep 1.2; d 26 ;;
  back)  $ADB shell input keyevent KEYCODE_BACK; sleep 2; d 26 ;;
  dump)  d "${1:-30}" ;;
  shot)  shot "$1" ;;
  *) echo "usage: p.sh tap|xy|swipe|back|dump|shot" ;;
esac
