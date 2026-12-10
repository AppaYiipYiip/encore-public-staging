#!/bin/bash
# The Lyrics control run for REQ-NFR-22 / M-16 (the lead's request, 10 Dec 2026): does visiting the Lyrics screen change where other screens sit?
#   lyrics_control.sh control    : cold start, then Home, Now playing (top and bottom) and Library WITHOUT ever opening Lyrics; saves dumps and pictures
#   lyrics_control.sh treatment  : cold start, open Now playing, open Lyrics, Back, then the same screens again; saves dumps and pictures
# Needs the Android 10 emulator (1080x2220, three-button bar, the bar's top at y=2088, serial emulator-5554) signed in, with a song in the mini player.
# Output dir: $OUT (default C:/dev/encore-shots-rig/lyrics-control). Compare the two runs with lyrics_compare.py.
source "$(dirname "$0")/phone.sh"
source "$(dirname "$0")/nbcheck.sh"
export NBTOP=${NBTOP:-2088}
OUT=${OUT:-C:/dev/encore-shots-rig/lyrics-control}
mkdir -p "$OUT"
PKG=app.encore.player
# What the phone says about the window: the app's system-UI flags, so a change after Lyrics shows even when no element moved.
flags() { $ADB shell dumpsys window windows | grep -E "mSystemUiVisibility|sysui|systemUiVisibility" | head -6; $ADB shell dumpsys window policy | grep -iE "mLastSystemUiFlags|mNavigationBarPosition|mDisplayCutout|mLastNavVisibility|mForceStatusBar|mNavBarOpacityMode" | head -8; }
snap() {  # snap TAG : dump, nbcheck, picture and window flags of the current screen
  ui dump > "$OUT/$1.txt" 2>&1
  echo "-- $1: $(grep -c '^\*' "$OUT/$1.txt") tappable"
  nbcheck | tee "$OUT/$1.nb"
  $ADB exec-out screencap -p > "$OUT/$1.png"
  flags > "$OUT/$1.flags" 2>&1
}
cold() { $ADB shell am force-stop $PKG; sleep 2; $ADB shell am start -W -n $PKG/$PKG.MainActivity > /dev/null; ui wait "Your Library" 40 > /dev/null; sleep 3; }
down() { for i in 1 2 3; do $ADB shell input swipe 540 1700 540 500 300; sleep 0.6; done; sleep 1; }
up() { for i in 1 2 3; do $ADB shell input swipe 540 500 540 1700 300; sleep 0.6; done; sleep 1; }
screens() {  # screens PREFIX : the four screens compared between the two runs
  snap "$1-home"
  ui tap "Open player" > /dev/null; sleep 2.5; snap "$1-nowplaying-top"; down; snap "$1-nowplaying-bottom"; up
  ui tap "Close player" > /dev/null 2>&1; sleep 2
  ui tap "Your Library" > /dev/null; sleep 2; snap "$1-library"
  ui tap "Home" > /dev/null; sleep 2
}
case "$1" in
  control)
    cold; screens A ;;
  treatment)
    cold
    ui tap "Open player" > /dev/null; sleep 2.5; down; snap B-lyrics-card-visible
    ui tap "Lyrics" > /dev/null; sleep 4; snap B-lyrics-screen
    $ADB shell input keyevent KEYCODE_BACK; sleep 2.5; snap B-after-back-nowplaying
    up   # the page keeps its scroll position: scroll to the top so the Close button is on screen again
    ui tap "Close player" > /dev/null 2>&1; sleep 2
    screens B ;;
  *) echo "usage: $0 control|treatment" ;;
esac
