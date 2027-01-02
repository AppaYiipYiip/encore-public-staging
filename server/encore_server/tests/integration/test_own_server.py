"""P3-11 against a real Navidrome: a music server with accounts and songs of its own is connected, and is the same afterwards."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import Any

import pytest

from encore_server import own_server
from encore_server.navidrome import NavidromeClient
from encore_server.navidrome_admin import NavidromeAdmin, ReadOnlyMusicServer
from tests.integration.conftest import MUSIC, URL, make_audio, scan_and_wait

pytestmark = pytest.mark.integration


def accounts_of_the_server(admin: NavidromeAdmin) -> list[tuple[Any, ...]]:
    return sorted((u.get("id"), u.get("userName"), u.get("name"), u.get("isAdmin"), u.get("updatedAt")) for u in admin.users())


def test_a_real_music_server_is_checked_and_connected_without_being_changed(
    accounts: dict[str, str], navidrome: NavidromeClient, tmp_path: Path
) -> None:
    word = secrets.token_hex(3)
    make_audio(MUSIC / f"Zxqv own {word}" / "One.opus", title=f"Zxqv Own {word}", artist=f"Zxqv Own Artist {word}")
    (MUSIC / "Encore").mkdir(exist_ok=True)
    scan_and_wait(navidrome)
    theirs = NavidromeAdmin(URL, accounts["admin"], accounts["admin_pw"])
    before = accounts_of_the_server(theirs)

    report, what = own_server.check(URL, accounts["admin"], accounts["admin_pw"], MUSIC, container=False)

    assert report.url == URL and report.user == accounts["admin"]
    assert report.songs is not None and report.songs >= 1
    assert own_server.health(what) == "ok"
    assert own_server.health(own_server.Stored(what.url, what.user, "not-the-password")) == "password-changed"
    read_only = NavidromeAdmin(URL, accounts["admin"], accounts["admin_pw"], read_only=True)
    with pytest.raises(ReadOnlyMusicServer):
        read_only.create_user(f"new-{word}", "New", secrets.token_urlsafe(12))
    account = read_only.sign_in(accounts["admin"], accounts["admin_pw"])
    assert account is not None and account["isAdmin"] is True and account["username"] == accounts["admin"]
    assert read_only.sign_in(accounts["admin"], "no") is None
    assert accounts_of_the_server(theirs) == before, "nothing on their server changed"

    # The folder is really checked: another folder than the one the music server reads is refused.
    elsewhere = tmp_path / "elsewhere"
    (elsewhere / "Encore").mkdir(parents=True)
    with pytest.raises(own_server.OwnServerError, match="same folder"):
        own_server.check(URL, accounts["admin"], accounts["admin_pw"], elsewhere, container=False)
