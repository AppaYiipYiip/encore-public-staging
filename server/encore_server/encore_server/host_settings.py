"""The Host's own choices (docs/35 section 4): typed, allow-listed by the add-on manifest, in the `host_setting` table.

Order of truth: the Host's stored choice, else the environment variable, else the manifest's default. A choice is stored the moment it is made and **takes effect when
the server next starts** (`overlay`): nothing in the server reads these settings twice, and a setting that did would have to be changed in every place that reads it.
The table is not `setting` (the server's internal state: its identity private key and the key that signs song addresses); no route reads or writes that one.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from .addons import ADDONS, OFF, RUNS, by_id
from .config import Settings
from .db import Database
from .ids import now_ms

KEY_PREFIX = "addon."
BOOT_PREFIX = "boot."
ACCEPTED_PREFIX = "accepted."


def addon_key(addon_id: str) -> str:
    return f"{KEY_PREFIX}{addon_id}"


class HostSettings:
    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, key: str) -> str | None:
        with self._db.read() as conn:
            row = conn.execute("SELECT value FROM host_setting WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row is not None else None

    def get_many(self, *keys: str) -> dict[str, str]:
        """Several choices as they stand at one moment (two that belong together, such as an address and its key)."""
        marks = ",".join("?" for _ in keys)
        with self._db.read() as conn:
            rows = conn.execute(f"SELECT key, value FROM host_setting WHERE key IN ({marks})", keys).fetchall()  # noqa: S608 - only placeholders
        return {str(r["key"]): str(r["value"]) for r in rows}

    def put(self, key: str, value: str, by: str) -> None:
        self.put_many({key: value}, by)

    def put_many(self, values: dict[str, str], by: str) -> None:
        """All of [values] in one transaction: all of them are stored or none."""
        with self._db.tx() as conn:
            for key, value in values.items():
                conn.execute(
                    "INSERT INTO host_setting (key, value, updated_at, updated_by) VALUES (?, ?, ?, ?)"
                    " ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at, updated_by = excluded.updated_by",
                    (key, value, now_ms(), by),
                )

    def accept(self, addon_id: str, version: int, by: str) -> None:
        """The Host's yes to the risk text of an add-on: who, when and which version, under `accepted.<id>`."""
        self.put(f"{ACCEPTED_PREFIX}{addon_id}", json.dumps({"by": by, "at": now_ms(), "version": version}), by)

    def accepted_version(self, addon_id: str) -> int | None:
        stored = self.get(f"{ACCEPTED_PREFIX}{addon_id}")
        if stored is None:
            return None
        try:
            return int(json.loads(stored)["version"])
        except (ValueError, TypeError, KeyError):
            return None

    def record_boot(self, settings: Settings) -> None:
        """What the server is doing, written when it starts (`boot.<id>`): the `encore addon` command is another process and cannot see it, and \"stored, not yet running\" is
        the difference between a choice and this."""
        chosen = self.addon_states()
        with self._db.tx() as conn:
            for addon in ADDONS:
                running = addon.running(settings)
                if chosen.get(addon.id) == "yours" and running != "off":
                    running = "yours"
                conn.execute(
                    "INSERT INTO host_setting (key, value, updated_at, updated_by) VALUES (?, ?, ?, 'server')"
                    " ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                    (f"{BOOT_PREFIX}{addon.id}", running, now_ms()),
                )

    def boot_states(self) -> dict[str, str]:
        with self._db.read() as conn:
            rows = conn.execute("SELECT key, value FROM host_setting WHERE key LIKE ?", (f"{BOOT_PREFIX}%",)).fetchall()
        return {str(r["key"])[len(BOOT_PREFIX) :]: str(r["value"]) for r in rows}

    def addon_states(self) -> dict[str, str]:
        """The stored state of every add-on the Host has chosen for (an add-on never chosen for is not in the answer)."""
        with self._db.read() as conn:
            rows = conn.execute("SELECT key, value FROM host_setting WHERE key LIKE ?", (f"{KEY_PREFIX}%",)).fetchall()
        return {str(r["key"])[len(KEY_PREFIX) :]: str(r["value"]) for r in rows}


def _hold_real_albums(settings: Settings, db: Database) -> None:
    """The catalogue was a switch once. Where it was off, Real albums did nothing; now that the catalogue is always on, it would start writing album names into the
    person's files although nobody accepted its warning. So it is stored off, once, unless a choice or a yes is there already."""
    store = HostSettings(db)
    stored = store.addon_states()
    before = stored.get("catalogue")
    was_off = before == OFF if before in (OFF, RUNS) else settings.catalogue_was_off
    album_pass = by_id("album-pass")
    assert album_pass is not None
    if was_off and "album-pass" not in stored and store.accepted_version("album-pass") != album_pass.risk_text_version:
        store.put(addon_key("album-pass"), OFF, "server")


def overlay(settings: Settings, db: Database) -> Settings:
    """The settings the server runs with: the environment's, with the Host's stored choices put over the add-ons that are built and that the server reads at start."""
    _hold_real_albums(settings, db)
    store = HostSettings(db)
    chosen = store.addon_states()
    changes: dict[str, Any] = {}
    for addon in ADDONS:
        if addon.setting is None or addon.planned or addon.host_managed:
            continue
        state = chosen.get(addon.id)
        if state in addon.states:
            changes[addon.setting] = state == RUNS
    if chosen.get("away") == "yours":
        address = store.get("away.address")
        if address:
            changes["away_url"] = address
    return replace(settings, **changes) if changes else settings
