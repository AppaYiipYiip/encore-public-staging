"""The add-on `lossless` (docs/35 section 2). Its "Yours" state is built (P4-04): the Host's own slskd. Encore running slskd itself is not built yet."""

from __future__ import annotations

from ..db import Database
from .model import OFF, YOURS, AddOn


def _ready(db: Database) -> str | None:
    """It can only be switched on once slskd's address and key are saved."""
    from ..host_settings import HostSettings

    settings = HostSettings(db)
    if settings.get("lossless.address") and settings.get("lossless.key"):
        return None
    return "Connect your slskd first: enter its address and key."


ADDON = AddOn(
    id="lossless",
    title="Higher-quality songs",
    summary="Gets a lossless copy of a song you pick, using your own slskd. This asks the Soulseek network.",
    states=(YOURS, OFF),
    default=OFF,
    running=lambda settings: OFF,
    live=True,
    ready=_ready,
    risk_text="This asks the Soulseek network for lossless copies of songs people play. It shares files with other people there, and the people you download from can see this server's internet address. In some countries downloading or sharing music you do not own is against the law. You are responsible for using it lawfully where you live. Turn it on only if you are sure it is allowed where you live.",
)
