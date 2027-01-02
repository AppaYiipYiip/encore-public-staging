"""Playlists, and the log of what was played (docs/17 section 4)."""

from __future__ import annotations

import csv
import io
import json
import logging
import sqlite3
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response

from .. import (
    library,
    refs,
)
from ..auth import (
    Principal,
)
from ..errors import ApiError
from .common import API_PREFIX, _changed, _ok, flagged, get_principal, json_body, services, want_kept

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)


# ------------------------------------------------------------------------------------------------ playlists


def _write_playlist(request: Request, p: Principal, work) -> Any:  # type: ignore[no-untyped-def]
    svc = services(request)
    with svc.db.tx() as conn:
        result = work(conn)
        cursor = library.latest_cursor(conn, p.person_id)
    _changed(svc, p, cursor)
    return result, cursor


@router.get("/playlists")
def playlists(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.read() as conn:
        return _ok({"items": library.list_playlists(conn, p.person_id)})


@router.post("/playlists")
def create_playlist(
    request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    from ..ids import new_id

    playlist_id = body.get("id") or new_id("pl")

    def work(conn):  # type: ignore[no-untyped-def]
        row = library.create_playlist(conn, p.person_id, playlist_id, body.get("name"), body.get("cover"), body.get("comment"))
        return library.playlist_json(conn, row)

    result, cursor = _write_playlist(request, p, work)
    return _ok({**result, "cursor": str(cursor)}, 201)


@router.get("/playlists/{playlist_id}")
def get_playlist(playlist_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.read() as conn:
        return _ok(flagged(request, p, library.get_playlist(conn, p.person_id, playlist_id)))


@router.get("/playlists/{playlist_id}/export")
def export_playlist(
    playlist_id: str,
    request: Request,
    format: str = "csv",
    p: Principal = Depends(get_principal),
) -> Response:
    """This person's playlist as a CSV file: the words of each song and nothing else. No address, sign-in or signature goes into a file that
    can be passed on."""
    if format != "csv":
        raise ApiError("validation", "A playlist can be exported as CSV.")
    svc = services(request)
    with svc.db.read() as conn:
        playlist = library._own_playlist(conn, p.person_id, playlist_id)
        rows = list(
            conn.execute(
                "SELECT r.title, r.artists, r.album, r.duration_ms FROM playlist_entry e JOIN song_ref r ON r.id = e.ref "
                "WHERE e.playlist = ? AND e.deleted_at IS NULL ORDER BY e.position, e.id",
                (playlist_id,),
            )
        )
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\r\n")
    writer.writerow(("title", "artist", "album", "length"))
    for row in rows:
        artists = ", ".join(str(a) for a in json.loads(row["artists"] or "[]"))
        writer.writerow((_cell(row["title"]), _cell(artists), _cell(row["album"] or ""), _length(row["duration_ms"])))
    name = quote(f"{playlist['name']}.csv", safe="")
    return Response(
        text.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=\"playlist.csv\"; filename*=UTF-8''{name}"},
    )


def _cell(value: object) -> str:
    """A spreadsheet runs a cell that starts like a formula; a song's words come from outside."""
    text = str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _length(duration_ms: int | None) -> str:
    seconds = max(0, int(duration_ms or 0) // 1000)
    return f"{seconds // 60}:{seconds % 60:02d}"


@router.patch("/playlists/{playlist_id}")
def patch_playlist(
    playlist_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    def work(conn):  # type: ignore[no-untyped-def]
        return library.playlist_json(conn, library.patch_playlist(conn, p.person_id, playlist_id, body))

    result, cursor = _write_playlist(request, p, work)
    return _ok({**result, "cursor": str(cursor)})


@router.delete("/playlists/{playlist_id}")
def delete_playlist(playlist_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    changed, cursor = _write_playlist(request, p, lambda conn: library.delete_playlist(conn, p.person_id, playlist_id))
    return _ok({"changed": changed, "cursor": str(cursor)})


@router.post("/playlists/{playlist_id}/entries")
def add_entries(
    playlist_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    songs = body.get("songs")
    if not isinstance(songs, list) or not all(isinstance(s, dict) for s in songs):
        raise ApiError("validation", "Send the songs as a list of {ref, id?}.")
    after = body.get("after")
    svc = services(request)

    def add(conn: sqlite3.Connection) -> Any:
        made = library.add_entries(conn, p.person_id, playlist_id, songs, after=after if isinstance(after, str) else None)
        # The songs to keep are the survivors of any that were merged into another (N-11).
        wanted = refs.canonical_many(conn, [str(s.get("ref")) for s in songs])
        want_kept(svc, conn, p.person_id, list(wanted.values()))
        return made

    added, cursor = _write_playlist(request, p, add)
    return _ok({"added": added, "cursor": str(cursor)}, 201)


@router.delete("/playlists/{playlist_id}/entries")
def remove_entries(
    playlist_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    ids = body.get("entryIds")
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise ApiError("validation", "Send entryIds as a list.")
    removed, cursor = _write_playlist(request, p, lambda conn: library.remove_entries(conn, p.person_id, playlist_id, ids))
    return _ok({"removed": removed, "cursor": str(cursor)})


@router.put("/playlists/{playlist_id}/order")
def reorder_playlist(
    playlist_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    ids = body.get("entryIds")
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise ApiError("validation", "Send entryIds as a list.")
    _, cursor = _write_playlist(request, p, lambda conn: library.reorder(conn, p.person_id, playlist_id, ids))
    return _ok({"cursor": str(cursor)})


@router.get("/me/plays")
def my_plays(
    request: Request, limit: int = 500, cursor: str | None = None, p: Principal = Depends(get_principal)
) -> JSONResponse:
    """The person's own plays, newest first, in pages (`{items, nextCursor}`): the history Year in Music counts (P3-34 slice 0, docs/17). The person is the token's,
    never a parameter."""
    with services(request).db.read() as conn:
        return _ok(library.my_plays(conn, p.person_id, limit=limit, cursor=cursor))


@router.post("/plays")
def post_play(request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.tx() as conn:
        ref_id = refs.canonical(conn, str(body.get("ref", "")))  # a song merged into another (N-11) is played as the survivor
        stored = library.record_play(
            conn,
            p.person_id,
            play_id=body.get("id"),
            ref=ref_id,
            at=body.get("at"),
            ms_played=body.get("msPlayed"),
            device=p.device_id,
            context=body.get("context"),
        )
        svc = services(request)
        listened = body.get("msPlayed")
        counted = stored and svc.scheduler is not None and isinstance(listened, int) and listened >= library.MIN_COUNTED_PLAY_MS
        if counted and library.played_on_days(conn, ref_id) >= svc.settings.keep_after_play_days:
            want_kept(svc, conn, p.person_id, [ref_id])
    return _ok({"stored": stored}, 201 if stored else 200)
