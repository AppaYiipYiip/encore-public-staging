from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from encore_server.ids import new_id
from tests.conftest import FakeVerifier, creds, resolve, song

V1 = "/encore/api/v1"


def sign_in(client: TestClient, user: str = "marwa", device: str = "Pixel") -> dict[str, str]:
    """A device token, the way the app gets one: with the music server's login, once."""
    response = client.post(f"{V1}/auth/login", json={"username": user, "password": f"pw-{user}", "deviceName": device})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['deviceToken']}"}


class TestInfoAndErrors:
    def test_the_server_says_what_it_is_without_a_login(self, client: TestClient) -> None:
        body = client.get(f"{V1}/info").json()
        assert body["apiVersion"] == "1.0" and body["name"] == "My music server"
        assert {"library", "playback", "live"} <= set(body["features"])
        assert abs(body["serverTime"] - __import__("time").time() * 1000) < 5000

    def test_the_app_is_told_that_a_playlist_keeps_its_description(self, client: TestClient) -> None:
        """`playlist-edit` is what an app reads to show the DESCRIPTION field: without it (a server from
        before the comment) it shows the name only, so a text is never typed where it cannot be kept."""
        assert "playlist-edit" in client.get(f"{V1}/info").json()["features"]

    def test_every_error_has_the_one_shape(self, client: TestClient) -> None:
        response = client.get(f"{V1}/library/changes")
        assert response.status_code == 401
        error = response.json()["error"]
        # `requestId` (P1-19) is additive: every answer of a request names the request, so a phone can show the id and `encore logs` holds the same one.
        assert set(error) == {"code", "message", "retryable", "retryAfterMs", "details", "requestId"}
        assert error["requestId"] == response.headers["x-request-id"]
        assert error["code"] == "unauthorized" and error["retryable"] is False

    def test_a_body_that_is_not_json_is_a_validation_error_not_a_crash(self, client: TestClient) -> None:
        response = client.post(
            f"{V1}/refs/resolve", params=creds("marwa"), content=b"{not json", headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 400 and response.json()["error"]["code"] == "validation"

    def test_an_unknown_route_does_not_leak_anything(self, client: TestClient) -> None:
        assert client.get(f"{V1}/nothing-here").status_code == 404


class TestSigningIn:
    def test_the_music_servers_login_works_as_it_does_today(self, client: TestClient) -> None:
        """AC-4: a login that already exists in the music server works as it does today, with its role."""
        assert client.get(f"{V1}/me", params=creds("marwa")).json()["role"] == "owner"
        assert client.get(f"{V1}/me", params=creds("nina")).json()["role"] == "member"

    def test_a_wrong_password_is_refused(self, client: TestClient) -> None:
        response = client.get(f"{V1}/me", params=creds("marwa", "wrong"))
        assert response.status_code == 401 and response.json()["error"]["code"] == "unauthorized"

    def test_signing_in_gives_a_device_token_and_never_stores_the_password(self, client: TestClient, tmp_path) -> None:  # type: ignore[no-untyped-def]
        """AC-20: signing in makes the person active with a device token of their own; the password is never stored."""
        response = client.post(f"{V1}/auth/login", json={"username": "marwa", "password": "pw-marwa", "deviceName": "Pixel 8"})
        body = response.json()
        assert response.status_code == 200 and body["deviceToken"].startswith("ed_")
        assert body["person"]["role"] == "owner"
        stored = (tmp_path / "data" / "encore.db").read_bytes()
        assert b"pw-marwa" not in stored and body["deviceToken"].encode() not in stored, "only a hash of the token is kept"

    def test_a_wrong_password_at_sign_in_is_a_plain_sentence(self, client: TestClient) -> None:
        response = client.post(f"{V1}/auth/login", json={"username": "marwa", "password": "nope"})
        assert response.status_code == 401
        assert "password was not accepted" in response.json()["error"]["message"]

    def test_the_device_token_works_without_asking_the_music_server_again(
        self, client: TestClient, verifier: FakeVerifier
    ) -> None:
        headers = sign_in(client)
        checks = verifier.checks
        assert client.get(f"{V1}/me", headers=headers).json()["username"] == "marwa"
        assert verifier.checks == checks

    def test_the_music_servers_answer_is_remembered_for_ten_minutes(self) -> None:
        from encore_server.auth import NavidromeVerifier, subsonic_token

        calls: list[str] = []

        class Http:
            def get(self, url, params):  # type: ignore[no-untyped-def]
                calls.append(url)

                class Response:
                    status_code = 200

                    def json(self_inner):  # type: ignore[no-untyped-def]
                        return {"subsonic-response": {"status": "ok"}}

                return Response()

        now = [0.0]
        verifier = NavidromeVerifier("http://nd", client=Http(), ttl=600, clock=lambda: now[0])  # type: ignore[arg-type]
        token = subsonic_token("pw", "salt1234")
        assert verifier.verify("marwa", token, "salt1234") and verifier.verify("marwa", token, "salt1234")
        assert len(calls) == 1
        now[0] = 601
        verifier.verify("marwa", token, "salt1234")
        assert len(calls) == 2

    def test_signing_out_ends_that_device_only(self, client: TestClient) -> None:
        phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
        assert client.post(f"{V1}/auth/logout", headers=phone).status_code == 200
        assert client.get(f"{V1}/me", headers=phone).status_code == 401
        assert client.get(f"{V1}/me", headers=tablet).status_code == 200

    def test_dv_2_the_app_signs_its_device_out_with_its_normal_login_and_its_device_header(self, client: TestClient) -> None:
        # The app asks for everything with the music server's login (`u`, `t`, `s`) and `X-Encore-Device`; only the live channel holds the device token.
        phone = sign_in(client, "marwa", "Phone")
        phone_id = client.get(f"{V1}/me/devices", headers=phone).json()["items"][0]["id"]
        assert client.post(f"{V1}/auth/logout", params=creds("marwa"), headers={"X-Encore-Device": phone_id}).status_code == 200
        assert client.get(f"{V1}/me", headers=phone).status_code == 401

    def test_dv_2_signing_out_never_ends_somebody_elses_device(self, client: TestClient) -> None:
        sign_in(client, "marwa", "Phone")
        hers = sign_in(client, "nina", "Her phone")
        her_id = client.get(f"{V1}/me/devices", headers=hers).json()["items"][0]["id"]
        # Marwa's own login with Nina's device id in the header: nothing of Nina's is touched.
        assert client.post(f"{V1}/auth/logout", params=creds("marwa"), headers={"X-Encore-Device": her_id}).status_code == 200
        assert client.get(f"{V1}/me", headers=hers).status_code == 200

    def test_a_person_sees_their_devices_and_can_revoke_one(self, client: TestClient) -> None:
        phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
        items = client.get(f"{V1}/me/devices", headers=phone).json()["items"]
        assert {d["name"] for d in items} == {"Phone", "Tablet"}
        assert [d["name"] for d in items if d["thisDevice"]] == ["Phone"]
        tablet_id = next(d["id"] for d in items if d["name"] == "Tablet")
        assert client.delete(f"{V1}/me/devices/{tablet_id}", headers=phone).status_code == 200
        assert client.get(f"{V1}/me", headers=tablet).status_code == 401

    def test_nobody_revokes_somebody_elses_device(self, client: TestClient) -> None:
        mine, hers = sign_in(client, "marwa"), sign_in(client, "nina", "Her phone")
        her_id = client.get(f"{V1}/me/devices", headers=hers).json()["items"][0]["id"]
        client.delete(f"{V1}/me/devices/{her_id}", headers=mine)
        assert client.get(f"{V1}/me", headers=hers).status_code == 200


class TestSongRefs:
    def test_two_people_describing_the_same_song_get_the_same_ref(self, client: TestClient) -> None:
        a = resolve(client, "marwa", song())[0]
        b = resolve(client, "nina", song(title="weird fishes / arpeggi", durationMs=319000))[0]
        assert a["id"] == b["id"]

    def test_a_ref_can_be_read_back(self, client: TestClient) -> None:
        ref = resolve(client, "marwa", song(videoId="bgsmr7t8zGE"))[0]
        body = client.get(f"{V1}/refs/{ref['id']}", params=creds("nina")).json()
        assert body["title"] == "Weird Fishes / Arpeggi" and body["videoId"] == "bgsmr7t8zGE"

    def test_an_unknown_ref_is_not_found_in_words(self, client: TestClient) -> None:
        response = client.get(f"{V1}/refs/sr_00000000000000000000000000", params=creds("marwa"))
        assert response.status_code == 404 and response.json()["error"]["code"] == "not_found"

    def test_a_list_of_songs_that_is_empty_or_huge_is_refused(self, client: TestClient) -> None:
        assert client.post(f"{V1}/refs/resolve", params=creds("marwa"), json={"songs": []}).status_code == 400
        assert client.post(f"{V1}/refs/resolve", params=creds("marwa"), json={"songs": [song()] * 501}).status_code == 400

    def test_a_queue_lookup_is_bounded_and_names_survivors_once(self, client: TestClient) -> None:
        survivor = resolve(client, "marwa", song())[0]["id"]
        old = "sr_" + "0" * 26
        with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
            conn.execute(
                "INSERT INTO ref_merge (old_id, into_id, at) VALUES (?,?,?)",
                (old, survivor, 1),
            )
        answer = client.post(
            f"{V1}/refs/lookup",
            params=creds("marwa"),
            json={"ids": [old, survivor, "sr_" + "1" * 26]},
        ).json()
        assert [item["id"] for item in answer["items"]] == [survivor]
        assert client.post(f"{V1}/refs/lookup", params=creds("marwa"), json={"ids": []}).status_code == 400
        assert (
            client.post(
                f"{V1}/refs/lookup",
                params=creds("marwa"),
                json={"ids": [survivor] * 101},
            ).status_code
            == 400
        )


class TestTheLibrary:
    def test_a_like_shows_up_in_the_changes_and_not_for_somebody_else(self, client: TestClient) -> None:
        ref = resolve(client, "marwa", song())[0]["id"]
        assert client.put(f"{V1}/likes/{ref}", params=creds("marwa")).json()["changed"] is True

        mine = client.get(f"{V1}/library/changes", params={**creds("marwa"), "since": "0"}).json()
        hers = client.get(f"{V1}/library/changes", params={**creds("nina"), "since": "0"}).json()
        assert [like["ref"] for like in mine["likes"]] == [ref] and [r["id"] for r in mine["refs"]] == [ref]
        assert hers["likes"] == []

    def test_liking_twice_and_unliking_what_was_not_liked_are_harmless(self, client: TestClient) -> None:
        ref = resolve(client, "marwa", song())[0]["id"]
        assert client.put(f"{V1}/likes/{ref}", params=creds("marwa")).json()["changed"] is True
        assert client.put(f"{V1}/likes/{ref}", params=creds("marwa")).json()["changed"] is False
        assert client.delete(f"{V1}/likes/{ref}", params=creds("marwa")).json()["changed"] is True
        assert client.delete(f"{V1}/likes/{ref}", params=creds("marwa")).json()["changed"] is False

    def test_a_cursor_is_the_way_to_ask_for_only_what_is_new(self, client: TestClient) -> None:
        a, b = (r["id"] for r in resolve(client, "marwa", song(), song("Reckoner")))
        client.put(f"{V1}/likes/{a}", params=creds("marwa"))
        first = client.get(f"{V1}/library/changes", params={**creds("marwa"), "since": "0"}).json()
        client.put(f"{V1}/likes/{b}", params=creds("marwa"))
        second = client.get(f"{V1}/library/changes", params={**creds("marwa"), "since": first["cursor"]}).json()
        assert [like["ref"] for like in second["likes"]] == [b]

    def test_a_cursor_that_is_not_a_number_is_a_validation_error(self, client: TestClient) -> None:
        assert client.get(f"{V1}/library/changes", params={**creds("marwa"), "since": "abc"}).status_code == 400

    def test_a_cursor_past_the_database_range_is_held_not_a_500(self, client: TestClient) -> None:
        response = client.get(f"{V1}/library/changes", params={**creds("marwa"), "since": str(2**63)})
        assert response.status_code == 200, response.text

    def test_a_playlist_from_start_to_finish(self, client: TestClient) -> None:
        who = creds("marwa")
        refs = [r["id"] for r in resolve(client, "marwa", song(), song("Reckoner"), song("Nude"))]
        pl = new_id("pl")
        assert client.post(f"{V1}/playlists", params=who, json={"id": pl, "name": "Radiohead"}).status_code == 201
        added = client.post(f"{V1}/playlists/{pl}/entries", params=who, json={"songs": [{"ref": r} for r in refs]}).json()[
            "added"
        ]
        assert len(added) == 3

        body = client.get(f"{V1}/playlists/{pl}", params=who).json()
        assert [e["ref"] for e in body["entries"]] == refs

        client.put(f"{V1}/playlists/{pl}/order", params=who, json={"entryIds": list(reversed(added))})
        client.patch(f"{V1}/playlists/{pl}", params=who, json={"name": "In Rainbows"})
        client.request("DELETE", f"{V1}/playlists/{pl}/entries", params=who, json={"entryIds": [added[0]]})

        body = client.get(f"{V1}/playlists/{pl}", params=who).json()
        assert body["name"] == "In Rainbows"
        assert [e["ref"] for e in body["entries"]] == [refs[2], refs[1]]

        assert client.delete(f"{V1}/playlists/{pl}", params=who).json()["changed"] is True
        assert client.get(f"{V1}/playlists/{pl}", params=who).status_code == 404
        assert client.get(f"{V1}/playlists", params=who).json()["items"] == []

    def test_a_playlist_create_that_is_retried_after_a_lost_answer_is_one_playlist(self, client: TestClient) -> None:
        who, pl = creds("marwa"), new_id("pl")
        client.post(f"{V1}/playlists", params=who, json={"id": pl, "name": "Road trip"})
        client.post(f"{V1}/playlists", params=who, json={"id": pl, "name": "Road trip"})
        assert len(client.get(f"{V1}/playlists", params=who).json()["items"]) == 1

    def test_somebody_elses_playlist_is_not_found(self, client: TestClient) -> None:
        pl = new_id("pl")
        client.post(f"{V1}/playlists", params=creds("marwa"), json={"id": pl, "name": "Mine"})
        assert client.get(f"{V1}/playlists/{pl}", params=creds("nina")).status_code == 404

    def test_a_playlist_export_holds_no_address_and_is_the_owners_only(self, client: TestClient) -> None:
        who = creds("marwa")
        ref = resolve(client, "marwa", song("=Morning, Again"))[0]["id"]
        pl = new_id("pl")
        client.post(f"{V1}/playlists", params=who, json={"id": pl, "name": "صباح"})
        client.post(f"{V1}/playlists/{pl}/entries", params=who, json={"songs": [{"ref": ref}]})

        file = client.get(f"{V1}/playlists/{pl}/export", params=who)
        assert file.status_code == 200 and file.headers["content-type"].startswith("text/csv")
        assert file.text.startswith('title,artist,album,length\r\n"\'=Morning, Again",')
        assert "http" not in file.text and "sig=" not in file.text and ref not in file.text

        assert client.get(f"{V1}/playlists/{pl}/export", params=creds("nina")).status_code == 404
        assert client.get(f"{V1}/playlists/{pl}/export", params={**who, "format": "m3u8"}).status_code == 400

    def test_a_play_that_is_reported_twice_is_one_play(self, client: TestClient) -> None:
        ref = resolve(client, "marwa", song())[0]["id"]
        play = {"id": "01JA0000000000000000000001", "ref": ref, "at": 1_700_000_000_000, "msPlayed": 200000}
        assert client.post(f"{V1}/plays", params=creds("marwa"), json=play).json()["stored"] is True
        assert client.post(f"{V1}/plays", params=creds("marwa"), json=play).json()["stored"] is False

    def test_a_play_stamped_past_the_database_range_is_refused_not_a_500(self, client: TestClient) -> None:
        ref = resolve(client, "marwa", song())[0]["id"]
        play = {"id": "01JA0000000000000000000002", "ref": ref, "at": 2**63, "msPlayed": 200000}

        response = client.post(f"{V1}/plays", params=creds("marwa"), json=play)

        assert response.status_code == 400, response.text

    def test_a_body_nested_too_deep_to_read_is_a_validation_error_not_a_500(self, client: TestClient) -> None:
        response = client.post(f"{V1}/plays", params=creds("marwa"), content=b"[" * 100_000)

        assert response.status_code == 400, response.text

    def test_every_response_carries_the_servers_clock(self, client: TestClient) -> None:
        assert "serverTime" in client.get(f"{V1}/library/changes", params=creds("marwa")).json()


class TestPlayback:
    def refs(self, client: TestClient, n: int) -> list[str]:
        return [r["id"] for r in resolve(client, "marwa", *[song(f"Song {i}", durationMs=100000 + i * 20000) for i in range(n)])]

    def test_a_new_person_has_an_empty_state(self, client: TestClient) -> None:
        answer = client.get(f"{V1}/playback", params=creds("marwa")).json()
        state = answer["state"]
        assert state["ref"] is None and state["rev"] == 0 and state["queue"] == []
        assert isinstance(answer["serverTime"], int)

    def test_what_is_playing_is_kept_and_the_rev_moves_on(self, client: TestClient) -> None:
        headers, queue = sign_in(client), self.refs(client, 3)
        body = {
            "rev": 0,
            "ref": queue[1],
            "positionMs": 151000,
            "queue": queue,
            "index": 1,
            "playing": True,
            "context": "playlist:x",
        }
        first = client.put(f"{V1}/playback", headers=headers, json=body).json()["state"]
        assert (first["rev"], first["ref"], first["positionMs"], first["queue"]) == (1, queue[1], 151000, queue)
        assert client.get(f"{V1}/playback", headers=headers).json()["state"]["positionMs"] == 151000

    def test_a_write_based_on_an_old_rev_is_a_conflict_with_the_current_state(self, client: TestClient) -> None:
        headers, queue = sign_in(client), self.refs(client, 2)
        client.put(f"{V1}/playback", headers=headers, json={"rev": 0, "ref": queue[0], "positionMs": 1000, "playing": False})
        stale = client.put(f"{V1}/playback", headers=headers, json={"rev": 0, "ref": queue[1], "positionMs": 5, "playing": False})
        assert stale.status_code == 409
        error = stale.json()["error"]
        assert error["code"] == "conflict" and error["details"]["state"]["ref"] == queue[0]
        assert isinstance(error["details"]["serverTime"], int)

    def test_an_omitted_queue_stays_and_two_thousand_entries_are_allowed(self, client: TestClient) -> None:
        ref = self.refs(client, 1)[0]
        queue = [ref] * 2000
        first = client.put(
            f"{V1}/playback",
            params=creds("marwa"),
            json={"rev": 0, "ref": ref, "queue": queue},
        ).json()
        assert first["state"]["queue"] == queue and isinstance(first["serverTime"], int)
        second = client.put(
            f"{V1}/playback",
            params=creds("marwa"),
            json={"rev": first["state"]["rev"], "ref": ref, "positionMs": 5},
        ).json()
        assert second["state"]["queue"] == queue
        too_many = client.put(
            f"{V1}/playback",
            params=creds("marwa"),
            json={
                "rev": second["state"]["rev"],
                "ref": ref,
                "queue": queue + [ref],
            },
        )
        assert too_many.status_code == 400

    def test_the_state_needs_to_say_which_revision_it_is_based_on(self, client: TestClient) -> None:
        assert client.put(f"{V1}/playback", params=creds("marwa"), json={"ref": None}).status_code == 400

    def test_a_queue_of_things_that_are_not_songs_is_refused(self, client: TestClient) -> None:
        response = client.put(f"{V1}/playback", params=creds("marwa"), json={"rev": 0, "queue": ["not-a-ref"]})
        assert response.status_code == 400

    def devices(self, client: TestClient, headers: dict[str, str]) -> dict[str, str]:
        return {d["name"]: d["id"] for d in client.get(f"{V1}/me/devices", headers=headers).json()["items"]}

    def claim(self, client: TestClient, headers: dict[str, str], ago_ms: object = None) -> Any:
        body = {} if ago_ms is None else {"json": {"startedAgoMs": ago_ms}}
        return client.post(f"{V1}/playback/claim", headers=headers, **body)  # type: ignore[arg-type]

    def test_a_write_never_moves_the_lease_and_only_the_holder_is_playing(self, client: TestClient) -> None:
        phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
        ref = self.refs(client, 1)[0]
        write = {"rev": 0, "ref": ref, "playing": True}
        a = client.put(f"{V1}/playback", headers=phone, json=write).json()["state"]
        assert a["activeDevice"] is None and a["playing"] is False, "a bookmark from a device that never claimed holds nothing"

        held = self.claim(client, tablet).json()["state"]
        b = client.put(f"{V1}/playback", headers=phone, json=write | {"rev": held["rev"]}).json()["state"]
        assert b["activeDevice"] == self.devices(client, phone)["Tablet"] and b["playing"] is False
        c = client.put(f"{V1}/playback", headers=tablet, json=write | {"rev": b["rev"]}).json()["state"]
        assert c["playing"] is True

    def test_the_newest_start_holds_the_lease(self, client: TestClient) -> None:
        phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
        devices = self.devices(client, phone)
        assert self.claim(client, phone).json()["claimed"] is True
        late = self.claim(client, tablet, 60_000).json()
        assert late["claimed"] is False and late["state"]["activeDevice"] == devices["Phone"], "an older start takes nothing"
        now = self.claim(client, tablet).json()
        assert now["claimed"] is True and now["state"]["activeDevice"] == devices["Tablet"]
        assert now["state"]["activeDeviceName"] == "Tablet" and isinstance(now["serverTime"], int)
        resumed = self.claim(client, phone, 5 * 60_000).json()
        assert resumed["claimed"] is False and resumed["state"]["activeDevice"] == devices["Tablet"]

    def test_a_claim_keeps_the_place_and_a_holder_claiming_nothing_new_changes_nothing(self, client: TestClient) -> None:
        phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
        ref = self.refs(client, 1)[0]
        saved = client.put(f"{V1}/playback", headers=phone, json={"rev": 0, "ref": ref, "positionMs": 5_000}).json()["state"]
        taken = self.claim(client, tablet).json()["state"]
        assert (taken["positionMs"], taken["updatedAt"], taken["rev"]) == (5_000, saved["updatedAt"], saved["rev"] + 1)
        again = self.claim(client, tablet, 60_000).json()
        assert again["claimed"] is True and again["state"]["rev"] == taken["rev"]

    def test_a_signed_out_holder_is_nobody(self, client: TestClient) -> None:
        phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
        self.claim(client, phone)
        assert client.delete(f"{V1}/me/devices/{self.devices(client, tablet)['Phone']}", headers=tablet).status_code == 200
        state = client.get(f"{V1}/playback", headers=tablet).json()["state"]
        assert state["activeDevice"] is None and state["activeDeviceName"] is None
        assert self.claim(client, tablet, 60_000).json()["claimed"] is True

    @pytest.mark.parametrize("ago", [-1, "5", True, 1.5])
    def test_a_claim_with_a_start_that_is_no_age_is_refused(self, client: TestClient, ago: object) -> None:
        assert self.claim(client, sign_in(client, device="Phone"), ago).status_code == 400

    def test_only_this_persons_signed_in_device_can_claim(self, client: TestClient) -> None:
        """The app signs its calls with the music server's login and names its device in a header: the header alone proves nothing."""
        phone = sign_in(client, device="Phone")
        sign_in(client, device="Old phone")
        hers = sign_in(client, "nina", "Her phone")
        devices = self.devices(client, phone)
        her_device = self.devices(client, hers)["Her phone"]
        self.claim(client, phone)
        assert client.delete(f"{V1}/me/devices/{devices['Old phone']}", headers=phone).status_code == 200
        for named in (devices["Old phone"], her_device, "dv_" + "0" * 26):
            answer = client.post(f"{V1}/playback/claim", params=creds("marwa"), headers={"X-Encore-Device": named})
            assert answer.status_code == 400, (named, answer.text)
        state = client.get(f"{V1}/playback", headers=phone).json()["state"]
        assert state["activeDevice"] == devices["Phone"]

    def test_two_people_never_take_from_each_other(self, client: TestClient) -> None:
        hers, his = sign_in(client, "nina", "Her phone"), sign_in(client, "marwa", "His phone")
        assert self.claim(client, hers).json()["claimed"] is True
        assert self.claim(client, his).json()["claimed"] is True
        assert client.get(f"{V1}/playback", headers=hers).json()["state"]["activeDeviceName"] == "Her phone"
        assert client.get(f"{V1}/playback", headers=his).json()["state"]["activeDeviceName"] == "His phone"

    def test_claiming_playback_makes_this_device_the_one(self, client: TestClient) -> None:
        phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
        devices = self.devices(client, phone)
        assert self.claim(client, phone).json()["state"]["activeDevice"] == devices["Phone"]
        assert self.claim(client, tablet).json()["state"]["activeDevice"] == devices["Tablet"]

    def test_claiming_needs_a_device_token(self, client: TestClient) -> None:
        assert client.post(f"{V1}/playback/claim", params=creds("marwa")).status_code == 400

    def test_each_person_has_their_own_state(self, client: TestClient) -> None:
        queue = self.refs(client, 1)
        client.put(f"{V1}/playback", params=creds("marwa"), json={"rev": 0, "ref": queue[0], "positionMs": 99})
        assert client.get(f"{V1}/playback", params=creds("nina")).json()["state"]["ref"] is None


class TestTheLiveChannel:
    def connect(self, client: TestClient, headers: dict[str, str]):  # type: ignore[no-untyped-def]
        token = headers["Authorization"].split()[1]
        ws = client.websocket_connect("/encore/live")
        socket = ws.__enter__()
        socket.send_json({"type": "auth", "token": token})
        hello = socket.receive_json()
        assert hello["type"] == "hello"
        return ws, socket

    def test_a_device_hears_about_a_change_made_on_another_device(self, client: TestClient) -> None:
        phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
        ref = resolve(client, "marwa", song())[0]["id"]
        ws, socket = self.connect(client, tablet)
        try:
            client.put(f"{V1}/likes/{ref}", headers=phone)
            event = socket.receive_json()
        finally:
            ws.__exit__(None, None, None)
        assert event["type"] == "library.changed" and int(event["cursor"]) >= 1

    def test_the_device_that_made_the_change_is_not_told(self, client: TestClient) -> None:
        phone = sign_in(client, device="Phone")
        ref = resolve(client, "marwa", song())[0]["id"]
        ws, socket = self.connect(client, phone)
        try:
            client.put(f"{V1}/likes/{ref}", headers=phone)
            client.put(f"{V1}/likes/{resolve(client, 'marwa', song('Other'))[0]['id']}", headers=sign_in(client, device="Third"))
            event = socket.receive_json()
        finally:
            ws.__exit__(None, None, None)
        # the first event this device sees is about the third device's like, not its own
        assert event["type"] == "library.changed" and int(event["cursor"]) == 2

    def test_nobody_hears_about_somebody_elses_library(self, client: TestClient) -> None:
        hers = sign_in(client, "nina", "Her phone")
        ref = resolve(client, "marwa", song())[0]["id"]
        ws, socket = self.connect(client, hers)
        try:
            client.put(f"{V1}/likes/{ref}", params=creds("marwa"))
            client.put(f"{V1}/playback", params=creds("nina"), json={"rev": 0, "ref": ref, "playing": False})
            event = socket.receive_json()
        finally:
            ws.__exit__(None, None, None)
        assert event["type"] == "playback.changed", "her own device was told of her playback, never of his likes"

    def test_the_device_that_is_taken_over_from_is_told_who_took_it(self, client: TestClient) -> None:
        phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
        assert client.post(f"{V1}/playback/claim", headers=phone).status_code == 200
        devices = {d["name"]: d["id"] for d in client.get(f"{V1}/me/devices", headers=phone).json()["items"]}
        ws, socket = self.connect(client, phone)
        try:
            client.post(f"{V1}/playback/claim", headers=tablet)
            seen = {event["type"]: event for event in (socket.receive_json(), socket.receive_json())}
        finally:
            ws.__exit__(None, None, None)
        assert set(seen) == {"playback.changed", "device.takeover"}
        assert seen["device.takeover"] == {"type": "device.takeover", "by": devices["Tablet"], "name": "Tablet"}

    def test_a_socket_that_does_not_sign_in_is_closed(self, client: TestClient) -> None:
        import pytest
        from starlette.websockets import WebSocketDisconnect

        with client.websocket_connect("/encore/live") as socket:
            socket.send_json({"type": "auth", "token": "ed_nonsense"})
            with pytest.raises(WebSocketDisconnect) as caught:
                socket.receive_json()
        assert caught.value.code == 4401
