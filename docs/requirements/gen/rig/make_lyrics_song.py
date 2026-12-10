"""Makes ONE made-up tone song whose tags match a public lyrics-service record, so the app finds lyrics for it (the picture S-32 and the Lyrics screen).

    python make_lyrics_song.py OUT_DIR "Title" "Artist" "Album" SECONDS

The phone asks the lyrics service (lrclib.net) by title, artist, album and length (a record whose length is within 3 s or 2 % counts as the same song), so
pick a record of a song whose words are in the public domain (a nursery rhyme), look its length up with
`curl "https://lrclib.net/api/search?track_name=..."`, and give the same length here. The audio is a quiet sine tone: nothing of anybody's music.
Needs mutagen and Pillow (both in the server's test venv). Remove the folder and rescan afterwards: it is not part of the rig's normal library.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_music import COLOURS, cover, tone  # noqa: E402
from mutagen.id3 import TALB, TIT2, TPE1, TPE2  # noqa: E402
from mutagen.wave import WAVE  # noqa: E402

out, title, artist, album, seconds = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
folder = os.path.join(out, artist, album)
os.makedirs(folder, exist_ok=True)
cover(os.path.join(folder, "cover.jpg"), "".join(w[0] for w in album.split()[:2]).upper() or "L", COLOURS[2])
path = os.path.join(folder, f"01 - {title}.wav")
tone(path, 261.6, seconds=seconds)
w = WAVE(path)
w.add_tags()
for frame in (TIT2(encoding=3, text=title), TPE1(encoding=3, text=artist), TPE2(encoding=3, text=artist), TALB(encoding=3, text=album)):
    w.tags.add(frame)
w.save()
print(path, os.path.getsize(path), "bytes,", seconds, "s")
