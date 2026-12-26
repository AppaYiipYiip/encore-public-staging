"""The add-ons as an operation: list them, change one's state (docs/35). The answer is counts, states and sentences: never a key, a password or a path."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from .. import host_status
from ..addons import ADDONS, OFF, RETIRED, RUNS, YOURS, AddOn, by_id
from ..config import clean_url
from ..db import Database
from ..errors import ApiError
from ..host_settings import HostSettings, addon_key

AWAY_ADDRESS = "away.address"
BACKUP_PLACE = "backups.path"
BACKUP_PLACE_FILE = "backup-place"

#: What the server is doing now, for an add-on: the route knows it from the settings it runs with, the command from what the server recorded when it started.
Running = Callable[[AddOn], str]


def describe(addon: AddOn, running_of: Running, chosen: dict[str, str]) -> dict[str, Any]:
    running = running_of(addon)
    stored = chosen.get(addon.id)
    if addon.live:
        running = stored if stored in addon.states else addon.default
    state = stored if stored in addon.states else running
    return {
        "id": addon.id,
        "title": addon.title,
        "summary": addon.summary,
        "state": state,
        "running": running,
        # a choice that is stored but not yet what the server is doing: it takes effect when the server next starts
        "restartNeeded": _restart_needed(addon, state, running),
        "states": list(addon.states),
        "default": addon.default,
        "planned": addon.planned,
        "hostManaged": addon.host_managed,
        "needs": list(addon.needs),
        "riskText": addon.risk_text,
        "riskTextVersion": addon.risk_text_version if addon.risk_text else None,
        "card": _card(addon),
        "cannot": addon.cannot() if addon.cannot else None,
    }


def _restart_needed(addon: AddOn, state: object, running: str) -> bool:
    if addon.planned or state == running:
        return False
    if addon.host_managed:
        return state == YOURS or running == YOURS
    return True


def _card(addon: AddOn) -> dict[str, Any] | None:
    card = addon.card
    if card is None or addon.planned:
        return None
    return {
        "name": card.name,
        "line": card.line,
        "icon": card.icon,
        "page": card.page,
        "order": card.order,
        "folded": card.folded,
    }


def list_addons(db: Database, running_of: Running, data_dir: Path | None = None) -> list[dict[str, Any]]:
    settings = HostSettings(db)
    chosen = settings.addon_states()
    found = [describe(a, running_of, chosen) for a in ADDONS]
    for item in found:
        if chosen.get(item["id"]) == YOURS and item["running"] != OFF:
            item["running"] = YOURS
            item["restartNeeded"] = item["state"] != YOURS
        if item["riskText"]:
            # one that is on without this yes (from before it was asked for, or from `.env`) shows its warning where it is chosen
            item["riskAccepted"] = settings.accepted_version(item["id"]) == item["riskTextVersion"]
    if data_dir is not None:
        _say_what_the_computer_says(found, data_dir)
    return found


def _say_what_the_computer_says(found: list[dict[str, Any]], data_dir: Path) -> None:
    """The nightly backup is switched on the computer, out of this server's sight: what the computer last wrote is the only truth. None: it has not said."""
    status = host_status.read(data_dir)
    nightly = status.nightly_backup if status is not None else None
    for item in found:
        if item["id"] == "backups":
            if item["state"] == YOURS:
                item["running"] = YOURS
                item["restartNeeded"] = False
                continue
            item["state"] = item["running"] = None if nightly is None else (RUNS if nightly else OFF)


def _working(addon: AddOn, states: Mapping[str, str]) -> bool:
    """On, and nothing it needs is off: what the server would really be doing."""
    return states[addon.id] != OFF and all(states[need] != OFF for need in addon.needs)


def _started_unasked(
    before: Mapping[str, str], after: Mapping[str, str], settings: HostSettings, versions: Mapping[str, object]
) -> list[AddOn]:
    """Add-ons with a warning that [after] would set working, not working [before], and whose present words nobody accepted: switching on what they need is not a
    yes to them."""
    return [
        a
        for a in ADDONS
        if a.risk_text
        and a.needs
        and _working(a, after)
        and not _working(a, before)
        and versions.get(a.id) != a.risk_text_version
        and settings.accepted_version(a.id) != a.risk_text_version
    ]


def choose(
    db: Database,
    running_of: Running,
    states: Mapping[str, object],
    *,
    by: str,
    risk_text_versions: Mapping[str, object] | None = None,
) -> list[AddOn]:
    """Several switches at once (the cards): the final combination is checked, then all of it is stored or none. What needs an add-on that this request switches off is
    switched off with it; nothing else that was not asked for is touched, except that an add-on with a warning never starts working just because what it needs was
    switched on (it is stored off, and returned). Only the add-ons the server reads when it starts are chosen here: a live one and a host-managed one have their own
    doors."""
    versions = risk_text_versions or {}
    states = {k: v for k, v in states.items() if k not in RETIRED}  # an old page or installer naming one is not a refusal
    chosen = HostSettings(db).addon_states()
    final = {a.id: describe(a, running_of, chosen)["state"] for a in ADDONS}
    for addon_id, state in states.items():
        addon = by_id(addon_id)
        if addon is None:
            raise ApiError("not_found", "There is no such add-on.")
        if addon.setting is None or addon.planned or addon.host_managed:
            raise ApiError("conflict", f"{addon.title} is not switched here.")
        if not isinstance(state, str) or state not in addon.states:
            raise ApiError("validation", f"{addon.title} can be: {', '.join(addon.states)}.")
        why_not = addon.cannot() if addon.cannot and state != OFF else None
        if why_not:
            raise ApiError("conflict", why_not)
    before = dict(final)
    final.update({k: str(v) for k, v in states.items()})
    changes = {k: str(v) for k, v in states.items()}
    # only what this request switches off takes others with it: what `.env` already had off is not the Host's choice, and must not become one
    gone = {k for k, v in changes.items() if v == OFF and before[k] != OFF}
    moved = True
    while moved:
        moved = False
        for addon in ADDONS:
            if final[addon.id] != OFF and gone.intersection(addon.needs):
                final[addon.id] = changes[addon.id] = OFF
                gone.add(addon.id)
                moved = True
    for addon_id, state in states.items():
        addon = by_id(addon_id)
        assert addon is not None
        off = [need for need in addon.needs if final[need] == OFF]
        if state != OFF and before[addon_id] == OFF and off:
            needed = by_id(off[0])
            raise ApiError(
                "conflict",
                f"Turn on “{needed.title if needed else off[0]}” first: {addon.title} needs it.",
                details={"needs": off[0]},
            )
    settings = HostSettings(db)
    held = _started_unasked(before, final, settings, versions)
    for addon in held:
        if states.get(addon.id, OFF) != OFF:
            raise _read_first(addon)
        final[addon.id] = changes[addon.id] = OFF
    for addon_id, state in changes.items():
        addon = by_id(addon_id)
        assert addon is not None
        if state != OFF and before[addon_id] == OFF and addon.risk_text and versions.get(addon_id) != addon.risk_text_version:
            raise _read_first(addon)
    for addon_id, version in versions.items():  # also the yes for one that was on already
        addon = by_id(addon_id)
        if addon is not None and addon.risk_text and version == addon.risk_text_version and final[addon_id] != OFF:
            settings.accept(addon_id, addon.risk_text_version, by)
    if changes:
        settings.put_many({addon_key(k): v for k, v in changes.items()}, by)
    return held


def _read_first(addon: AddOn) -> ApiError:
    return ApiError(
        "validation",
        f"Read the warning for “{addon.title}” before switching it on.",
        details={"riskText": addon.risk_text, "riskTextVersion": addon.risk_text_version, "addon": addon.id},
    )


_SYSTEM_BACKUP_PREFIXES = (
    "/etc",
    "/usr",
    "/bin",
    "/sbin",
    "/lib",
    "/lib64",
    "/boot",
    "/dev",
    "/proc",
    "/sys",
    "/run",
    "/root",
    "/var",
    "/opt/encore",
)


def _under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")


def _clean_backup_place(value: object, *, forbidden: tuple[str, ...] = ()) -> str:
    if not isinstance(value, str):
        raise ApiError("validation", "Enter the folder where the backups should go.")
    path = value.strip()
    if not path.startswith("/") or path == "/" or ".." in path.split("/") or "\n" in path or "\r" in path:
        raise ApiError("validation", "Enter a folder on this computer, starting with /.")
    path = path.rstrip("/") or path
    for root in (*_SYSTEM_BACKUP_PREFIXES, *forbidden):
        cleaned = root.rstrip("/")
        if cleaned and _under(path, cleaned):
            raise ApiError("validation", "That folder cannot hold Encore backups.")
    return path


def set_state(
    db: Database,
    running_of: Running,
    addon_id: str,
    state: object,
    *,
    by: str,
    risk_text_version: object = None,
    address: object = None,
    path: object = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Stores the Host's choice for one add-on. Refuses, in a sentence, what cannot be: an add-on that does not exist, one that is not built yet, one only the computer can
    change today, a state it does not have, one whose need is off, and a switch-on whose risk text the Host has not been shown in its present words."""
    addon = by_id(addon_id)
    if addon is None:
        raise ApiError("not_found", "There is no such add-on.")
    if addon.planned:
        raise ApiError("conflict", f"{addon.title} is not built yet ({addon.planned}).")
    if addon.host_managed and state != YOURS:
        raise ApiError("conflict", addon.host_managed)
    if not isinstance(state, str) or state not in addon.states:
        raise ApiError("validation", f"{addon.title} can be: {', '.join(addon.states)}.")
    settings = HostSettings(db)
    if addon.host_managed and state == YOURS:
        if addon.id == "away":
            cleaned = clean_url(address) if isinstance(address, str) else ""
            if not cleaned:
                raise ApiError("validation", "Enter the address phones should use away from home, such as https://music.example.")
            settings.put(AWAY_ADDRESS, cleaned, by)
        elif addon.id == "backups":
            forbidden = tuple(str(p) for p in (data_dir,) if p is not None)
            place = _clean_backup_place(path, forbidden=forbidden)
            settings.put(BACKUP_PLACE, place, by)
            if data_dir is not None:
                data_dir.mkdir(parents=True, exist_ok=True)
                (data_dir / BACKUP_PLACE_FILE).write_text(place + "\n", encoding="utf-8")
        else:
            raise ApiError("conflict", addon.host_managed)
    chosen = HostSettings(db).addon_states()
    describe_before = describe(addon, running_of, chosen)
    if state == OFF:
        # what needs this one must not be left running without it
        for other in ADDONS:
            if addon.id in other.needs and describe(other, running_of, chosen)["state"] != OFF:
                raise ApiError(
                    "conflict", f"Turn off “{other.title}” first: it needs {addon.title}.", details={"neededBy": other.id}
                )
    if state != OFF:
        unready = addon.ready(db, state) if addon.ready else None
        if unready:
            raise ApiError("conflict", unready)
        for need in addon.needs:
            needed = by_id(need)
            if needed is not None and describe(needed, running_of, chosen)["state"] == OFF:
                raise ApiError("conflict", f"Turn on “{needed.title}” first: {addon.title} needs it.", details={"needs": need})
        # The risk is shown before it is switched on, in the words of this version; a change of the words asks again (docs/35 rule 1).
        asked_again = addon.needs_acceptance and settings.accepted_version(addon.id) != addon.risk_text_version
        if (
            addon.risk_text
            and (describe_before["state"] != state or asked_again)
            and risk_text_version != addon.risk_text_version
        ):
            raise ApiError(
                "validation",
                "Read the warning for this one before switching it on.",
                details={"riskText": addon.risk_text, "riskTextVersion": addon.risk_text_version},
            )
        if addon.risk_text and risk_text_version == addon.risk_text_version:
            settings.accept(addon.id, addon.risk_text_version, by)
    now = {a.id: describe(a, running_of, chosen)["state"] for a in ADDONS}
    for held in _started_unasked(now, {**now, addon.id: state}, settings, {}):
        if held.id != addon.id:
            settings.put(addon_key(held.id), OFF, by)
    if state == OFF and describe_before["state"] != OFF:
        settings.put(f"last.{addon.id}", str(describe_before["state"]), by)  # which one "on" goes back to
    settings.put(addon_key(addon.id), state, by)
    chosen[addon.id] = state
    return describe(addon, running_of, chosen)


__all__ = ["RUNS", "choose", "describe", "list_addons", "set_state"]
