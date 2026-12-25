"""The feed of the server's files (`GET /library/files`): the app's browse index of what the server keeps, one first pass and then changes."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from encore_server import library, refs
from encore_server.db import Database
from encore_server.ids import new_id
from encore_server.scanner import link_library
from tests.conftest import creds
from tests.test_scanner import FakeLibrary, entry

V1 = "/encore/api/v1"


def feed(client: TestClient, since: str = "0", user: str = "marwa", **extra: str) -> dict[str, Any]:
    response = client.get(f"{V1}/library/files", params={**creds(user), "since": since, **extra})
    assert response.status_code == 200, response.text
    return response.json()  # type: ignore[no-any-return]


def attach(db: Database, n: int, **meta: Any) -> str:
    with db.tx() as conn:
        ref = str(refs.resolve(conn, {"title": f"Song {n}", "artists": ["Artist"], "durationMs": 200000 + n})["id"])
        refs.attach_file(
            conn,
            ref,
            navidrome_song_id=f"nd-{n}",
            path=f"A/{n}.opus",
            codec="opus",
            bitrate_kbps=128,
            source="library",
            meta=meta or None,
        )
    return ref


def test_a_first_pass_lists_every_song_the_server_has_with_the_music_servers_ids(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = attach(db, 1, albumId="al-9", artistId="ar-9", coverArt="al-9", size=1234)
    attach(db, 2)

    body = feed(client)

    assert [r["title"] for r in body["refs"]] == ["Song 1", "Song 2"]
    first = next(r for r in body["refs"] if r["id"] == ref)
    assert first["file"]["navidromeSongId"] == "nd-1"
    assert first["file"]["meta"] == {"albumId": "al-9", "artistId": "ar-9", "coverArt": "al-9", "size": 1234}


def test_then_only_what_changed(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    attach(db, 1)
    cursor = feed(client)["cursor"]

    unchanged = feed(client, cursor)
    attach(db, 2)
    changed = feed(client, cursor)

    assert unchanged["refs"] == [] and unchanged["cursor"] == cursor
    assert [r["title"] for r in changed["refs"]] == ["Song 2"]


def test_attaching_what_is_already_attached_writes_nothing_to_the_feed(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    attach(db, 1, albumId="al-1")
    cursor = feed(client)["cursor"]

    attach(db, 1, albumId="al-1")

    assert feed(client, cursor)["refs"] == []


def test_a_file_whose_description_changed_is_in_the_feed_again(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    attach(db, 1, albumId="al-1")
    cursor = feed(client)["cursor"]

    attach(db, 1, albumId="al-2")

    assert feed(client, cursor)["refs"][0]["file"]["meta"]["albumId"] == "al-2"


def test_a_song_that_lost_its_file_comes_back_with_none(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    lib = FakeLibrary([entry(1), entry(2)])
    link_library(db, lib)
    cursor = feed(client)["cursor"]

    lib.songs_ = [entry(2)]
    link_library(db, lib)

    gone = feed(client, cursor)["refs"]
    assert [(r["title"], r["file"]) for r in gone] == [("Song 1", None)]


def test_a_big_library_comes_in_pages(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    for n in range(7):
        attach(db, n)

    first = feed(client, limit="3")
    second = feed(client, first["cursor"], limit="3")
    third = feed(client, second["cursor"], limit="3")

    assert (len(first["refs"]), first["more"]) == (3, True)
    assert (len(second["refs"]), second["more"]) == (3, True)
    assert (len(third["refs"]), third["more"]) == (1, False)
    seen = {r["id"] for page in (first, second, third) for r in page["refs"]}
    assert len(seen) == 7


def test_the_feed_needs_a_login(client: TestClient) -> None:
    assert client.get(f"{V1}/library/files").status_code == 401


# -------------------------------------------------------------------------------------------- what one member may be told of another's


def save(db: Database, user: str, n: int, *, source: str = "youtube") -> str:
    """A song [user] saved: their like, and the file the keeper stored for it (or the music server's own, with source="library")."""
    with db.tx() as conn:
        person = library.ensure_person(conn, user)["id"]
        ref = str(refs.resolve(conn, {"title": f"Saved {n}", "artists": ["Someone"], "durationMs": 200000})["id"])
        library.set_item(conn, person, "like", ref)
        refs.attach_file(
            conn,
            ref,
            navidrome_song_id=f"nd-{n}",
            path=f"Encore/Someone/Singles/Saved {n}.opus",
            codec="opus",
            bitrate_kbps=128,
            source=source,
            path_real=source != "library",
        )
    return ref


def kept(db: Database, n: int) -> str:
    """A song the server has a file of, that no person's save names: the file is the only thing about it."""
    with db.tx() as conn:
        ref = str(refs.resolve(conn, {"title": f"Kept {n}", "artists": ["Someone"], "durationMs": 200000})["id"])
        refs.attach_file(
            conn,
            ref,
            navidrome_song_id=f"nd-k{n}",
            path=f"Encore/Someone/Singles/Kept {n}.opus",
            codec="opus",
            bitrate_kbps=128,
            source="youtube",
            path_real=True,
        )
    return ref


def test_a_save_by_one_member_is_not_told_to_another(client: TestClient) -> None:
    """F-B13 (audit B-76): the feed was every kept song, in save order, to every phone, so a member could guess what another
    just liked or played. The privacy matrix of docs/21 section 2 says another member's library and likes are not theirs to
    see, and US-41 says "The Host cannot see what I play either"; D-2 shares the FILES, not the news of a save."""
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = save(db, "marwa", 1)

    mine = feed(client)
    theirs = feed(client, user="nina")

    assert [r["id"] for r in mine["refs"]] == [ref], "the person who saved it is told"
    assert theirs["refs"] == [], "and no other member is: a private save is not announced"


def test_a_song_two_members_saved_is_told_to_both(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = save(db, "marwa", 1)
    with db.tx() as conn:
        library.set_item(conn, library.ensure_person(conn, "nina")["id"], "like", ref)

    for user in ("marwa", "nina"):
        assert [r["id"] for r in feed(client, user=user)["refs"]] == [ref], user


def test_the_hosts_own_library_files_are_still_told_to_every_member(client: TestClient) -> None:
    """A file of the music folder is the household's collection, not a person's private save: everybody browses it, as before."""
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = save(db, "marwa", 1, source="library")

    assert [r["id"] for r in feed(client, user="nina")["refs"]] == [ref]


def test_a_hidden_save_does_not_stall_the_cursor(client: TestClient) -> None:
    """A page the person is not told anything of still moves the cursor (the feed's contract): the next save of theirs is read from it."""
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    save(db, "marwa", 1)
    mine = save(db, "nina", 2)
    first = feed(client, user="nina")
    assert [r["id"] for r in first["refs"]] == [mine]

    later = save(db, "nina", 3)
    second = feed(client, user="nina", since=first["cursor"])

    assert [r["id"] for r in second["refs"]] == [later], "nothing was missed and nothing hidden came back"


def test_the_owner_is_told_no_more_than_a_member(client: TestClient) -> None:
    """The privacy matrix of docs/21 has no exception for the Host ("The Host cannot see what I play either", US-41)."""
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    save(db, "marwa", 1)  # the first person is the server's owner
    save(db, "nina", 2)

    assert [r["title"] for r in feed(client, user="marwa")["refs"]] == ["Saved 1"]


def test_a_song_the_person_has_queued_is_told(client: TestClient) -> None:
    """The person's own playing state is theirs: a song they put in their queue is not another member's save."""
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = save(db, "marwa", 1)
    with db.tx() as conn:
        me = library.ensure_person(conn, "nina")["id"]
        conn.execute("INSERT INTO playback_state (person, ref, queue, updated_at) VALUES (?, NULL, ?, 1)", (me, f'["{ref}"]'))

    assert [r["id"] for r in feed(client, user="nina")["refs"]] == [ref]


def test_the_songs_of_a_release_a_member_saved_are_told_to_them(client: TestClient) -> None:
    """A saved_album row's target is the ALBUM's id, never a song's (0009): the songs are read through saved_album_ref, where
    the save put them and where unsaving removes them. Without it, a phone that has lost the work item never learns its release is ready."""
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = kept(db, 1)
    with db.tx() as conn:
        me = library.ensure_person(conn, "nina")["id"]
        library.set_item(conn, me, "saved_album", "cat:42")
        library.add_album_refs(conn, me, "cat:42", [ref])

    assert [r["id"] for r in feed(client, user="nina")["refs"]] == [ref], "the saver is told"
    assert feed(client, user="marwa")["refs"] == [], "and nobody else is"


def test_a_song_in_the_persons_playlist_is_told(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = kept(db, 1)
    with db.tx() as conn:
        me = library.ensure_person(conn, "nina")["id"]
        playlist = new_id("pl")
        library.create_playlist(conn, me, playlist, "Mine", None)
        library.add_entries(conn, me, playlist, [{"ref": ref}])

    assert [r["id"] for r in feed(client, user="nina")["refs"]] == [ref]


def test_a_song_the_person_imported_is_told(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = kept(db, 1)
    with db.tx() as conn:
        me = library.ensure_person(conn, "nina")["id"]
        import_id = new_id("im")
        conn.execute(
            "INSERT INTO import (id, person, source, name, state, created_at, updated_at) VALUES (?, ?, 'file', 'Mine', 'done', 1, 1)",
            (import_id, me),
        )
        conn.execute("INSERT INTO import_entry (import, position, ref, state) VALUES (?, 0, ?, 'matched')", (import_id, ref))

    assert [r["id"] for r in feed(client, user="nina")["refs"]] == [ref]


def test_a_song_being_kept_for_a_person_is_told(client: TestClient) -> None:
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = kept(db, 1)
    with db.tx() as conn:
        me = library.ensure_person(conn, "nina")["id"]
        item = new_id("wk")
        conn.execute(
            "INSERT INTO work_item (id, kind, ref, priority, next_try_at, created_at, updated_at) VALUES (?, 'keep', ?, 4, 0, 1, 1)",
            (item, ref),
        )
        conn.execute("INSERT INTO work_item_person (item, person) VALUES (?, ?)", (item, me))

    assert [r["id"] for r in feed(client, user="nina")["refs"]] == [ref]


def test_a_song_whose_file_is_gone_is_told_to_everyone(client: TestClient) -> None:
    """A ref with no file says nothing about anybody, and a phone that is not told keeps a row that looks playable."""
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    ref = kept(db, 1)
    with db.tx() as conn:
        conn.execute("DELETE FROM song_file WHERE ref = ?", (ref,))

    assert [r["id"] for r in feed(client, user="nina")["refs"]] == [ref]


def test_a_cursor_past_the_database_range_is_held_not_a_500(client: TestClient) -> None:
    """`int()` takes a thirty-digit cursor but SQLite's INTEGER does not (OverflowError, a 500): it is held at the range's end."""
    huge = str(2**63)

    assert feed(client, huge)["refs"] == []
    assert feed(client, "0", mergesSince=huge, goneSince=huge)["refs"] == []


def test_rs1_dl99_the_upgrade_tells_a_phone_again_of_a_song_it_was_sent_with_no_file_id(client: TestClient) -> None:
    """A phone that was sent the id-less row is past it in the feed: without a new line it waits for that song until something else touches the file."""
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    hidden = attach(db, 1)
    attach(db, 2)
    with db.tx() as conn:
        refs.attach_file(
            conn,
            hidden,
            navidrome_song_id=None,
            path="Encore/1.opus",
            codec="opus",
            bitrate_kbps=128,
            source="youtube",
            path_real=True,
        )
    cursor = feed(client)["cursor"]

    step = next(sql for number, _, sql in Database._migrations() if number == 33)
    with db.tx() as conn:
        conn.execute(step)

    again = feed(client, cursor)["refs"]
    assert [(r["id"], r["file"]["navidromeSongId"]) for r in again] == [(hidden, "nd-1")]
