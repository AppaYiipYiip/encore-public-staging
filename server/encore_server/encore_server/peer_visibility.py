"""The privacy-preserving answer to "can Encore see a visitor?" (P3-34).

This module deals only in the three classes stored for a signed-in device. It never receives, compares, or returns a visitor address, so Home and ``encore status`` cannot accidentally start
tracking where a person's phone was.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

PeerState = Literal["hidden", "other", "too-early"]

#: The diagnosis is about how devices reach the server these days, not every device record that has ever existed (a changed network must wash out of it). A week, not minutes:
#: a device writes this at most once a minute and only while it is used, so a short window would answer "too early" whenever two people are not listening at the same moment.
RECENT_OBSERVATION_MS = 7 * 24 * 60 * 60 * 1000


@dataclass(frozen=True)
class PeerVisibility:
    """The one conclusion both the Home page and terminal command show."""

    state: PeerState
    words: str
    detail: str

    @property
    def sentence(self) -> str:
        return f"{self.words}. {self.detail}"


def summarize(classes: Iterable[str | None]) -> PeerVisibility:
    """Summarise recent classes for active signed-in device records.

    Callers include only rows observed within [RECENT_OBSERVATION_MS]. Two records are needed because one browser cannot establish whether the container path is hiding everybody. ``own``
    dominates: a single direct device does not erase positive evidence that a bridge has collapsed other visitors. The records may still be from one physical device or source, so the words say
    no more than the data proves.
    """
    found = list(classes)
    own = sum(item == "own" for item in found)
    other = sum(item == "other" for item in found)
    unknown = sum(item == "unknown" for item in found)
    if own >= 2:
        return PeerVisibility(
            "hidden",
            "Recent sign-ins may be hidden behind this computer",
            "At least two recent signed-in device records reached Encore through its own address. Those records may come from the same device. The music-server page stays shut, but a guesser may look the same as your family.",
        )
    if other >= 2 and own < 2:
        return PeerVisibility(
            "other",
            "Recent sign-ins are seen apart from this computer",
            "At least two recent signed-in device records reached Encore from sources other than its own addresses. Those records may have the same source. Encore does not keep those source addresses.",
        )
    if unknown:
        detail = "Encore could not safely classify this network yet. Connect two signed-in devices, then open Home again."
    else:
        detail = "Connect two signed-in devices, then open Home again."
    return PeerVisibility("too-early", "Too early to tell", detail)
