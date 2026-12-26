from __future__ import annotations

import json

import pytest

from encore_server import discovery


def test_the_local_announcement_has_only_the_public_server_name_and_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(discovery, "_lan_addresses", lambda: [b"\xc0\xa8\x01\x2c"])

    info = discovery._info(
        14533,
        "Maple home",
        lambda _url: json.dumps({"serverId": "A1B2C3D4E5F6G7H8", "name": "Maple home", "serverTime": 1}).encode(),
    )

    assert info.type == "_encore._tcp.local."
    assert info.port == 14533
    assert info.properties == {
        b"id": b"A1B2C3D4E5F6G7H8",
        b"name": b"Maple home",
        b"api": b"1",
    }
    assert not any(key in info.properties for key in (b"url", b"address", b"user", b"token"))
