"""The add-ons of the server, in the order the pages list them (docs/35: one model, one manifest per add-on; the wizard, the admin pages, the `encore addon` command and the docs check read this list)."""

from __future__ import annotations

from dataclasses import replace

from . import (
    album_pass,
    auto_update,
    away,
    backups,
    federation,
    lossless,
    lyrics,
    music_server,
    music_web_page,
    recommendations,
    youtube,
)
from .model import OFF, RUNS, STATES, YOURS, AddOn, Card

ADDONS: tuple[AddOn, ...] = (
    youtube.ADDON,
    album_pass.ADDON,
    music_server.ADDON,
    music_web_page.ADDON,
    # its card is written here; the page offers it only where the add-on lets Encore run Soulseek itself (`runs`)
    replace(
        lossless.ADDON,
        card=Card(
            name="Songs from Soulseek",
            line="Lossless copies of songs, from a network of people sharing files.",
            icon="share",
            page=1,
            order=2,
        ),
    ),
    away.ADDON,
    backups.ADDON,
    federation.ADDON,
    auto_update.ADDON,
    lyrics.ADDON,
    recommendations.ADDON,
)


#: Ids that were add-ons once and are always on now: a stored choice for one is ignored, and naming one does nothing (old installers, old commands).
RETIRED = frozenset({"catalogue"})


def by_id(addon_id: str) -> AddOn | None:
    return next((a for a in ADDONS if a.id == addon_id), None)


__all__ = ["ADDONS", "OFF", "RETIRED", "RUNS", "STATES", "YOURS", "AddOn", "Card", "by_id"]
