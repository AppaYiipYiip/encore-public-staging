"""The add-on `recommendations` (docs/35 section 2)."""

from __future__ import annotations

from .model import OFF, RUNS, YOURS, AddOn, Card, switch  # noqa: F401

ADDON = AddOn(
    id="recommendations",
    title="Suggestions",
    summary="Song radio: from any song, play on with songs like it. Made for you and Smart Shuffle come later.",
    states=(RUNS, OFF),
    default=RUNS,
    running=switch("recommendations"),
    needs=("catalogue",),
    setting="recommendations",
    feature="radio",
    card=Card(name='Suggestions', line='Start a radio from any song.', icon='sparkle', page=2, order=3),
)
