"""Turns the viewed raw pictures of the rig into atlas-shots/*.webp (phone: 5 px border cropped, 540 wide; web: 900 wide). Only names listed here are kept."""
import os
from PIL import Image
RAW = "C:/dev/encore-shots-rig/raw/"
DST = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "atlas-shots")
PHONE = {"P-first": "S-01--emu-welcome", "P-join": "S-02--emu-join-invitation", "S-10--emu-home": "S-10--emu-home",
         "S-14--emu-your-library-empty": "S-14--emu-your-library-empty", "S-11--emu-search-start": "S-11--emu-search-start",
         "S-12--emu-results-for-marlow-park": "S-12--emu-results-for-marlow-park", "S-19--emu-artist": "S-19--emu-artist", "S-18--emu-album": "S-18--emu-album",
         "S-30--emu-mini-player-on-album": "S-30--emu-mini-player-on-album", "S-31--emu-now-playing": "S-31--emu-now-playing",
         "S-31--emu-now-playing-playing-and-liked": "S-31--emu-now-playing-playing", "S-33--emu-queue": "S-33--emu-queue",
         "S-34--emu-song-menu": "S-34--emu-song-menu", "S-35--emu-sleep-timer": "S-35--emu-sleep-timer",
         "S-14--emu-your-library": "S-14--emu-your-library-with-content", "S-22--emu-create-menu": "S-22--emu-create-menu",
         "S-22--emu-new-playlist-name": "S-22--emu-new-playlist-name", "S-17--emu-playlist-empty": "S-17--emu-playlist-empty",
         "S-15--emu-liked-songs": "S-15--emu-liked-songs", "S-27--emu-profile-menu": "S-27--emu-profile-menu-member",
         "S-24--emu-whats-new": "S-24--emu-whats-new-empty", "S-71--emu-your-server": "S-71--emu-your-server-member",
         "S-70--emu-settings": "S-70--emu-settings-member", "S-72--emu-settings-Playback": "S-72--emu-settings-playback",
         "S-72--emu-settings-Downloads": "S-72--emu-settings-downloads-and-storage", "S-72--emu-settings-Privacy": "S-72--emu-settings-privacy",
         "S-72--emu-settings-Library": "S-72--emu-settings-library-and-sync", "S-72--emu-settings-Import": "S-72--emu-settings-import-music",
         "S-52--emu-year-in-music": "S-52--emu-year-in-music-empty", "S-50--emu-jam-lobby": "S-50--emu-jam-lobby-host",
         "S-50--emu-jam-add-songs-sheet": "S-50--emu-jam-add-songs-sheet", "S-50--emu-jam-start": "S-50--emu-jam-start"}
WEB = {"setup0": "W-01--web-first-run-create-owner", "setup2-after": "W-01--web-recovery-key", "W-02--web-admin-home": "W-02--web-admin-home",
       "W-03--web-admin-people": "W-03--web-admin-people", "W-04--web-admin-away-from-home": "W-04--web-admin-away-from-home",
       "W-04--web-admin-backups": "W-04--web-admin-backups", "W-05--web-join-page-valid": "W-05--web-join-page-valid",
       "W-05--web-join-page-dead-link": "W-05--web-join-page-dead-link"}
n = 0
for src, dst in {**PHONE, **WEB}.items():
    p = RAW + src + ".png"
    if not os.path.exists(p):
        print("missing", src); continue
    im = Image.open(p).convert("RGB")
    if src in PHONE:
        im = im.crop((5, 5, im.width - 5, im.height - 5)); w = 540
    else:
        w = 900
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    im.save(os.path.join(DST, dst + ".webp"), "WEBP", quality=82, method=6); n += 1
print(n, "pictures kept")
