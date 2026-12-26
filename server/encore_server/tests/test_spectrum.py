"""The fake-lossless check's judgement (`lossless/spectrum.py`) on sound made here: a full band, a hard ceiling, a gentle roll-off, quiet. The same against real
MP3 files and ffmpeg is in `integration/test_spectrum_ffmpeg.py`."""

from __future__ import annotations

import cmath
import math
import random

import pytest

from encore_server.lossless import spectrum

#: A stretch of made sound is built from its frequencies, one stretch after another.
BLOCK = spectrum.SIZE


def made(gain_of: object, *, seconds: int = 8, level: float = 3000.0, seed: int = 7) -> list[int]:
    """Noise whose frequencies are each as loud as [gain_of] says (hertz -> 0..1): one stretch, repeated (a repeat has no clicks where it is joined)."""
    noise = random.Random(seed)
    hz = spectrum.RATE / BLOCK
    bins = [0j] * BLOCK
    for k in range(1, BLOCK // 2):
        gain = gain_of(k * hz)  # type: ignore[operator]
        value = cmath.rect(gain * noise.uniform(0.5, 1.0), noise.uniform(0, 2 * math.pi))
        bins[k], bins[BLOCK - k] = value, value.conjugate()
    back = spectrum._fft([b.conjugate() for b in bins])  # noqa: SLF001 - the inverse, by the same machine
    peak = max(abs(v.real) for v in back) or 1.0
    block = [round(v.real / peak * level * 3) for v in back]
    return block * (seconds * spectrum.RATE // BLOCK)


@pytest.fixture(scope="module")
def full() -> list[int]:
    return made(lambda f: 1.0)


def test_sound_that_reaches_the_top_is_lossless(full: list[int]) -> None:
    assert spectrum.verdict_of_samples(full) == "lossless"


@pytest.mark.parametrize("ceiling", [16_000, 17_500, 19_000])
def test_a_hard_ceiling_below_19600_is_a_lossy_file(ceiling: int) -> None:
    assert spectrum.verdict_of_samples(made(lambda f: 1.0 if f < ceiling else 0.0)) == "lossy"


@pytest.mark.parametrize("ceiling", [19_750, 20_300])
def test_a_ceiling_near_20_khz_is_not_judged(ceiling: int) -> None:
    """A good MP3 looks like that, and so does many a genuine master: neither is claimed."""
    assert spectrum.verdict_of_samples(made(lambda f: 1.0 if f < ceiling else 0.0)) == "unsure"


def test_a_dull_recording_that_rolls_off_gently_is_not_called_lossy() -> None:
    gentle = made(lambda f: 1.0 if f < 8000 else 10 ** (-(f - 8000) / 1000 * 5 / 20))  # 5 dB less with every kHz
    assert spectrum.verdict_of_samples(gentle) != "lossy"


def test_one_bright_part_keeps_a_whole_song_from_being_called_lossy(full: list[int]) -> None:
    dull = made(lambda f: 1.0 if f < 16_000 else 0.0, seconds=16)
    assert spectrum.verdict_of_samples(dull[: len(dull) // 2] + full[: len(full) // 2] + dull[len(dull) // 2 :]) != "lossy"


def test_silence_and_very_short_sound_are_not_judged() -> None:
    assert spectrum.verdict_of_samples([0] * spectrum.RATE * 4) == "unsure"
    assert spectrum.verdict_of_samples([1000] * 100) == "unsure"


def test_a_recording_with_next_to_no_treble_is_not_judged() -> None:
    assert spectrum.verdict_of_samples(made(lambda f: 1.0 if f < 3000 else 0.0)) == "unsure"
