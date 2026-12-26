"""The Storage page's routes (P3-13, REQ-HST-13): what is on the disk, and the Host's limits on what Encore keeps. Owner only, a 404 to the internet."""

from __future__ import annotations

import logging
import math
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import audit
from ..auth import Principal
from ..errors import ApiError
from ..host_settings import HostSettings
from ..ids import now_ms
from ..keeper.keeper import GIVE_UP, STORAGE_FULL, TOO_LONG_AFTER, TOO_LONG_BEFORE
from ..storage import LIMIT_KEY, NEARLY, SONG_MB_KEY, SONG_MINUTES_KEY, Limits, read_limits
from .common import API_PREFIX, Services, _ok, get_principal, json_body, refuse_public, require_owner, services

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)


def waiting_for_room(svc: Services) -> bool:
    with svc.db.read() as conn:
        return (
            conn.execute(
                "SELECT 1 FROM work_item WHERE kind = 'keep' AND state = 'queued' AND error = ?", (STORAGE_FULL,)
            ).fetchone()
            is not None
        )


def fullness(svc: Services, limits: Limits, kept: int | None) -> str:
    """`full`, `nearly` or `ok`, about the Host's storage limit only (the disk itself has its own warning on Home)."""
    most = limits.max_kept_bytes
    if most is None:
        return "ok"
    if waiting_for_room(svc) or (kept is not None and kept >= most):
        return "full"
    return "nearly" if kept is not None and kept >= most * NEARLY else "ok"


def _answer(svc: Services) -> JSONResponse:
    meter = svc.storage
    assert meter is not None  # create_app makes one
    meter.refresh_if_old()
    limits = read_limits(svc.db, svc.settings)
    body = meter.report()
    body["limits"] = {
        "storageGb": None if limits.max_kept_bytes is None else limits.max_kept_bytes / 1_000_000_000,
        "maxSongMb": limits.max_song_mb,
        "maxSongMinutes": limits.max_song_minutes,
    }
    body["state"] = fullness(svc, limits, body["keptBytes"])
    body["keepingFreeBytes"] = int(svc.settings.min_free_gb * 1_000_000_000)
    answer = _ok(body)
    answer.headers["Cache-Control"] = "no-store"
    return answer


@router.get("/admin/storage")
def get_storage(request: Request, _: None = Depends(refuse_public), p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    return _answer(services(request))


def _number(value: Any, what: str, most: int, *, whole: bool) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value) or not 0 < value <= most:
        raise ApiError("validation", f"{what} must be a number above 0.")
    if whole and value != int(value):
        raise ApiError("validation", f"{what} must be a whole number.")
    return value


@router.put("/admin/storage")
def put_storage(
    request: Request,
    _: None = Depends(refuse_public),
    p: Principal = Depends(get_principal),
    body: dict[str, Any] = Depends(json_body),
) -> JSONResponse:
    """Stores the limits that are named (`storageGb: null` removes the storage limit). They apply to the next song, with no restart. Lowering a limit
    below what is used removes nothing."""
    require_owner(p)
    svc = services(request)
    before = read_limits(svc.db, svc.settings)
    changes: dict[str, str] = {}
    if "storageGb" in body:
        gb = body["storageGb"]
        changes[LIMIT_KEY] = "0" if gb is None else str(_number(gb, "The storage limit", 1_000_000, whole=False))
    if "maxSongMb" in body:
        changes[SONG_MB_KEY] = str(int(_number(body["maxSongMb"], "The biggest song", 100_000, whole=True)))
    if "maxSongMinutes" in body:
        changes[SONG_MINUTES_KEY] = str(int(_number(body["maxSongMinutes"], "The longest song", 100_000, whole=True)))
    if not changes:
        raise ApiError("validation", "Name a limit to change.")
    HostSettings(svc.db).put_many(changes, p.person_id)
    after = read_limits(svc.db, svc.settings)
    with svc.db.tx() as conn:
        audit.record(
            conn,
            "storage",
            p.navidrome_user,
            f"storage limits changed by {p.navidrome_user}: " + ", ".join(f"{k.split('.')[1]}={v}" for k, v in changes.items()),
        )
    _try_again(svc, before, after)
    return _answer(svc)


def _try_again(svc: Services, before: Limits, after: Limits) -> None:
    """A raised limit must help the songs already held back by it: those waiting for room are tried now, those refused for their size are asked again (at
    the scheduler's own pace)."""
    roomier = after.max_kept_bytes is None or (before.max_kept_bytes is not None and after.max_kept_bytes > before.max_kept_bytes)
    bigger = after.max_song_mb > before.max_song_mb or (before.song_chosen and not after.song_chosen)
    if svc.lossless is not None and (roomier or bigger):
        svc.lossless.retry_refused()
    scheduler = svc.scheduler
    if scheduler is None or not scheduler.handles("keep"):
        return
    if roomier:
        with svc.db.tx() as conn:
            now = now_ms()  # the reason goes too: the server is not full any more, and a song that still does not fit says so again when it is tried
            conn.execute(
                "UPDATE work_item SET next_try_at = ?, updated_at = ?, error = NULL WHERE kind = 'keep' AND state = 'queued' AND error = ?",
                (now, now, STORAGE_FULL),
            )
    if after.max_song_mb <= before.max_song_mb and after.max_song_minutes <= before.max_song_minutes:
        return
    with svc.db.tx() as conn:
        refused = conn.execute(
            "SELECT w.ref, wp.person FROM work_item w LEFT JOIN work_item_person wp ON wp.item = w.id"
            " WHERE w.kind = 'keep' AND w.state = 'failed' AND (w.error = ? OR w.error LIKE ?)"
            " AND NOT EXISTS (SELECT 1 FROM work_item n WHERE n.kind = 'keep' AND n.ref = w.ref AND n.created_at > w.created_at)",
            (GIVE_UP["too_big"], f"{TOO_LONG_BEFORE}%{TOO_LONG_AFTER}"),
        ).fetchall()
        for row in refused:
            scheduler.submit("keep", row["ref"], row["person"], conn=conn)
