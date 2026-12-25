"""What says which ALBUM a file is on, read from the person's own file so that the copy lands on the same one (P4-04).

The music server does not tell albums apart by their name alone: a MusicBrainz album id, or the album artist with the album, its version and release date, make
the identity. A copy that lacked any of these would be filed as a second album of the same name, and the song would leave its place in the library. So these tags
are copied from the original, word for word. The original is only read.

The artist tags come too: a file with no album artist is filed under an album artist made from them, so the copy must say the same artists in the same words.
And what the original does NOT have, the copy does not get either (`deliver.set_tags`): an album artist that was not there moves a song to another album.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

#: The Vorbis names (what a FLAC holds) of the tags that decide or order an album.
NAMES = (
    "artist",
    "artists",
    "album",
    "albumartist",
    "albumartists",
    "date",
    "originaldate",
    "releasedate",
    "albumversion",
    "musicbrainz_albumid",
    "musicbrainz_releasegroupid",
    "musicbrainz_albumartistid",
    "musicbrainz_albumcomment",
    "compilation",
    "tracknumber",
    "tracktotal",
    "discnumber",
    "disctotal",
    "discsubtitle",
)


def _plain(name: str) -> str:
    """`MusicBrainz Album Id`, `musicbrainz_albumid` and `MUSICBRAINZ_ALBUMID` are one name."""
    return "".join(ch for ch in name.lower() if ch.isalnum())


_BY_PLAIN = {_plain(name): name for name in NAMES} | {"year": "date", "version": "albumversion"}
_ID3 = {
    "TPE1": "artist",
    "TALB": "album",
    "TPE2": "albumartist",
    "TDRC": "date",
    "TDOR": "originaldate",
    "TDRL": "releasedate",
    "TCMP": "compilation",
    "TSST": "discsubtitle",
}
_MP4 = {"\xa9ART": "artist", "\xa9alb": "album", "aART": "albumartist", "\xa9day": "date", "cpil": "compilation"}
_MP4_FREE = "----:com.apple.iTunes:"


def _texts(value: Any) -> list[str]:
    values = value if isinstance(value, list) else [value]
    out = []
    for item in values:
        if isinstance(item, bytes):
            text = item.decode("utf-8", "replace")
        elif isinstance(item, bool):
            text = "1" if item else ""
        else:
            text = str(item)
        if text.strip():
            out.append(text.strip())
    return out


def _numbers(found: dict[str, list[str]], number: str, total: str, text: str) -> None:
    """ID3 writes "3/12" in one tag."""
    first, _, second = text.partition("/")
    if first.strip():
        found[number] = [first.strip()]
    if second.strip():
        found[total] = [second.strip()]


def album_tags(path: Path) -> dict[str, list[str]]:
    """The artist and album tags of [path] under their FLAC names; empty when the file cannot be read or has none."""
    try:
        import mutagen
        from mutagen.id3 import ID3
        from mutagen.mp4 import MP4Tags

        audio = mutagen.File(str(path))
        tags = audio.tags if audio is not None else None
    except Exception:  # noqa: BLE001 - a file that cannot be read gives no tags; the copy then has the library's own
        return {}
    if tags is None:
        return {}
    found: dict[str, list[str]] = {}
    if isinstance(tags, ID3):
        for frame in tags.values():  # type: ignore[no-untyped-call, unused-ignore]
            kind = frame.FrameID
            if kind == "TXXX":
                name = _BY_PLAIN.get(_plain(frame.desc))
                if name:
                    found[name] = _texts(list(frame.text))
            elif kind in ("TRCK", "TPOS") and frame.text:
                number, total = ("tracknumber", "tracktotal") if kind == "TRCK" else ("discnumber", "disctotal")
                _numbers(found, number, total, str(frame.text[0]))
            elif kind in _ID3:
                found[_ID3[kind]] = _texts([str(t) for t in frame.text])
    elif isinstance(tags, MP4Tags):
        for key, value in tags.items():  # type: ignore[no-untyped-call, unused-ignore]
            if key in _MP4:
                found[_MP4[key]] = _texts(value)
            elif key in ("trkn", "disk") and value:
                number, total = ("tracknumber", "tracktotal") if key == "trkn" else ("discnumber", "disctotal")
                first, second = value[0]
                _numbers(found, number, total, f"{first or ''}/{second or ''}")
            elif key.startswith(_MP4_FREE):
                name = _BY_PLAIN.get(_plain(key[len(_MP4_FREE) :]))
                if name:
                    found[name] = _texts([bytes(v) for v in value])
    else:  # Vorbis comments (FLAC, Ogg, Opus) and APE: the names are the names
        for key, value in tags.items():
            name = _BY_PLAIN.get(_plain(key))
            if name:
                found[name] = _texts(value if isinstance(value, list) else str(value))
    return {name: values for name, values in found.items() if values}
