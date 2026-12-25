"""Is a downloaded file really a lossless copy of THIS song? (P4-04)

The file came from a stranger on the Soulseek network, so nothing about it is believed: not its name, not its ending, not what it says about itself.

1. **It is FLAC.** The bytes start as FLAC does, and ffmpeg is told to read it as FLAC and nothing else (`-f flac`, local files only), so a file that is really
   a playlist or a video cannot make ffmpeg open anything else. An MP3 renamed `.flac` fails here.
2. **It is whole.** Every sample is decoded. The number of samples must be what the file's own header says, and the checksum of the decoded audio that FLAC stores
   must match. A download that stopped half way, or was damaged, fails here.
3. **It says it is this song.** Its title (with the same version words: a live or remixed one is another recording), its track artist and its length must agree
   with the song in the library. A file with no title or artist tag is refused: there is nothing to compare.

What a file says about itself is its sender's word; that it **sounds** like the person's own copy is checked after this, in `sound.py`.

**What this cannot tell:** a lossy file (an MP3) that somebody converted to FLAC is valid FLAC in every way this looks at. Finding that needs a look at the sound's
spectrum, which is not done here.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from ..keeper.placement import DURATION_TOLERANCE_MS
from ..navidrome import artist_names
from ..textnorm import artist_key, ratio, title_key, version_signature

#: A song bigger than this is not a song (a 24-bit, 192 kHz album side is well under it).
MAX_BYTES = 700 * 1024 * 1024
#: No single recording a person picks is longer than this.
MAX_SECONDS = 2 * 3600
#: How long ffmpeg may take over one file.
DECODE_TIMEOUT_S = 600
PROBE_TIMEOUT_S = 60
#: How close an artist's name must be.
ARTIST_CLOSE = 0.9


class Refused(Exception):
    """The file is not what was asked for; the message is a plain sentence for the Host."""


@dataclass(frozen=True)
class Wanted:
    title: str
    artists: tuple[str, ...]
    duration_ms: int | None


@dataclass(frozen=True)
class StreamInfo:
    sample_rate: int
    channels: int
    bits: int
    samples: int
    md5: bytes

    @property
    def duration_ms(self) -> int:
        return round(self.samples * 1000 / self.sample_rate)


def read_stream_info(path: Path) -> StreamInfo:
    """The header FLAC itself keeps (STREAMINFO): read from the bytes, after an ID3 tag some programs put in front."""
    try:
        with path.open("rb") as handle:
            head = handle.read(10)
            if head[:3] == b"ID3" and len(head) == 10:
                size = 0
                for byte in head[6:10]:
                    size = (size << 7) | (byte & 0x7F)
                handle.seek(10 + size + (10 if head[5] & 0x10 else 0))
            else:
                handle.seek(0)
            magic = handle.read(4)
            block = handle.read(4)
            data = handle.read(34)
    except OSError:
        raise Refused("The downloaded file could not be read.") from None
    if magic != b"fLaC" or len(block) != 4 or block[0] & 0x7F != 0 or len(data) != 34:
        raise Refused("It is not a FLAC file, whatever its name says.")
    packed = int.from_bytes(data[10:18], "big")
    info = StreamInfo(
        sample_rate=packed >> 44,
        channels=((packed >> 41) & 0x7) + 1,
        bits=((packed >> 36) & 0x1F) + 1,
        samples=packed & ((1 << 36) - 1),
        md5=data[18:34],
    )
    if info.sample_rate <= 0 or info.samples <= 0:
        raise Refused("The file does not say how long it is, so it cannot be checked.")
    if info.samples / info.sample_rate > MAX_SECONDS:
        raise Refused("The file is far too long to be one song.")
    return info


def _probe(path: Path, ffprobe: str) -> dict[str, str]:
    """The file's tags, lower-cased, after checking that what is in it is FLAC audio."""
    argv = [
        ffprobe, "-v", "error", "-protocol_whitelist", "file", "-f", "flac",
        "-show_entries", "stream=codec_type,codec_name:format_tags", "-of", "json", str(path),
    ]  # fmt: skip
    try:
        done = subprocess.run(argv, capture_output=True, timeout=PROBE_TIMEOUT_S, check=False)  # noqa: S603 - a list, never a shell
        answer = json.loads(done.stdout.decode("utf-8", "replace") or "{}") if done.returncode == 0 else None
    except FileNotFoundError:
        raise Refused("This server cannot check music files (ffmpeg is not installed).") from None
    except (subprocess.TimeoutExpired, ValueError, OSError):
        answer = None
    if not isinstance(answer, dict):
        raise Refused("The file could not be read as FLAC.")
    audio = [s for s in answer.get("streams") or [] if isinstance(s, dict) and s.get("codec_type") == "audio"]
    if len(audio) != 1 or audio[0].get("codec_name") != "flac":
        raise Refused("The sound inside is not FLAC.")
    tags = (answer.get("format") or {}).get("tags") or {}
    return {str(k).lower(): str(v) for k, v in tags.items()}


def _decode(path: Path, info: StreamInfo, ffmpeg: str) -> None:
    """Every sample, counted and checksummed as it comes out."""
    if info.bits <= 8:
        codec, width = "pcm_s8", 1
    elif info.bits <= 16:
        codec, width = "pcm_s16le", 2
    elif info.bits <= 24:
        codec, width = "pcm_s24le", 3
    else:
        codec, width = "pcm_s32le", 4
    expected = info.samples * info.channels * width
    argv = [
        ffmpeg, "-v", "error", "-nostdin", "-xerror", "-protocol_whitelist", "file,pipe", "-f", "flac", "-i", str(path),
        "-map", "0:a:0", "-f", {"pcm_s8": "s8", "pcm_s16le": "s16le", "pcm_s24le": "s24le", "pcm_s32le": "s32le"}[codec],
        "-c:a", codec, "pipe:1",
    ]  # fmt: skip
    try:
        process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)  # noqa: S603 - a list, never a shell
    except OSError:
        raise Refused("This server cannot check music files (ffmpeg is not installed).") from None
    timer = threading.Timer(DECODE_TIMEOUT_S, process.kill)
    timer.start()
    digest = hashlib.md5(usedforsecurity=False)
    seen = 0
    try:
        assert process.stdout is not None
        while seen <= expected:
            chunk = process.stdout.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
            seen += len(chunk)
    finally:
        if seen > expected:
            process.kill()
        code = process.wait()
        timer.cancel()
        if process.stdout is not None:
            process.stdout.close()
    if code != 0 or seen != expected:
        raise Refused("The file is damaged or incomplete.")
    # A checksum of zeros means the program that made the file stored none; an unusual depth is stored in a width ffmpeg does not give back.
    if info.md5 != bytes(16) and info.bits in (8, 16, 24) and digest.digest() != info.md5:
        raise Refused("The sound does not match the file's own checksum, so it was damaged.")


def _same_artist(found: Sequence[str], wanted: Sequence[str]) -> bool:
    ours = [artist_key(name) for name in wanted if name]
    theirs = [artist_key(name) for listed in found if listed for name in artist_names(listed)]
    return any(ratio(a, b) >= ARTIST_CLOSE for a in ours for b in theirs)


def check_same_song(wanted: Wanted, tags: dict[str, str], length_ms: int) -> None:
    title = tags.get("title", "").strip()
    # Who plays this TRACK. The album's artist says who the record is by, and counts only when the file names nobody else.
    artists = [tags.get(name, "").strip() for name in ("artist", "artists")]
    if not any(artists):
        artists = [tags.get(name, "").strip() for name in ("album_artist", "albumartist")]
    if not title or not any(artists):
        raise Refused("The file does not say which song and artist it is.")
    if title_key(title) != title_key(wanted.title) or version_signature(title) != version_signature(wanted.title):
        raise Refused("It is another song or another version of it (the title differs).")
    if not _same_artist(artists, wanted.artists):
        raise Refused("It is by another artist.")
    if not wanted.duration_ms:
        raise Refused("The library does not say how long this song is, so a copy cannot be checked.")
    if abs(length_ms - wanted.duration_ms) > DURATION_TOLERANCE_MS:
        raise Refused("It is another recording (the length differs).")


def verify(path: Path, wanted: Wanted, *, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe") -> StreamInfo:
    """Raises [Refused] with the reason unless [path] is a whole FLAC of [wanted]."""
    try:
        size = path.stat().st_size
    except OSError:
        raise Refused("The downloaded file could not be read.") from None
    if not 0 < size <= MAX_BYTES:
        raise Refused("The file is empty or far too big to be one song.")
    info = read_stream_info(path)
    tags = _probe(path, ffprobe)
    # The cheap refusals first: decoding a whole song is the expensive part.
    check_same_song(wanted, tags, info.duration_ms)
    _decode(path, info, ffmpeg)
    return info
