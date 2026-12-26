"""The page a password link opens (docs/32 AC-6, W-10, P3-16): public, so what matters is what a stranger can do with it and what it leaves behind."""

# ruff: noqa: F811  (pytest fixtures are imported and then named as parameters)

from __future__ import annotations

import logging
from typing import Any

import pytest

from tests.test_accounts import V1, Rig, creds, rig  # noqa: F401  (the fixture)

PASSWORD = "a brand new one"


def link(rig: Rig) -> str:
    nina = rig.person_of("nina")["id"]
    made = rig.client.post(f"{V1}/people/{nina}/reset", params=creds("marwa"))
    assert made.status_code == 201, made.text
    return str(made.json()["reset"]["code"])


def send(rig: Rig, code: str, password: str, again: str | None = None) -> Any:
    return rig.client.post(f"/encore/reset/{code}", data={"password": password, "again": password if again is None else again})


def test_the_link_sets_a_new_password_once_and_signs_the_devices_out(rig: Rig, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="encore_server")
    phone = rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina", "deviceName": "Phone"})
    token = phone.json()["deviceToken"]
    code = link(rig)

    # looking twice spends nothing, and neither does a password the server will not take
    for _ in range(2):
        page = rig.client.get(f"/encore/reset/{code}")
        assert page.status_code == 200 and '<form method="post">' in page.text
        assert "form-action 'self'" in page.headers["content-security-policy"]
    assert send(rig, code, PASSWORD, "something else").status_code == 400
    assert send(rig, code, "short").status_code == 400
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(token)).status_code == 200

    done = send(rig, code, PASSWORD)

    assert done.status_code == 200 and "Your password is changed" in done.text, done.text
    assert rig.admin.passwords[-1] == ("nina", PASSWORD)
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(token)).status_code == 401
    assert send(rig, code, "yet another one").status_code == 404
    ours = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("encore_server"))
    assert code not in ours and PASSWORD not in ours


def test_an_oversized_form_is_not_read_and_spends_nothing(rig: Rig) -> None:
    code = link(rig)

    assert send(rig, code, "x" * 9000).status_code == 400
    assert rig.admin.passwords == []
    assert rig.client.get(f"/encore/reset/{code}").status_code == 200


def test_every_dead_link_gets_the_very_same_page(rig: Rig) -> None:
    replaced = link(rig)
    locked = link(rig)
    nina = rig.person_of("nina")["id"]
    assert rig.client.patch(f"{V1}/people/{nina}", params=creds("marwa"), json={"locked": True}).status_code == 200

    dead = [rig.client.get(f"/encore/reset/{c}") for c in (replaced, locked, "AAAA-BBBB-CCCC", "x")]
    dead.append(send(rig, locked, PASSWORD, "not the same"))

    assert {(a.status_code, a.content) for a in dead} == {(404, dead[0].content)}
    assert rig.admin.passwords == []
