"""The Home page's route (W-02): `GET admin/health`. Owner only, a 404 to the internet. It collects the facts and `health.build` turns them into words."""

from __future__ import annotations

import logging
import shutil
import time
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import __version__, host_status, own_server
from ..auth import Principal
from ..health import Facts, build
from ..ids import now_ms
from ..link_listing import held_back
from ..peer_visibility import RECENT_OBSERVATION_MS, summarize
from ..storage import read_limits
from .admin_storage import fullness
from .common import API_PREFIX, Services, _ok, _youtube_status, get_principal, refuse_public, require_owner, services

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)

#: Home asks every 30 seconds and must not walk a big library often: it asks for a new count only when the last is this old.
HOME_COUNT_MS = 60 * 60 * 1000


def local_midnight_ms(now: float | None = None, zone: str = "UTC") -> int:
    """The start of today in the Host's time zone (`Settings.time_zone`): counts of "today" are the Host's today, also on a day the clocks change and in a zone with a half-hour offset."""
    moment = datetime.fromtimestamp(time.time() if now is None else now, ZoneInfo(zone))
    return int(moment.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)


def zone_name(zone: str, now: float | None = None) -> str:
    """How the zone is called on Home right now: its short name (CET, CEST, IST), else the IANA name."""
    return datetime.fromtimestamp(time.time() if now is None else now, ZoneInfo(zone)).tzname() or zone


def disk_room(svc: Services) -> tuple[int, int] | None:
    """`(free, size)` of the disk with the least room left, of the one Encore keeps songs on and the one it keeps its database on (they are often one disk)."""
    found: list[tuple[int, int]] = []
    for folder in (svc.settings.music_dir, svc.settings.data_dir):
        try:
            usage = shutil.disk_usage(folder)
        except OSError:
            continue
        found.append((usage.free, usage.total))
    return min(found) if found else None


def _own_server(svc: Services) -> dict[str, str]:
    if not svc.settings.own_music_server:
        return {}
    what = own_server.Stored(svc.settings.navidrome_url, svc.settings.navidrome_admin_user, svc.settings.navidrome_admin_password)
    return {
        "own_server": what.url,
        "own_server_account": what.user,
        "own_server_health": own_server.health(what, client=svc.own_server_client),
    }


def collect(svc: Services) -> Facts:
    now = now_ms()
    music = svc.music
    status = _youtube_status(svc.youtube)
    with svc.db.read() as conn:
        people = conn.execute("SELECT COUNT(*) FROM person").fetchone()[0]
        devices = conn.execute("SELECT COUNT(*) FROM device WHERE revoked_at IS NULL").fetchone()[0]
        last = conn.execute("SELECT MAX(last_seen) FROM device").fetchone()[0]
        missed, linked = held_back(conn)  # from the database: true between passes and after a restart (P3-33)
        midnight = local_midnight_ms(zone=svc.settings.time_zone)
        plays = conn.execute("SELECT COUNT(*) FROM play_event WHERE at >= ?", (midnight,)).fetchone()[0]
        imports = conn.execute("SELECT COUNT(*) FROM import WHERE state = 'done' AND updated_at >= ?", (midnight,)).fetchone()[0]
        peer_classes = [
            row[0]
            for row in conn.execute(
                "SELECT last_seen_peer_class FROM device WHERE revoked_at IS NULL AND last_seen >= ?",
                (now - RECENT_OBSERVATION_MS,),
            ).fetchall()
        ]
    tools_state = (svc.tools.status().get("ytDlp") or {}).get("state") if svc.tools is not None else None
    resting = status.get("state") == "resting"
    room = disk_room(svc)
    meter = svc.storage
    limits = read_limits(svc.db, svc.settings)
    if meter is not None and limits.max_kept_bytes is not None:
        meter.refresh_if_old(HOME_COUNT_MS)  # the warning must come without anybody opening the Storage page
    counted = meter.last if meter is not None else None
    return Facts(
        storage=fullness(svc, limits, counted["kept"] if counted else None),
        now=now,
        music_answers=music.ping() if music is not None and music.configured else None,
        **_own_server(svc),
        youtube_state=str(status.get("state", "off")),
        youtube_resumes_at=now + int(status.get("resumesInSec", 0)) * 1000 if resting else None,
        tools_degraded=tools_state == "degraded",
        away_url=svc.settings.away_url,
        free_bytes=room[0] if room else None,
        total_bytes=room[1] if room else None,
        floor_bytes=int(svc.settings.min_free_gb * 1_000_000_000),
        version=__version__,
        people=int(people),
        devices=int(devices),
        last_sign_in=int(last) if last is not None else None,
        plays_today=int(plays),
        imports_today=int(imports),
        host=host_status.read(svc.settings.data_dir),
        clock_zone=zone_name(svc.settings.time_zone),
        library_held_back=missed,
        library_listed=linked - missed,
        helper=svc.helper.state() if svc.helper is not None else "missing",
        peer_visibility=summarize(peer_classes),
    )


@router.get("/admin/health")
def health(request: Request, _: None = Depends(refuse_public), p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    answer: dict[str, Any] = build(collect(services(request)))
    return _ok(answer)
