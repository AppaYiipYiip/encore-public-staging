"""The add-on `youtube` (docs/35 section 2)."""

from __future__ import annotations

import importlib.util

from .model import OFF, RUNS, YOURS, AddOn, Card, switch  # noqa: F401


def _cannot() -> str | None:
    if importlib.util.find_spec("yt_dlp") is None or importlib.util.find_spec("ytmusicapi") is None:
        return "This server was installed without the parts that fetch from YouTube. Its image from the installer has them."
    return None


ADDON = AddOn(
    cannot=_cannot,
    id="youtube",
    title="Songs you don't have",
    summary="Plays songs from YouTube and keeps them here if somebody saves them. No YouTube account is needed.",
    states=(RUNS, OFF),
    default=RUNS,
    running=switch("youtube"),
    setting="youtube",
    card=Card(
        name="Songs from YouTube",
        line="Plays songs you don't have, and keeps the ones somebody saves.",
        icon="play",
        page=1,
        order=1,
    ),
)
