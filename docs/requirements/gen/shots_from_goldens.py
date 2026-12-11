"""Copies the app's own golden pictures into atlas-shots/ as small webp files, named <screen>--<state>.webp.

A golden is drawn by a Flutter widget test from the REAL screen code with MADE-UP songs and a test account; the test fails if the
screen changes, so it is the app as built, not a drawing. It is not a walk on a phone. (D-79: the atlas wants the app as it is.)
Run by hand when the goldens change: python gen/shots_from_goldens.py
"""
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REQ = os.path.dirname(HERE)
SRC = os.path.normpath(os.path.join(REQ, "..", "..", "app", "test", "features", "goldens", "linux"))
DST = os.path.join(REQ, "atlas-shots")
os.makedirs(DST, exist_ok=True)

# golden file -> (screen, state)
MAP = {
    "home.png": ("S-10", "golden-home-with-mini-player"),
    "search_browse.png": ("S-11", "golden-browse-all"),
    "search_results.png": ("S-12", "golden-results-for-peri"),
    "library_list.png": ("S-14", "golden-your-library"),
    "playlist_mosaic.png": ("S-17", "golden-playlist-with-mosaic-cover"),
    "album.png": ("S-18", "golden-album"),
    "now_playing.png": ("S-31", "golden-now-playing"),
    "now_playing_waiting.png": ("S-31", "golden-now-playing-waiting-for-server"),
    "lyrics.png": ("S-32", "golden-lyrics-synced"),
    "lyrics_controls.png": ("S-32", "golden-lyrics-with-controls"),
    "you_drawer.png": ("S-27", "golden-profile-menu"),
    "settings.png": ("S-70", "golden-settings"),
    "year_in_music.png": ("S-52", "golden-year-in-music"),
    "onboarding.png": ("S-01", "golden-welcome-and-connect-form"),
}
n = 0
for f, (sid, state) in MAP.items():
    im = Image.open(os.path.join(SRC, f)).convert("RGB")
    w = 540 if im.width > 600 else im.width
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    out = os.path.join(DST, f"{sid}--{state}.webp")
    im.save(out, "WEBP", quality=82, method=6)
    n += 1
    print(os.path.basename(out), im.size, os.path.getsize(out) // 1024, "KB")
print(n, "pictures written")
