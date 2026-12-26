"""The same with the REAL yt-dlp: only its YouTube step is replaced, by an invented answer, so nothing goes out. And what yt-dlp needs to solve
YouTube's puzzles is there."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from encore_server.sources.youtube.errors import DownloadError
from encore_server.sources.youtube.lean import InProcessExtractor

yt_dlp = pytest.importorskip("yt_dlp")

VIDEO = "abcdefghijk"
#: Picture and sound in one file, which the server does not take.
MUXED = {"format_id": "18", "url": "https://example.invalid/18", "ext": "mp4", "acodec": "mp4a.40.2", "vcodec": "avc1.42001E"}
AUDIO = {"format_id": "251", "url": "https://example.invalid/251", "ext": "webm", "acodec": "opus", "vcodec": "none"}


def youtube(*, gated: bool, formats: list[dict[str, str]]) -> Any:
    """yt-dlp's YouTube extractor, answering as it does for a visitor: a warning, said once per video, when YouTube asks for an age check."""

    def real_extract(self: Any, url: str) -> dict[str, Any]:
        if gated:
            self.report_warning(
                "This video is age-restricted; some (or all) formats may be missing without authentication.",
                VIDEO,
                only_once=True,
            )
        return {"id": VIDEO, "title": "Invented", "age_limit": 18 if gated else 0, "formats": [dict(f) for f in formats]}

    return mock.patch("yt_dlp.extractor.youtube.YoutubeIE._real_extract", real_extract)


@pytest.mark.parametrize("formats", [[MUXED], [MUXED, AUDIO]], ids=["no audio stream", "an audio stream"])
def test_a_gated_video_needs_an_age_check_every_time_it_is_looked_up(tmp_path: Path, formats: list[dict[str, str]]) -> None:
    extractor = InProcessExtractor()
    with youtube(gated=True, formats=formats):
        for _ in range(3):
            with pytest.raises(DownloadError) as caught:
                extractor.extract(VIDEO, tmp_path / "info.json")
            assert caught.value.code == "age_restricted"


def test_a_video_with_no_gate_is_looked_up_as_before(tmp_path: Path) -> None:
    with youtube(gated=False, formats=[MUXED, AUDIO]):
        InProcessExtractor().extract(VIDEO, tmp_path / "info.json")
    found = json.loads((tmp_path / "info.json").read_text(encoding="utf-8"))
    assert found["format_id"] == "251" and found["url"] == AUDIO["url"] and found["webpage_url"]


def test_the_javascript_engine_and_its_scripts_are_installed_and_fit_this_yt_dlp() -> None:
    import yt_dlp_ejs
    from yt_dlp.extractor.youtube.jsc._builtin import vendor
    from yt_dlp.utils._jsruntime import DenoJsRuntime

    engine = DenoJsRuntime().info
    assert engine is not None and engine.supported, engine
    assert yt_dlp_ejs.version.split(".")[:2] == vendor.VERSION.split(".")[:2]


def test_yt_dlp_may_fetch_matching_scripts_after_the_server_updated_it() -> None:
    """The server replaces yt-dlp by itself (ADR-R39), and each yt-dlp takes one version of the scripts; yt-dlp checks them against its own hashes."""
    used = InProcessExtractor()._extractor(None)
    ydl = used[0] if isinstance(used, tuple) else used
    assert "ejs:github" in ydl.params["remote_components"]
