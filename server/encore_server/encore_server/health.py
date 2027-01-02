"""The Home page's answer (W-02, docs/15 section 4): one plain row per part, "needs you" first, in words, with counts only and never a title or what anybody plays (docs/21).

This module only turns facts into words; the route collects the facts. A fact the server cannot know is said so ("none reported yet"): nothing here ever
shows an invented "all good". An amber row that needs somebody comes first and counts in the sentence at the top; a row that only informs, or resting that comes back by
itself, never does.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .host_status import HostStatus
from .peer_visibility import PeerVisibility

DAY_MS = 24 * 3600 * 1000
#: A song takes about this much room (a 4-minute song at the quality the server keeps), for the plain "room for about N songs".
SONG_BYTES = 5_500_000
#: The key of the away address is a warning this many days before it ends (docs/22 section 5).
KEY_WARNING_DAYS = 14
#: A backup is nightly: three days without one is a missed week-end, and says so.
BACKUP_WARNING_DAYS = 3


@dataclass(frozen=True)
class Facts:
    now: int
    #: True: the music server answered; False: it did not; None: it is not configured
    music_answers: bool | None
    #: `off | ok | resting` and when the rest ends (milliseconds), from the source itself
    youtube_state: str
    youtube_resumes_at: int | None
    tools_degraded: bool
    away_url: str
    #: None: the folders could not be measured
    free_bytes: int | None
    floor_bytes: int
    version: str
    people: int
    devices: int
    last_sign_in: int | None
    plays_today: int
    imports_today: int
    host: HostStatus | None
    #: the name of the Host's time zone (`Settings.time_zone`) whose midnight starts "today"
    clock_zone: str = "UTC"
    #: The size of the disk `free_bytes` was measured on, so that Home can say what is used. None: not known.
    total_bytes: int | None = None
    #: Files the library link kept although the music server did not list them in its last pass (P3-33): a music folder that looks empty or partly missing (a disk or share that is not mounted).
    #: `library_listed` is how many the same pass did find.
    library_held_back: int = 0
    library_listed: int = 0
    #: The person's own music server (P3-11): its address and account, and `ok`, `password-changed` or `unreachable`. Empty: the installed one.
    own_server: str = ""
    own_server_account: str = ""
    own_server_health: str = ""
    #: The helper the admin pages ask for a backup or the away address: `ready`, `missing` (not installed: not a failure, the row says how to get it) or `cannot-open` (it is there and this
    #: server may not open it: the Host must act).
    helper: str = "missing"
    #: What the latest request from each active signed-in device proved about the way this server saw it (P3-34). Never an address.
    peer_visibility: PeerVisibility | None = None
    #: The Host's storage limit (P3-13): `ok`, `nearly` or `full`.
    storage: str = "ok"


def _row(row_id: str, title: str, state: str, words: str, detail: str = "", **more: Any) -> dict[str, Any]:
    return {"id": row_id, "title": title, "state": state, "words": words, "detail": detail, **more}


def _need(need_id: str, words: str, detail: str, page: str | None = None, **more: Any) -> dict[str, Any]:
    return {"id": need_id, "words": words, "detail": detail, "page": page, **more}


def _gb(n: int) -> str:
    gb = n / 1_000_000_000
    return f"{gb:,.0f} GB" if gb >= 10 else f"{gb:,.1f} GB"


def _disk_size(n: int) -> str:
    return f"{n / 1_000_000_000_000:,.1f} TB" if n >= 1_000_000_000_000 else _gb(n)


def _size(n: int) -> str:
    return f"{n / 1_000_000:,.0f} MB" if n >= 1_000_000 else f"{max(1, n // 1000):,} KB"


def _plural(n: int, one: str, many: str) -> str:
    return f"{n:,} {one if n == 1 else many}"


def build(f: Facts) -> dict[str, Any]:
    needs: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    host = f.host
    told = host is not None
    # A status the computer has not rewritten for a while is STILL USED: when the last backup was made and when the key ends are absolute times, so an old file can only
    # make a warning come early, never late. Hiding them behind "none reported yet" would turn a failing backup into "Everything is working." It says how old it is.
    quiet = ""
    if host is not None and not host.fresh(f.now):
        quiet = f" The computer last reported {_plural(max(1, int((f.now - host.written_at) // DAY_MS)), 'day', 'days')} ago."

    # -- the music server
    if f.own_server:
        where = f"Your own, at {f.own_server}, account {f.own_server_account}."
        if f.own_server_health == "ok":
            rows.append(_row("music-server", "Music library", "ok", "Working", where))
        elif f.own_server_health == "password-changed":
            rows.append(_row("music-server", "Music library", "down", "Password changed", where))
            needs.append(
                _need(
                    "music-server",
                    f"The password of {f.own_server_account} on your music server has changed.",
                    "On the computer that runs Encore, run: sudo encore music-server password",
                )
            )
        else:
            rows.append(_row("music-server", "Music library", "down", "Not answering", where))
            needs.append(
                _need(
                    "music-server",
                    "Your own music server is not answering.",
                    "Check that it is running and that this computer can reach it.",
                )
            )
    elif f.music_answers is False:
        rows.append(_row("music-server", "Music library", "down", "Not answering", "It usually comes back by itself."))
        needs.append(
            _need(
                "music-server",
                "Your music library is not answering.",
                "It usually comes back by itself. If it does not, restart the computer that runs Encore.",
            )
        )
    elif f.music_answers is True:
        rows.append(_row("music-server", "Music library", "ok", "Working"))
    else:
        rows.append(_row("music-server", "Music library", "unknown", "Not set up", "Encore has no music library to read."))

    # -- the music folder (P3-33)
    if f.library_held_back > 0:
        rows.append(
            _row(
                "library",
                "Music folder",
                "warn",
                "Looks empty or partly missing",
                f"{_plural(f.library_listed, 'song', 'songs')} found, {f.library_held_back:,} missing. Nothing was removed.",
            )
        )
        needs.append(
            _need(
                "library",
                "The music folder looks empty or partly missing.",
                "Is the disk or folder with your music plugged in and switched on? Nothing was removed, and when the music is back everything is as it was. A song that stays missing for a day, while the rest is there, is removed.",
            )
        )

    # -- the Host's storage limit (P3-13): not the disk, which has its own row
    if f.storage != "ok":
        words = "Encore's storage limit is reached." if f.storage == "full" else "Encore's storage limit is nearly reached."
        detail = (
            "No more songs are kept until you raise the limit. Nothing is removed, and music still plays."
            if f.storage == "full"
            else "When it is full, no more songs are kept until you raise the limit. Nothing is removed."
        )
        needs.append(_need("storage", words, detail, "storage"))

    # -- songs from YouTube
    if f.youtube_state == "off":
        rows.append(_row("youtube", "Songs from YouTube", "off", "Off", "Only the music you already have plays."))
    elif f.youtube_state == "resting":
        rows.append(
            _row(
                "youtube",
                "Songs from YouTube",
                "resting",
                "Resting",
                "YouTube asked this server to slow down. Songs you already have still play; the rest waits and starts again by itself.",
                restingUntil=f.youtube_resumes_at,
            )
        )
    else:
        rows.append(
            _row(
                "youtube",
                "Songs from YouTube",
                "ok" if not f.tools_degraded else "warn",
                "Working" if not f.tools_degraded else "Working, needs an update",
                "" if not f.tools_degraded else "The part that downloads songs could not update yet. It tries again by itself.",
            )
        )

    # -- away from home
    if not f.away_url:
        rows.append(
            _row(
                "away",
                "Away from home",
                "off",
                "Not set up",
                "Phones reach your music at home only.",
            )
        )
    else:
        days = None
        renewed = (quiet + " If you have made a new key since, this goes away at the next backup.") if quiet else ""
        if host is not None and host.away_key_expires_at is not None:
            days = (host.away_key_expires_at - f.now) // DAY_MS
        if days is not None and days < 0:
            rows.append(_row("away", "Away from home", "warn", "The key has expired", f.away_url, address=f.away_url))
            needs.append(
                _need(
                    "away-key",
                    "The away-from-home key has expired.",
                    "Phones outside your home stopped working. On the computer that runs Encore, sign in to Tailscale again."
                    + renewed,
                    "away",
                )
            )
        elif days is not None and days <= KEY_WARNING_DAYS:
            rows.append(
                _row(
                    "away",
                    "Away from home",
                    "warn",
                    f"The key expires in {_plural(int(days), 'day', 'days')}",
                    f.away_url,
                    address=f.away_url,
                )
            )
            needs.append(
                _need(
                    "away-key",
                    f"The away-from-home key expires in {_plural(int(days), 'day', 'days')}.",
                    "On the Tailscale website, open Machines and turn off key expiry for this computer. If you don't, phones outside your home stop working after that day."
                    + renewed,
                    "away",
                )
            )
        else:
            detail = (
                f.away_url + (f" · needs renewing in {_plural(int(days), 'day', 'days')}." if days is not None else "") + quiet
            )
            rows.append(_row("away", "Away from home", "ok", "On", detail, address=f.away_url))

    # -- the disk
    if f.free_bytes is None:
        rows.append(_row("disk", "Disk space", "unknown", "Not measured", "Encore could not read how much room is left."))
    else:
        low = f.free_bytes < f.floor_bytes
        room = (
            f"Encore stops saving songs below {_gb(f.floor_bytes)} free."
            if low
            else f"Room for about {f.free_bytes // SONG_BYTES:,} songs."
        )
        words, detail, sizes = f"{_disk_size(f.free_bytes)} free", room, {}
        if f.total_bytes is not None and f.total_bytes >= f.free_bytes:
            used = f.total_bytes - f.free_bytes
            words = f"{_disk_size(used)} of {_disk_size(f.total_bytes)} used"
            detail = f"{_disk_size(f.free_bytes)} free. {room}"
            sizes = {"used": used, "total": f.total_bytes}
        rows.append(_row("disk", "Disk space", "warn" if low else "ok", words, detail, **sizes))
        if low:
            needs.append(
                _need(
                    "disk",
                    "The disk is almost full.",
                    f"Encore stops saving songs when less than {_gb(f.floor_bytes)} is free. Free some space on the computer, or move the music.",
                )
            )

    # -- the last backup (a fact only the computer knows)
    backup = host.last_backup if host is not None else None
    if not told:
        rows.append(
            _row(
                "backup",
                "Last backup",
                "unknown",
                "None reported yet",
                "Encore normally makes one by itself every night. This server has not reported one yet.",
            )
        )
    elif backup is None:
        rows.append(_row("backup", "Last backup", "warn", "No backup yet", "One is normally made every night."))
        needs.append(
            _need(
                "backup",
                "There is no backup yet.",
                "A backup keeps your accounts, playlists and likes safe.",
                "backups",
            )
        )
    else:
        age_days = (f.now - backup.at) // DAY_MS
        locked = "Locked with your backup key." if backup.locked else "Not locked: anyone who gets the file can read it."
        detail = f"{_size(backup.bytes)}. {locked}{quiet}"
        if age_days >= BACKUP_WARNING_DAYS:
            rows.append(
                _row(
                    "backup",
                    "Last backup",
                    "warn",
                    f"{_plural(int(age_days), 'day', 'days')} ago",
                    detail,
                    at=backup.at,
                    locked=backup.locked,
                )
            )
            needs.append(
                _need(
                    "backup",
                    f"The last backup is {_plural(int(age_days), 'day', 'days')} old.",
                    "A backup should be made every night. Check that the computer was on at night.",
                    "backups",
                )
            )
        else:
            rows.append(_row("backup", "Last backup", "ok", "Made", detail, at=backup.at, locked=backup.locked))

    # -- the helper (what the Backups and Away pages need)
    if f.helper == "ready":
        rows.append(
            _row("helper", "Buttons on these pages", "ok", "Ready", "These pages can make a backup and switch the away address.")
        )
    elif f.helper == "cannot-open":
        rows.append(
            _row("helper", "Buttons on these pages", "warn", "Not working", "Backups and Away from home cannot do anything.")
        )
        needs.append(
            _need(
                "helper",
                "The buttons on these pages are not working.",
                "They are not allowed to reach the computer that runs Encore. Two commands on that computer put it right.",
                commands=["sudo encore helper install", "sudo encore restart"],
            )
        )
    else:
        rows.append(
            _row(
                "helper",
                "Buttons on these pages",
                "off",
                "Not installed",
                "These pages cannot make a backup or switch the away address yet.",
            )
        )

    # -- this program
    rows.append(_row("encore", "Encore", "ok", f"Version {f.version}"))
    if host is not None and host.update_undone_at is not None:
        undone = "The last update did not work and was undone."
        again = "Encore runs the version it had before. To try again, run this on the computer that runs it."
        rows.append(_row("update", "Last update", "warn", "Undone", undone, at=host.update_undone_at))
        needs.append(_need("update", undone, again, commands=["sudo encore update"]))

    # -- whether a container or proxy hides visitors (P3-34). Informative only: shutting the music server's own door never depends on this diagnosis.
    visibility = f.peer_visibility
    if visibility is not None:
        state = "warn" if visibility.state == "hidden" else "ok" if visibility.state == "other" else "unknown"
        rows.append(_row("seen-address", "Sign-in protection", state, visibility.words, visibility.detail))

    # -- the people (counts only)
    seen = "Nobody has signed in yet." if f.last_sign_in is None else f"The last sign-in was {_when(f.now, f.last_sign_in)}."
    rows.append(
        _row(
            "people", "People", "ok", _plural(f.people, "person", "people"), f"{_plural(f.devices, 'device', 'devices')}. {seen}"
        )
    )

    # -- today (counts only, never titles)
    imports = f" {_plural(f.imports_today, 'import', 'imports')} finished." if f.imports_today else ""
    rows.append(
        _row(
            "today",
            "Today",
            "ok",
            f"{_plural(f.plays_today, 'song', 'songs')} played",
            f"{imports.strip()} Counts only, never titles. Since midnight {f.clock_zone}.".strip(),
        )
    )

    summary = (
        {"state": "good", "words": "Everything is working."}
        if not needs
        else {"state": "needs", "words": "One thing needs you." if len(needs) == 1 else f"{len(needs)} things need you."}
    )
    return {"summary": {**summary, "checkedAt": f.now}, "needsYou": needs, "rows": rows}


def _when(now: int, at: int) -> str:
    days = max(0, (now - at) // DAY_MS)
    return "today" if days == 0 else "yesterday" if days == 1 else f"{days} days ago"
