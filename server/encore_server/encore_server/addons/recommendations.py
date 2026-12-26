"""The add-on `recommendations` (docs/35 section 2)."""

from __future__ import annotations

from .model import OFF, RUNS, YOURS, AddOn, Card, switch  # noqa: F401

ADDON = AddOn(
    id="recommendations",
    title="Suggestions",
    summary="Made for you: mixes and shelves from each person's own plays and likes. And song radio: play on with songs like any song.",
    states=(RUNS, OFF),
    default=RUNS,
    running=switch("recommendations"),
    setting="recommendations",
    feature="radio",
    card=Card(
        name="Suggestions",
        line="Mixes from each person's listening. Radio also needs Pictures and search.",
        icon="sparkle",
        page=2,
        order=3,
    ),
)
