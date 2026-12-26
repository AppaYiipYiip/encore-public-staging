"""The add-on `lyrics` (docs/35 section 2)."""

from __future__ import annotations

from .model import OFF, RUNS, AddOn, Card, switch  # noqa: F401

ADDON = AddOn(
    id="lyrics",
    title="Lyrics",
    summary="Words that follow the song, asked of one outside source once for everybody.",
    states=(RUNS, OFF),
    default=RUNS,
    running=switch("lyrics"),
    setting="lyrics",
    feature="lyrics",
    card=Card(
        name="Lyrics from the internet",
        line="Words that follow the song. A song's own lyrics always show.",
        icon="lyrics",
        page=1,
        order=5,
    ),
)
