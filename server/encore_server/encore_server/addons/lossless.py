"""The add-on `lossless` (docs/35 section 2): lossless copies from the Soulseek network, through slskd. "Runs" is Encore's own slskd, "Yours" is the Host's."""

from __future__ import annotations

from ..db import Database
from .model import OFF, RUNS, YOURS, AddOn

#: The button the Host presses (and the words the `encore` command asks them to type) under [RISK_TEXT]. It is the Host taking the responsibility on.
ACCEPT_LABEL = "I have read this and I take responsibility"

#: Plain short lines, one thought each. A change of words raises [RISK_VERSION], and everybody is asked again before anything more is asked of Soulseek.
RISK_TEXT = "\n".join(
    (
        "Soulseek is a network where people copy files from each other.",
        "You must be 18 or older.",
        "Other people there can see this server's internet address.",
        "Downloading or sharing music you have no right to can be against the law where you live.",
        "Soulseek does not allow robots. Encore searches for you, so your account could be blocked.",
        "You choose what you share: nothing, or music that other people can then copy. With your own slskd, it is what that program is set to share.",
        "You alone are responsible for what you download and share.",
    )
)
RISK_VERSION = 2


def _ready(db: Database, state: str) -> str | None:
    """ "Runs" needs an account saved for Encore's slskd; "Yours" needs the address and key of the Host's."""
    from ..host_settings import HostSettings

    settings = HostSettings(db)
    if state == RUNS:
        if settings.get("lossless.run.name") and settings.get("lossless.run.password"):
            return None
        return "Set it up first, on the Higher quality page."
    if settings.get("lossless.address") and settings.get("lossless.key"):
        return None
    return "Connect your slskd first: enter its address and key."


ADDON = AddOn(
    id="lossless",
    title="Higher-quality songs",
    summary="Gets a lossless copy of a song you pick from the Soulseek network. Encore can run the program for that itself, or use your own slskd.",
    states=(RUNS, YOURS, OFF),
    default=OFF,
    running=lambda settings: OFF,
    live=True,
    ready=_ready,
    risk_text=RISK_TEXT,
    risk_text_version=RISK_VERSION,
    needs_acceptance=True,
)
