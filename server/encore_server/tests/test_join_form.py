"""The invitation page lets a person choose a name and password and land signed in (P2-10, docs/32 AC-2).

The password-reset page (PR #349) is the pattern: a live link shows a form, looking spends nothing, a dead link is one page.
An invitation never makes an owner, the code never reaches a log, and holding an old or guessed link does not open an account.
"""

# ruff: noqa: F811  (pytest fixtures are imported and then named as parameters)

from __future__ import annotations

import json
import logging
import re
from typing import Any

import pytest

from tests.test_accounts import V1, Rig, creds, rig  # noqa: F401
from tests.test_join_page import join_url

PASSWORD = "correct horse"
HANDOFF = re.compile(r"sessionStorage\.setItem\('encore\.join\.handoff',(\{.*?\})\);")


def send(rig: Rig, code: str, username: str = "sara", password: str = PASSWORD, again: str | None = None) -> Any:
    return rig.client.post(
        join_url(code),
        data={"username": username, "password": password, "again": password if again is None else again},
    )


def token_of(page: str) -> str:
    found = HANDOFF.search(page)
    assert found, page
    return str(json.loads(found.group(1))["token"])


def test_a_live_invitation_page_asks_for_a_name_and_a_password(rig: Rig) -> None:
    page = rig.client.get(join_url(rig.invite()["code"]))

    assert page.status_code == 200
    assert '<form method="post">' in page.text
    assert 'name="username"' in page.text and 'name="password"' in page.text
    assert "form-action 'self'" in page.headers["content-security-policy"]


def test_the_invitation_page_makes_the_account_and_lands_the_person_signed_in(rig: Rig, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="encore_server")
    code = rig.invite()["code"]

    looking = rig.client.get(join_url(code))
    refused = send(rig, code, password=PASSWORD, again="something else")
    short = send(rig, code, password="short")

    assert looking.status_code == 200
    assert refused.status_code == 400 and short.status_code == 400
    assert rig.admin.created == [], "looking and a refused password spend nothing"

    done = send(rig, code)

    assert done.status_code == 200, done.text
    assert rig.admin.created == ["sara"]
    token = token_of(done.text)
    me = rig.client.get(f"{V1}/me", headers=rig.bearer(token))
    assert me.status_code == 200 and me.json()["username"] == "sara" and me.json()["role"] == "member"
    assert send(rig, code, username="other").status_code == 404, "one person, one invitation"
    ours = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("encore_server"))
    assert code not in ours and PASSWORD not in ours and token not in ours


def test_an_invitation_never_makes_an_owner(rig: Rig) -> None:
    """AC-3: an invitation never grants admin."""
    made = rig.invite(role="owner")
    assert made["role"] == "member"

    joined = rig.join(made["code"], username="alex")

    assert joined.status_code == 201
    assert joined.json()["person"]["role"] == "member"


def test_the_invitation_form_post_is_rate_limited_per_address(rig: Rig) -> None:
    code = rig.invite()["code"]
    statuses = [send(rig, "AAAA-BBBB-CCCC").status_code for _ in range(12)]

    assert statuses[:10] == [404] * 10 and statuses[10] == 429
    assert send(rig, code).status_code == 429, "a live invitation is not spent while the address is slowed"
    assert rig.admin.created == []


def test_every_dead_invitation_form_gets_the_very_same_page(rig: Rig) -> None:
    used = rig.invite()["code"]
    assert send(rig, used).status_code == 200
    dead = [rig.client.get(join_url(c)) for c in (used, "AAAA-BBBB-CCCC", "x")]
    dead.append(send(rig, used, username="other"))

    assert {(a.status_code, a.content) for a in dead} == {(404, dead[0].content)}
