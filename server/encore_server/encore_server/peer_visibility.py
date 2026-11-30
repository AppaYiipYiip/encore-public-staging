"""The privacy-preserving answer to "can Encore see a visitor?" (P3-34).

This module deals only in the three classes stored for a signed-in device. It never receives, compares, or returns a visitor address, so Home and ``encore status`` cannot accidentally start
tracking where a person's phone was.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

PeerState = Literal["hidden", "other", "too-early"]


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
    """Summarise the latest class for each active signed-in device.

    Two devices are needed because one browser cannot establish whether the container path is hiding everybody. ``own`` dominates: a single direct device does not erase positive evidence that a
    bridge has collapsed other visitors. Two ``other`` rows say only what the data proves: their sources were not this server's own addresses, never that the sources were different.
    """
    found = list(classes)
    own = sum(item == "own" for item in found)
    other = sum(item == "other" for item in found)
    unknown = sum(item == "unknown" for item in found)
    if own >= 2:
        return PeerVisibility(
            "hidden",
            "Visitors are hidden behind this computer",
            "Two signed-in devices reached Encore through its own address. The music-server page stays shut, but a guesser may look the same as your family.",
        )
    if other >= 2 and own < 2:
        return PeerVisibility(
            "other",
            "Visitors are seen apart from this computer",
            "Two signed-in devices reached Encore from sources other than its own addresses. Encore does not keep those source addresses.",
        )
    if unknown:
        detail = "Encore could not safely classify this network yet. Connect two signed-in devices, then open Home again."
    else:
        detail = "Connect two signed-in devices, then open Home again."
    return PeerVisibility("too-early", "Too early to tell", detail)
