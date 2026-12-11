"""Makes a small made-up music library for the screenshot rig: sine-tone WAV files with real tags and a cover each.

Nothing here is anybody's music, so no licence question and no download. Usage: python make_music.py OUT_DIR
(needs mutagen and Pillow, both in the server's test venv).
"""
import math
import os
import struct
import sys
import wave

from mutagen.id3 import TALB, TCON, TDRC, TIT2, TPE1, TPE2, TRCK
from mutagen.wave import WAVE
from PIL import Image, ImageDraw, ImageFont

LIB = {
    ("The Lanterns", "Night Market", 2023, "Indie"): ["Paper Moon", "Copper Street", "Lantern Row", "Last Tram", "Sugar and Smoke"],
    ("The Lanterns", "Paper Boats", 2021, "Indie"): ["Small Waves", "Harbour Light", "Folded Map", "Rain on Tin"],
    ("Marlow Park", "Slow Light", 2024, "Electronic"): ["Dawn Signal", "Glass Hours", "Soft Machine", "Quiet Orbit", "Blue Static"],
    ("Quiet Harbor", "Low Tide", 2022, "Folk"): ["Salt Wind", "Old Pier", "Gulls at Six", "Net and Rope"],
    ("Quiet Harbor", "Salt and Cedar", 2020, "Folk"): ["Cedar Smoke", "The Long Field", "Lamp Oil", "Home by Dark"],
}
COLOURS = [(58, 80, 150), (150, 70, 40), (40, 120, 100), (110, 60, 140), (150, 120, 40)]


def tone(path, freq, seconds=14, rate=22050):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = bytearray()
        for i in range(int(rate * seconds)):
            fade = min(1.0, i / 2000, (rate * seconds - i) / 4000)
            frames += struct.pack("<h", int(9000 * fade * (math.sin(2 * math.pi * freq * i / rate) + 0.3 * math.sin(2 * math.pi * freq * 1.5 * i / rate))))
        w.writeframes(bytes(frames))


def cover(path, text, colour):
    im = Image.new("RGB", (600, 600), colour)
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("arialbd.ttf", 220)
    except OSError:
        f = ImageFont.load_default()
    d.text((300, 300), text, fill=(255, 255, 255), font=f, anchor="mm")
    im.save(path, "JPEG", quality=85)


def main(out):
    n = 0
    for k, ((artist, album, year, genre), songs) in enumerate(LIB.items()):
        folder = os.path.join(out, artist, album)
        os.makedirs(folder, exist_ok=True)
        cover(os.path.join(folder, "cover.jpg"), "".join(w[0] for w in album.split()[:2]), COLOURS[k % len(COLOURS)])
        for t, title in enumerate(songs, 1):
            p = os.path.join(folder, f"{t:02d} - {title}.wav")
            tone(p, 220 + 37 * (n % 13))
            w = WAVE(p)
            w.add_tags()
            w.tags.add(TIT2(encoding=3, text=title))
            w.tags.add(TPE1(encoding=3, text=artist))
            w.tags.add(TPE2(encoding=3, text=artist))
            w.tags.add(TALB(encoding=3, text=album))
            w.tags.add(TRCK(encoding=3, text=str(t)))
            w.tags.add(TDRC(encoding=3, text=str(year)))
            w.tags.add(TCON(encoding=3, text=genre))
            w.save()
            n += 1
    print(n, "songs in", out)


if __name__ == "__main__":
    main(sys.argv[1])
