"""Makes 1,000 tiny made-up tone songs (100 albums by 20 artists) so a playlist of 1,000 songs exists on the rig (M-1, REQ-NFR-01, 13).

    python make_scroll_library.py OUT_DIR            (OUT_DIR is a folder inside the rig's music folder, e.g. .../music/Scroll Test)

Each song is 2 seconds of a quiet tone (a 32 KB file): nothing of anybody's music. Titles are made from word lists, some long on purpose so rows wrap like real
ones. Needs mutagen (the rig's pictures venv has it). After the run: trigger a scan of the music server, then `scroll_playlist.py make` makes the playlist.
Remove the folder and rescan afterwards: this is not part of the rig's normal library (the pictures are taken without it).
"""
import math
import os
import struct
import sys
import wave

from mutagen.id3 import TALB, TIT2, TPE1, TPE2, TRCK  # noqa: E402
from mutagen.wave import WAVE  # noqa: E402

out = sys.argv[1]
A = ["Amber", "Bright", "Cold", "Dawn", "Echo", "Faded", "Glass", "Hollow", "Iron", "Jade", "Kind", "Low", "Mellow", "Neon", "Open", "Pale", "Quiet", "Red", "Slow", "Tidal"]
B = ["Harbor", "Signal", "Static", "Garden", "River", "Light", "Hours", "Smoke", "Weather", "Letters", "Windows", "Stations", "Hills", "Rooms", "Names", "Maps", "Roads", "Fires", "Birds", "Tides"]
C = ["", "", "", " (Slow Version)", " (a very long title that wraps onto a second line in a list)", " - Reprise", " (Live in the Hall)", ""]
n = 0
for ai in range(100):
    artist = f"{A[ai % 20]} {B[(ai * 7) % 20]} Band {ai % 20}"
    album = f"{B[(ai * 3) % 20]} and {A[(ai * 11) % 20]} {ai}"
    folder = os.path.join(out, artist, album)
    os.makedirs(folder, exist_ok=True)
    for t in range(10):
        title = f"{A[(ai + t * 3) % 20]} {B[(ai * 5 + t) % 20]} {n}{C[(ai + t) % 8]}"
        path = os.path.join(folder, f"{t + 1:02d} - {A[(ai + t * 3) % 20]} {B[(ai * 5 + t) % 20]} {n}.wav"[:100])
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            f = 220 + 11 * (n % 20)
            w.writeframes(b"".join(struct.pack("<h", int(6000 * math.sin(2 * math.pi * f * i / 8000))) for i in range(16000)))
        m = WAVE(path)
        m.add_tags()
        for frame in (TIT2(encoding=3, text=title), TPE1(encoding=3, text=artist), TPE2(encoding=3, text=artist), TALB(encoding=3, text=album), TRCK(encoding=3, text=str(t + 1))):
            m.tags.add(frame)
        m.save()
        n += 1
print(n, "songs in", out)
