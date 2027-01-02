"""Playlists two people of one server add to (N-56, docs/17, docs/tasks/N-56-shared-playlists.md): who may do what, what each phone is told,
what two people's changes made without a connection come to, and that nobody else's songs are lost."""

from __future__ import annotations

from contextlib import suppress
from typing import Any

import pytest
from fastapi.testclient import TestClient

from encore_server import library, sharing, taste
from encore_server.accounts import Accounts
from encore_server.db import Database
from encore_server.errors import ApiError
from encore_server.ids import new_id, now_ms
from encore_server.tombstone_purge import TombstonePurge
from tests.conftest import creds, resolve, song
from tests.test_files_feed import feed, kept
from tests.test_keep_triggers import Rig, rig  # noqa: F401 - `rig` is a fixture: a server that keeps songs
from tests.test_library import make_ref

V1 = "/encore/api/v1"


class World:
    """nina makes a playlist with two songs; mia is the friend; marwa owns the SERVER and is invited to nothing."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        for who in ("marwa", "nina", "mia"):
            assert client.get(f"{V1}/playlists", params=creds(who)).status_code == 200
        self.songs = [r["id"] for r in resolve(client, "nina", *[song(f"Made Up Song {i}", "Made Up Band") for i in range(6)])]
        self.list = new_id("pl")
        made = client.post(f"{V1}/playlists", params=creds("nina"), json={"id": self.list, "name": "Road trip"})
        assert made.status_code == 201, made.text
        self.add("nina", 0, 1)

    def add(self, who: str, *numbers: int, ids: list[str] | None = None) -> list[str]:
        ids = ids or [new_id("pe") for _ in numbers]
        songs = [{"ref": self.songs[n], "id": i} for n, i in zip(numbers, ids, strict=True)]
        answer = self.client.post(f"{V1}/playlists/{self.list}/entries", params=creds(who), json={"songs": songs})
        assert answer.status_code == 201, answer.text
        return ids

    def invite(self) -> str:
        made = self.client.post(f"{V1}/playlists/{self.list}/invite", params=creds("nina"))
        assert made.status_code == 201, made.text
        return str(made.json()["code"])

    def join(self, who: str, code: str) -> Any:
        return self.client.post(f"{V1}/playlists/join", params=creds(who), json={"code": code})

    def id_of(self, who: str) -> str:
        return str(self.client.get(f"{V1}/me", params=creds(who)).json()["id"])

    def entries(self, who: str) -> list[dict[str, Any]]:
        answer = self.client.get(f"{V1}/playlists/{self.list}", params=creds(who))
        assert answer.status_code == 200, answer.text
        return answer.json()["entries"]  # type: ignore[no-any-return]

    def changes(self, who: str, since: str = "0") -> dict[str, Any]:
        answer = self.client.get(f"{V1}/library/changes", params={**creds(who), "since": since})
        assert answer.status_code == 200, answer.text
        return answer.json()  # type: ignore[no-any-return]

    def every_door(self, who: str) -> dict[str, int]:
        """Each way at the playlist, and what it answers [who]."""
        c, p, base = self.client, creds(who), f"{V1}/playlists/{self.list}"
        entry = self.entries("nina")[0]["id"]
        return {
            "read": c.get(base, params=p).status_code,
            "export": c.get(f"{base}/export", params=p).status_code,
            "add": c.post(f"{base}/entries", params=p, json={"songs": [{"ref": self.songs[5]}]}).status_code,
            "remove": c.request("DELETE", f"{base}/entries", params=p, json={"entryIds": [entry]}).status_code,
            "order": c.put(f"{base}/order", params=p, json={"entryIds": [entry]}).status_code,
            "rename": c.patch(base, params=p, json={"name": "Stolen"}).status_code,
            "invite": c.post(f"{base}/invite", params=p).status_code,
            "withdraw": c.delete(f"{base}/invite", params=p).status_code,
            "remove-maker": c.delete(f"{base}/people/{self.id_of('nina')}", params=p).status_code,
        }


@pytest.fixture()
def world(client: TestClient) -> World:
    return World(client)


def test_a_friend_joins_by_the_link_and_both_change_the_songs_and_see_who_added_what(world: World) -> None:
    joined = world.join("mia", world.invite())
    assert joined.status_code == 200, joined.text
    assert joined.json()["role"] == "editor"
    assert joined.json()["ownerName"] == "nina"
    assert [person["name"] for person in joined.json()["people"]] == ["nina", "mia"]
    assert world.list in [p["id"] for p in world.client.get(f"{V1}/playlists", params=creds("mia")).json()["items"]]

    seen = world.changes("mia")
    assert [p["id"] for p in seen["playlists"]] == [world.list]
    assert len(seen["entries"]) == 2 and {r["id"] for r in seen["refs"]} == set(world.songs[:2]), "the songs come with it"

    before = world.changes("nina")["cursor"]
    (hers,) = world.add("mia", 2)
    told = world.changes("nina", before)
    assert [(e["id"], e["addedBy"]["name"]) for e in told["entries"]] == [(hers, "mia")]
    assert {e["addedBy"]["name"] for e in world.entries("mia")} == {"nina", "mia"}

    first = world.entries("mia")[0]["id"]
    base = f"{V1}/playlists/{world.list}"
    assert world.client.request("DELETE", f"{base}/entries", params=creds("mia"), json={"entryIds": [first]}).status_code == 200
    rest = [e["id"] for e in world.entries("mia")]
    assert world.client.put(f"{base}/order", params=creds("mia"), json={"entryIds": rest[::-1]}).status_code == 200
    assert [e["id"] for e in world.entries("nina")] == rest[::-1]


def test_nobody_else_gets_in_not_even_the_servers_owner_and_a_member_cannot_do_what_is_the_makers(world: World) -> None:
    code = world.invite()
    assert world.join("mia", code).status_code == 200
    member = world.every_door("mia")
    assert {member[k] for k in ("rename", "invite", "withdraw", "remove-maker")} == {403}, member

    stranger = world.every_door("marwa")
    assert set(stranger.values()) == {404}, stranger
    assert [p["id"] for p in world.client.get(f"{V1}/playlists", params=creds("marwa")).json()["items"]] == []
    assert world.client.delete(f"{V1}/playlists/{world.list}", params=creds("marwa")).json()["changed"] is False
    feed = world.changes("marwa")
    assert feed["playlists"] == [] and feed["entries"] == [] and feed["refs"] == []
    assert world.client.get(f"{V1}/playlists/{world.list}", params=creds("nina")).json()["name"] == "Road trip"


def test_being_in_one_playlist_shows_nothing_else_of_the_makers(world: World) -> None:
    assert world.join("mia", world.invite()).status_code == 200
    other = new_id("pl")
    made = world.client.post(f"{V1}/playlists", params=creds("nina"), json={"id": other, "name": "Only mine"})
    assert made.status_code == 201, made.text
    (entry,) = [new_id("pe")]
    added = world.client.post(
        f"{V1}/playlists/{other}/entries", params=creds("nina"), json={"songs": [{"ref": world.songs[4], "id": entry}]}
    )
    assert added.status_code == 201, added.text

    assert world.client.get(f"{V1}/playlists/{other}", params=creds("mia")).status_code == 404
    assert other not in [p["id"] for p in world.client.get(f"{V1}/playlists", params=creds("mia")).json()["items"]]
    feed = world.changes("mia")
    assert other not in [p["id"] for p in feed["playlists"]]
    assert entry not in [e["id"] for e in feed["entries"]]
    assert world.songs[4] not in [r["id"] for r in feed["refs"]]


def test_a_removed_person_is_told_it_is_gone_and_nothing_else_and_the_old_link_is_dead(world: World) -> None:
    """CF-49: a member who is taken out."""
    code = world.invite()
    assert world.join("mia", code).status_code == 200
    world.add("mia", 2)
    cursor = world.changes("mia")["cursor"]
    removed = world.client.delete(f"{V1}/playlists/{world.list}/people/{world.id_of('mia')}", params=creds("nina"))
    assert removed.json()["removed"] is True

    told = world.changes("mia", cursor)
    assert told["playlists"] == [{"id": world.list, "deleted": True}]
    assert told["entries"] == [] and told["refs"] == []
    world.add("nina", 3)
    later = world.changes("mia")
    assert later["entries"] == [] and later["refs"] == [] and later["playlists"] == [{"id": world.list, "deleted": True}]
    assert set(world.every_door("mia").values()) <= {404}
    assert world.join("mia", code).status_code == 404, "the link they joined with must not let them back"
    assert {e["addedBy"]["name"] for e in world.entries("nina")} == {"nina", "mia"}, "what they added stays"
    news = world.client.get(f"{V1}/notifications", params=creds("mia")).json()["items"]
    assert [n["kind"] for n in news] == ["playlist"]

    # A new link of the maker's lets them back, with everything as it is now.
    assert world.join("mia", world.invite()).status_code == 200
    assert len(world.entries("mia")) == 4


def test_a_link_dies_when_it_is_withdrawn_or_seven_days_old(world: World, client: TestClient) -> None:
    withdrawn = world.invite()
    assert world.client.delete(f"{V1}/playlists/{world.list}/invite", params=creds("nina")).json()["withdrawn"] == 1
    assert world.join("mia", withdrawn).status_code == 404
    old = world.invite()
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        conn.execute("UPDATE playlist_invite SET expires_at = created_at - 1 WHERE revoked_at IS NULL")
    assert world.join("mia", old).status_code == 404
    assert world.join("mia", "AAAA-BBBB-CCCC").status_code == 404


def test_a_member_who_deletes_it_only_leaves(world: World) -> None:
    assert world.join("mia", world.invite()).status_code == 200
    assert world.client.delete(f"{V1}/playlists/{world.list}", params=creds("mia")).json()["changed"] is True
    assert len(world.entries("nina")) == 2
    assert world.client.get(f"{V1}/playlists/{world.list}", params=creds("mia")).status_code == 404


def test_two_people_without_a_connection_lose_nothing(world: World) -> None:
    """Both phones change what they last saw and send it later, in either order."""
    assert world.join("mia", world.invite()).status_code == 200
    first, second = [e["id"] for e in world.entries("nina")]
    base = f"{V1}/playlists/{world.list}"
    (hers,) = world.add("mia", 2)
    (his,) = world.add("nina", 3)
    # mia, still offline: takes the first song out. nina, who has not seen that or mia's song, moves her list around.
    world.client.request("DELETE", f"{base}/entries", params=creds("mia"), json={"entryIds": [first]})
    assert world.client.put(f"{base}/order", params=creds("nina"), json={"entryIds": [his, second, first]}).status_code == 200
    assert [e["id"] for e in world.entries("nina")] == [his, hers, second]
    # The same removal again, and an add that is retried, change nothing; the removed song stays removed, and can be added anew.
    world.client.request("DELETE", f"{base}/entries", params=creds("nina"), json={"entryIds": [first]})
    world.add("mia", 2, ids=[hers])
    world.add("nina", 0)
    assert len(world.entries("mia")) == 4
    assert first not in [e["id"] for e in world.entries("mia")]


def _person(conn: Any, name: str) -> str:
    return str(library.ensure_person(conn, name)["id"])


def test_joining_a_long_playlist_brings_every_song_and_the_playlist_before_its_songs(db: Database) -> None:
    refs_made = [make_ref(db, n) for n in range(40)]
    playlist = new_id("pl")
    with db.tx() as conn:
        maker, friend = _person(conn, "nina"), _person(conn, "mia")
        library.create_playlist(conn, maker, playlist, "Long")
        for _ in range(30):
            library.add_entries(conn, maker, playlist, [{"ref": r} for r in refs_made])
        code = sharing.create_invite(conn, maker, playlist)["code"]
        sharing.join(conn, friend, code)
    known: set[str] = set()
    got: set[str] = set()
    cursor, more = 0, True
    with db.read() as conn:
        while more:
            page = library.changes(conn, friend, cursor)
            known |= {p["id"] for p in page["playlists"]}
            assert all(e["playlist"] in known for e in page["entries"]), "a phone drops a song of a playlist it does not know yet"
            got |= {e["id"] for e in page["entries"]}
            cursor, more = int(page["cursor"]), page["more"]
    assert len(got) == 1200


class _Admin:
    configured = True

    def delete_user(self, username: str) -> None:
        return None


def test_removing_a_persons_account_keeps_what_they_added_to_other_peoples_playlists(db: Database) -> None:
    ref = make_ref(db, 1)
    kept, theirs = new_id("pl"), new_id("pl")
    with db.tx() as conn:
        host, maker, friend = _person(conn, "marwa"), _person(conn, "nina"), _person(conn, "mia")
        library.create_playlist(conn, maker, kept, "Nina's")
        library.create_playlist(conn, friend, theirs, "Mia's")
        sharing.join(conn, friend, sharing.create_invite(conn, maker, kept)["code"])
        sharing.join(conn, maker, sharing.create_invite(conn, friend, theirs)["code"])
        (hers,) = library.add_entries(conn, friend, kept, [{"ref": ref}])
        library.add_entries(conn, maker, theirs, [{"ref": ref}])
        seen = library.latest_cursor(conn, maker)
    Accounts(db, _Admin()).remove_person(host, friend)  # type: ignore[arg-type]
    with db.read() as conn:
        left = library.get_playlist(conn, maker, kept)
        assert [(e["id"], e["addedBy"]["id"]) for e in left["entries"]] == [(hers, maker)]
        assert left["collaborative"] is False and left["people"] == []
        told = library.changes(conn, maker, seen)
        assert {"id": theirs, "deleted": True} in told["playlists"], "the playlist that went with the account"
        assert hers in [e["id"] for e in told["entries"]]
        with pytest.raises(ApiError):
            library.get_playlist(conn, maker, theirs)


def _files(client: TestClient, who: str) -> set[str]:
    return {r["id"] for r in feed(client, user=who)["refs"]}


def test_the_file_feed_says_nothing_of_a_shared_playlist_to_somebody_who_is_not_in_it_any_more(client: TestClient) -> None:
    """The files are the server's own, but which of them somebody hears about is theirs to know (docs/21): a song they added to another
    person's playlist is not theirs once it is out of it, or once they are."""
    db: Database = client.app.state.services.db  # type: ignore[attr-defined]
    first, second, third = kept(db, 1), kept(db, 2), kept(db, 3)
    shared, gone = new_id("pl"), new_id("pl")
    with db.tx() as conn:
        maker, friend = _person(conn, "nina"), _person(conn, "mia")
        for playlist in (shared, gone):
            library.create_playlist(conn, maker, playlist, "Shared")
            sharing.join(conn, friend, sharing.create_invite(conn, maker, playlist)["code"])
        library.add_entries(conn, friend, shared, [{"ref": first}])
        (taken,) = library.add_entries(conn, friend, shared, [{"ref": second}])
        library.add_entries(conn, friend, gone, [{"ref": third}])
    assert _files(client, "mia") == {first, second, third}

    with db.tx() as conn:
        library.remove_entries(conn, maker, shared, [taken])
    assert _files(client, "mia") == {first, third}, "a song taken out of the playlist"
    with db.tx() as conn:
        library.delete_playlist(conn, maker, gone)
    assert _files(client, "mia") == {first}, "a playlist its maker deleted"
    with db.tx() as conn:
        assert library.remove_member(conn, maker, shared, friend)
    assert _files(client, "mia") == set(), "taken out of the playlist"


def _shared_on(rig: Rig, *titles: str) -> tuple[str, str, list[str]]:  # noqa: F811 - the rig, not the fixture
    """On a server that keeps songs: nina's playlist with mia in it, mia's id, and [titles] as songs the server knows."""
    client = rig.client
    for who in ("nina", "mia"):
        client.get(f"{V1}/playlists", params=creds(who))
    refs = [str(r["id"]) for r in resolve(client, "nina", *[song(title) for title in titles])]
    playlist = new_id("pl")
    client.post(f"{V1}/playlists", params=creds("nina"), json={"id": playlist, "name": "Road trip"})
    code = client.post(f"{V1}/playlists/{playlist}/invite", params=creds("nina")).json()["code"]
    assert client.post(f"{V1}/playlists/join", params=creds("mia"), json={"code": code}).status_code == 200
    return playlist, str(client.get(f"{V1}/me", params=creds("mia")).json()["id"]), refs


def _add(rig: Rig, who: str, playlist: str, *refs: str) -> list[str]:  # noqa: F811 - the rig, not the fixture
    ids = [new_id("pe") for _ in refs]
    songs = [{"ref": ref, "id": i} for ref, i in zip(refs, ids, strict=True)]
    answer = rig.client.post(f"{V1}/playlists/{playlist}/entries", params=creds(who), json={"songs": songs})
    assert answer.status_code == 201, answer.text
    return ids


def _asked_for_by(rig: Rig, ref: str) -> set[str]:  # noqa: F811 - the rig, not the fixture
    with rig.svc.db.read() as conn:
        rows = conn.execute(
            "SELECT p.navidrome_user AS who FROM work_item w JOIN work_item_person wp ON wp.item = w.id"
            " JOIN person p ON p.id = wp.person WHERE w.ref = ? AND w.kind = 'keep'",
            (ref,),
        ).fetchall()
    return {row["who"] for row in rows}


def test_songs_a_member_adds_wait_in_the_members_turn_not_the_makers(rig: Rig) -> None:  # noqa: F811 - the fixture
    """The keeper takes turns between the people who wait (scheduler.py): many songs added by a friend must not hold up the maker's own."""
    playlist, _, refs = _shared_on(rig, "Made Up One", "Made Up Two", "Made Up Three", "Made Up Mine")
    *friends, mine = refs
    _add(rig, "mia", playlist, *friends)
    assert rig.client.put(f"{V1}/likes/{mine}", params=creds("nina")).status_code == 200
    assert [_asked_for_by(rig, ref) for ref in refs] == [{"mia"}, {"mia"}, {"mia"}, {"nina"}]

    assert rig.svc.scheduler.drain(limit=2) == 2
    assert rig.file_of(mine, "nina") is not None, "the second turn is the maker's, whatever the friend has waiting"


@pytest.mark.parametrize("how", ["taken out", "left", "deleted"])
@pytest.mark.parametrize("fetched_first", [True, False], ids=["already fetched", "still waiting"])
def test_on_a_server_that_keeps_songs_the_feed_is_silent_too(rig: Rig, how: str, fetched_first: bool) -> None:  # noqa: F811
    """Adding a song, or downloading the playlist, asks the server to keep it. That request must not outlive the place in the playlist, and
    letting go of it must not stop the song from being fetched."""
    client = rig.client
    playlist, mia, (added, downloaded) = _shared_on(rig, "Made Up One", "Made Up Two")
    _add(rig, "mia", playlist, added)
    _add(rig, "nina", playlist, downloaded)
    asked = client.post(f"{V1}/keep/ask", params=creds("mia"), json={"groups": [{"kind": "playlist", "id": playlist}]})
    assert asked.status_code == 200, asked.text
    if fetched_first:
        rig.drain()
        assert _files(client, "mia") == {added, downloaded}

    if how == "taken out":
        assert client.delete(f"{V1}/playlists/{playlist}/people/{mia}", params=creds("nina")).json()["removed"] is True
    elif how == "left":
        assert client.delete(f"{V1}/playlists/{playlist}", params=creds("mia")).json()["changed"] is True
    else:
        assert client.delete(f"{V1}/playlists/{playlist}", params=creds("nina")).json()["changed"] is True
    assert _asked_for_by(rig, added) | _asked_for_by(rig, downloaded) <= {"nina"}
    rig.drain()

    assert _files(client, "mia") == set()
    assert rig.file_of(added, "nina") is not None and rig.file_of(downloaded, "nina") is not None


def test_a_request_for_a_song_taken_out_long_ago_shows_a_former_member_nothing(rig: Rig) -> None:  # noqa: F811
    """A removed entry is cleared away after 90 days; after that nothing says the song was ever in the playlist, so the request goes with it."""
    playlist, mia, (added,) = _shared_on(rig, "Made Up One")
    (entry,) = _add(rig, "mia", playlist, added)
    rig.drain()
    gone = rig.client.request("DELETE", f"{V1}/playlists/{playlist}/entries", params=creds("nina"), json={"entryIds": [entry]})
    assert gone.status_code == 200
    TombstonePurge(rig.svc.db, clock=lambda: now_ms() + 91 * 24 * 3600 * 1000).run_once()
    assert rig.client.delete(f"{V1}/playlists/{playlist}/people/{mia}", params=creds("nina")).json()["removed"] is True

    assert _files(rig.client, "mia") == set()


def test_a_playlist_somebody_is_not_in_any_more_does_not_feed_their_suggestions(db: Database) -> None:
    ref = make_ref(db, 1)
    playlist = new_id("pl")
    with db.tx() as conn:
        maker, friend = _person(conn, "nina"), _person(conn, "mia")
        library.create_playlist(conn, maker, playlist, "Road trip")
        sharing.join(conn, friend, sharing.create_invite(conn, maker, playlist)["code"])
        library.add_entries(conn, friend, playlist, [{"ref": ref}])
    with db.read() as conn:
        assert taste.profile(conn, friend, now_ms(), taste.Hidden()).artists, "while in it, what they added says what they like"
    with db.tx() as conn:
        library.remove_member(conn, maker, playlist, friend)
    with db.read() as conn:
        assert not taste.profile(conn, friend, now_ms(), taste.Hidden()).artists


def test_a_link_that_still_works_is_never_dropped_to_make_room_for_another(db: Database) -> None:
    playlist = new_id("pl")
    with db.tx() as conn:
        maker, friend = _person(conn, "nina"), _person(conn, "mia")
        library.create_playlist(conn, maker, playlist, "Road trip")
        first = sharing.create_invite(conn, maker, playlist)["code"]
        for _ in range(sharing.MAX_LIVE_INVITES - 1):
            sharing.create_invite(conn, maker, playlist)
    # One more than the playlist keeps: whatever the server answers, the first link must go on working.
    with suppress(ApiError), db.tx() as conn:
        sharing.create_invite(conn, maker, playlist)
    with db.tx() as conn:
        assert sharing.join(conn, friend, first)[1] is True
    with pytest.raises(ApiError) as refused, db.tx() as conn:
        sharing.create_invite(conn, maker, playlist)
    assert refused.value.code == "conflict", "the maker is told, not given a link at another's cost"
