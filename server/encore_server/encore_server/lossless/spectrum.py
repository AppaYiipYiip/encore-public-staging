"""Is a FLAC really lossless, or a lossy file (an MP3) put into a FLAC? Its own sound cannot say "same recording" apart from that: the fingerprint of `sound.py`
listens low and hears no difference. What a lossy encoder does leave is a **hard ceiling**: everything above some frequency is cut away, through the whole song.

The verdict is one of three, and only a plain case is refused:

* `lossy`: in every loud part of the song there is sound up to one frequency below 19.6 kHz, a sharp edge there, and next to nothing above it.
* `lossless`: sound reaches 20.75 kHz or higher.
* `unsure`: anything else: a gentle roll-off, a quiet or dull recording, a ceiling near 20 kHz (a good MP3 looks like that too). The copy is taken and said to be
  unsure of.

The limits were set on generated sound (`tests/integration/test_spectrum_ffmpeg.py`), not on a collection of real fakes.
"""

from __future__ import annotations

import array
import cmath
import math
import subprocess
from collections.abc import Sequence
from pathlib import Path

LOSSY_COPY = "This copy was made from a lower-quality file, so Encore threw it away."

RATE = 44100
SIZE = 4096
#: How many stretches of the song are listened to, spread over all of it.
WINDOWS = 120
_DECODE_TIMEOUT_S = 180
_BAND_HZ = 250.0
_FULL_FROM_HZ = 20_750.0
_CUT_BELOW_HZ = 19_600.0
_HEAR_TO_HZ = 21_500.0
#: A stretch quieter than this (root mean square of 16-bit samples) says nothing about what is cut away.
_QUIET = 300.0
#: How far under the middle frequencies (10 to 14 kHz) the sound above a ceiling must be to count as nothing.
_NOTHING_DB, _EDGE_DB, _HEARD_DB, _DULL_DB = 45.0, 30.0, 30.0, 60.0

_HANN = [0.5 - 0.5 * math.cos(2 * math.pi * n / (SIZE - 1)) for n in range(SIZE)]
_TWIDDLES = [cmath.exp(-2j * math.pi * k / SIZE) for k in range(SIZE // 2)]


def _fft(values: list[complex]) -> list[complex]:
    """Radix two, in place, for [SIZE] values."""
    n = len(values)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j |= bit
        if i < j:
            values[i], values[j] = values[j], values[i]
    length = 2
    while length <= n:
        half, step = length >> 1, n // length
        for start in range(0, n, length):
            for k in range(half):
                low = values[start + k]
                high = values[start + k + half] * _TWIDDLES[k * step]
                values[start + k], values[start + k + half] = low + high, low - high
        length <<= 1
    return values


def _bands(samples: Sequence[int]) -> list[float]:
    """The power in each band of one stretch, up to the highest frequency looked at."""
    spectrum = _fft([complex(samples[n] * _HANN[n]) for n in range(SIZE)])
    hz = RATE / SIZE
    count = int(_HEAR_TO_HZ / _BAND_HZ)
    bands = [0.0] * count
    widths = [0] * count
    for k in range(SIZE // 2):
        band = int(k * hz / _BAND_HZ)
        if band < count:
            bands[band] += spectrum[k].real ** 2 + spectrum[k].imag ** 2
            widths[band] += 1
    return [power / max(1, width) for power, width in zip(bands, widths, strict=True)]


def _db(power: float) -> float:
    return 10 * math.log10(power + 1e-9)


def _band(hz: float) -> int:
    return int(hz / _BAND_HZ)


def verdict_of_samples(samples: Sequence[int]) -> str:
    """[samples] are one channel of 16-bit sound at 44.1 kHz."""
    total = len(samples) - SIZE
    if total < 0:
        return "unsure"
    loud: list[list[float]] = []
    for i in range(WINDOWS):
        start = total * i // max(1, WINDOWS - 1)
        piece = samples[start : start + SIZE]
        if math.sqrt(sum(s * s for s in piece) / SIZE) >= _QUIET:
            loud.append(_bands(piece))
    if len(loud) < 8:
        return "unsure"
    # the loudest a band ever gets, but for one stretch in twenty: a ceiling has to hold through the whole song
    reach = [_db(sorted(bands[b] for bands in loud)[int(len(loud) * 0.95)]) for b in range(len(loud[0]))]
    middle = sorted(reach[_band(10_000) : _band(14_000)])
    reference = middle[len(middle) // 2]
    if reference < max(reach) - _DULL_DB:
        return "unsure"  # next to nothing up there to begin with: no ceiling could be told apart
    heard = [b for b in range(_band(14_000), len(reach)) if reach[b] > reference - _HEARD_DB]
    if not heard:
        return "unsure"
    top = (heard[-1] + 1) * _BAND_HZ
    if top >= _FULL_FROM_HZ:
        return "lossless"
    above = reach[_band(top + 500) :]
    below = reach[_band(top - 750) : _band(top)]
    if (
        top <= _CUT_BELOW_HZ
        and above
        and below
        and max(above) < reference - _NOTHING_DB
        and max(below) - max(above[:2]) >= _EDGE_DB
    ):
        return "lossy"
    return "unsure"


def verdict_of_file(path: Path) -> str:
    """The verdict on a file, decoded by ffmpeg to one channel. `unsure` when it cannot be decoded (whether it is whole is `verify.py`'s question)."""
    try:
        done = subprocess.run(  # noqa: S603 - a fixed program, and the path is one Encore made
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-i",
                str(path),
                "-map",
                "0:a:0",
                "-ac",
                "1",
                "-ar",
                str(RATE),
                "-f",
                "s16le",
                "-",
            ],  # noqa: S607
            capture_output=True,
            timeout=_DECODE_TIMEOUT_S,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return "unsure"
    samples = array.array("h")
    samples.frombytes(done.stdout[: len(done.stdout) // 2 * 2])
    return verdict_of_samples(samples)
