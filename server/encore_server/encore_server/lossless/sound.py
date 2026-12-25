"""Does a downloaded file SOUND like the person's own copy of the song? (P4-04)

The title, artist and length of a file are what its sender wrote, so any audio can carry them. What cannot be written by hand is how it sounds: ffmpeg's chromaprint
writes a fingerprint of the sound (one number for about every eighth of a second), and two encodings of one recording give nearly the same numbers, while another
recording gives numbers that differ in about half of their bits. The downloaded file's fingerprint is laid against the person's own, shifted a little either way
(encoders add silence at the start), and must agree **over the whole song and in every ten seconds of it**, so that a file which is right for half the song does
not pass on its average.

This needs the person's own file and an ffmpeg with chromaprint (the server image's has it). Without either, nothing is added.
"""

from __future__ import annotations

import struct
import subprocess
from collections.abc import Sequence
from pathlib import Path

from .verify import DECODE_TIMEOUT_S, Refused

#: The part of the bits that may differ over the whole song, and in any one window. **Measured on made-up tunes, not on real music** (`integration/test_lossless.py`).
MAX_DIFFERENCE = 0.20
MAX_WINDOW_DIFFERENCE = 0.30
#: About ten seconds.
WINDOW = 80
#: How far one may be shifted against the other: about five seconds.
MAX_SHIFT = 40
#: Fewer numbers than this (about seven seconds of sound) say too little to compare.
MIN_ITEMS = 40


def fingerprint(path: Path, *, flac: bool = False, ffmpeg: str = "ffmpeg") -> list[int]:
    """The fingerprint of the whole of [path]. [flac]: the file came from a stranger, so ffmpeg reads it as FLAC and nothing else."""
    argv = [
        ffmpeg, "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe", *(["-f", "flac"] if flac else []), "-i", str(path),
        "-map", "0:a:0", "-ac", "1", "-ar", "11025", "-f", "chromaprint", "-fp_format", "raw", "pipe:1",
    ]  # fmt: skip
    try:
        done = subprocess.run(argv, capture_output=True, timeout=DECODE_TIMEOUT_S, check=False)  # noqa: S603 - a list, never a shell
    except (OSError, subprocess.TimeoutExpired):
        raise Refused("The sound of the file could not be read.") from None
    count = len(done.stdout) // 4
    if done.returncode != 0 or len(done.stdout) % 4 or count < MIN_ITEMS:
        raise Refused("The sound of the file could not be read, or is too short to compare.")
    return list(struct.unpack(f"<{count}I", done.stdout))


def difference(own: Sequence[int], other: Sequence[int]) -> tuple[float, float]:
    """The part of the bits that differ at the best shift: over everything compared, and in the worst window. `(1.0, 1.0)` when too little of [own] can be compared."""
    needed = max(MIN_ITEMS, len(own) - MAX_SHIFT - 8)
    best: tuple[float, list[int]] | None = None
    for shift in range(-MAX_SHIFT, MAX_SHIFT + 1):
        wrong = [(a ^ b).bit_count() for a, b in zip(own[max(0, -shift) :], other[max(0, shift) :], strict=False)]
        if len(wrong) < needed:
            continue
        rate = sum(wrong) / (32 * len(wrong))
        if best is None or rate < best[0]:
            best = (rate, wrong)
    if best is None:
        return 1.0, 1.0
    rate, wrong = best
    starts = list(range(0, max(1, len(wrong) - WINDOW + 1), WINDOW))
    starts.append(max(0, len(wrong) - WINDOW))  # the end is looked at as closely as the rest
    worst = max(sum(part) / (32 * len(part)) for part in (wrong[start : start + WINDOW] for start in starts))
    return rate, worst


def same_sound(own: Sequence[int], other: Sequence[int]) -> bool:
    rate, worst = difference(own, other)
    return rate <= MAX_DIFFERENCE and worst <= MAX_WINDOW_DIFFERENCE
