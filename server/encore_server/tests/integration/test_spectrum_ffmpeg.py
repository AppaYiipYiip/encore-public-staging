"""The fake-lossless check on real files (ffmpeg): an MP3 put into a FLAC is thrown away, a FLAC of the same sound is not. The sound is generated; how often real
fakes are caught is not known from this."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from encore_server.lossless.spectrum import verdict_of_file

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


def ffmpeg(*arguments: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *arguments], check=True, timeout=120)  # noqa: S603, S607


@pytest.fixture(scope="module")
def noise(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Twelve seconds of noise over the whole band."""
    path = tmp_path_factory.mktemp("spectrum") / "noise.flac"
    ffmpeg("-f", "lavfi", "-i", "anoisesrc=color=pink:sample_rate=44100:amplitude=0.6:duration=12:seed=3", "-ac", "2", str(path))
    return path


def test_the_original_is_lossless(noise: Path) -> None:
    assert verdict_of_file(noise) == "lossless"


@pytest.mark.parametrize("rate", ["128k", "160k"])
def test_an_mp3_put_into_a_flac_is_caught(noise: Path, tmp_path: Path, rate: str) -> None:
    mp3, fake = tmp_path / "a.mp3", tmp_path / "a.flac"
    ffmpeg("-i", str(noise), "-c:a", "libmp3lame", "-b:a", rate, str(mp3))
    ffmpeg("-i", str(mp3), str(fake))
    assert verdict_of_file(fake) == "lossy"


def test_a_dull_but_genuine_recording_is_not_called_lossy(noise: Path, tmp_path: Path) -> None:
    dull = tmp_path / "dull.flac"
    ffmpeg("-i", str(noise), "-af", "lowpass=f=7000:poles=2", str(dull))  # a gentle filter, as an old recording's
    assert verdict_of_file(dull) != "lossy"


def test_what_cannot_be_decoded_is_not_judged(tmp_path: Path) -> None:
    (tmp_path / "bad.flac").write_bytes(b"not sound")
    assert verdict_of_file(tmp_path / "bad.flac") == "unsure"
