"""The one privacy-preserving conclusion shown in Home and ``encore status`` (P3-34)."""

from __future__ import annotations

from encore_server.peer_visibility import summarize


def test_two_devices_seen_as_the_servers_own_address_warn_without_keeping_an_address() -> None:
    answer = summarize(["own", "own", "other"])

    assert answer.state == "hidden" and "same device" in answer.detail and "guesser" in answer.detail
    assert "slowed" in answer.detail and "long passwords" in answer.detail
    assert "two signed-in devices" not in answer.sentence.lower()
    assert "172." not in answer.sentence and "203." not in answer.sentence


def test_two_other_classes_do_not_claim_the_two_devices_had_different_addresses() -> None:
    answer = summarize(["other", "other"])

    assert answer.state == "other" and "same source" in answer.detail
    assert "different" not in answer.sentence and "keep" in answer.sentence


def test_one_of_each_or_unknown_is_too_early_to_make_a_claim() -> None:
    assert summarize(["own", "other"]).state == "too-early"
    answer = summarize(["unknown", "unknown"])
    assert answer.state == "too-early" and "could not tell yet" in answer.detail
