"""P3-34 slice 2d: wrong guesses are counted when the music server has answered, so a burst of concurrent ones used to pass the limit before any was counted.

`LoginGuard.refuse` looks at the wrong answers counted so far, and `failed` counts one only after the music server answered. N distinct logins sent at once all look at zero. A login that is about to be
checked therefore reserves a slot (`LoginGuard.begin`): a ceiling on distinct credentials in flight for a name from an address, an address and a name. Repeated calls with one credential share its
slot; all slots are returned when their checks finish, and a later reservation drops one abandoned for ninety seconds.
"""

from __future__ import annotations

import asyncio
import threading

import pytest

from encore_server.accounts import Attempt, Limiter, LoginGuard
from encore_server.errors import ApiError
from encore_server.gateway import AttemptHolder


def begin(guard: LoginGuard, name: str = "marwa", address: str = "10.0.0.1", credential: str = "token") -> Attempt:
    """A distinct credential as the music server sees it: same token and salt means a repeat, a new token means a new guess."""
    return guard.begin(name, address, credential, "salt")


def test_the_limiter_counts_distinct_credentials_that_are_in_flight_and_gives_them_back() -> None:
    limiter = Limiter()

    first = limiter.reserve("k", "one", 2)
    repeated = limiter.reserve("k", "one", 2)
    second = limiter.reserve("k", "two", 2)

    assert first is not None and repeated is not None and second is not None
    assert limiter.in_flight() == 2, "the repeated request shares its credential's slot"
    assert limiter.reserve("k", "three", 2) is None, "two distinct credentials are at the ceiling"
    limiter.release(first)
    assert limiter.in_flight() == 2, "the second caller still holds the shared slot"
    limiter.release(repeated)
    assert limiter.reserve("k", "three", 2) is not None, "one was given back"


def test_a_slot_expired_after_a_cancelled_worker_is_freed_without_an_old_handle_releasing_its_replacement() -> None:
    clock = [1000.0]
    limiter = Limiter(clock=lambda: clock[0])
    abandoned = limiter.reserve("k", "credential", 1)

    assert abandoned is not None
    clock[0] += Limiter.IN_FLIGHT_TTL_S + 1
    replacement = limiter.reserve("k", "credential", 1)

    assert replacement is not None and limiter.in_flight() == 1, "the next reservation drops the dead worker's old slot"
    limiter.release(abandoned)
    assert limiter.in_flight() == 1, "an old handle must not release the newer credential reservation"
    limiter.release(replacement)
    assert limiter.in_flight() == 0


def test_a_late_worker_put_into_a_cancelled_requests_holder_releases_its_slot() -> None:
    """The route creates its holder before awaiting the worker. Cancelling that await must not leave the worker's later reservation behind."""

    async def scenario() -> None:
        limiter = Limiter()
        guard = LoginGuard(limiter)
        holder = AttemptHolder()
        reserved, let_worker_return, finished = threading.Event(), threading.Event(), threading.Event()

        def worker() -> None:
            attempt = begin(guard)
            reserved.set()
            let_worker_return.wait()
            holder.put(attempt)
            finished.set()

        async def request() -> None:
            try:
                await asyncio.to_thread(worker)
            finally:
                holder.close()

        task = asyncio.create_task(request())
        await asyncio.wait_for(asyncio.to_thread(reserved.wait), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert limiter.in_flight() == 3, "the cancelled request closed the holder before the worker returned"
        let_worker_return.set()
        await asyncio.wait_for(asyncio.to_thread(finished.wait), 1)
        assert limiter.in_flight() == 0, "the late put released immediately into the closed holder"

    asyncio.run(scenario())


def test_an_attempt_past_the_pair_ceiling_is_refused_and_nothing_stays_reserved_by_the_refusal() -> None:
    limiter = Limiter()
    guard = LoginGuard(limiter)
    held = [begin(guard, credential=f"token-{i}") for i in range(LoginGuard.IN_FLIGHT_PAIR)]
    before = limiter.in_flight()

    with pytest.raises(ApiError) as refused:
        begin(guard, credential="one-too-many")

    assert refused.value.code == "rate_limited"
    assert limiter.in_flight() == before, "the refusal gave back the slots it had taken on its way"
    for attempt in held:
        attempt.release()
    assert limiter.in_flight() == 0
    begin(guard).release()


def test_repeated_calls_of_one_unknown_credential_do_not_fill_the_in_flight_ceiling() -> None:
    limiter = Limiter()
    guard = LoginGuard(limiter)
    held = [begin(guard) for _ in range(LoginGuard.IN_FLIGHT_PAIR * 4)]

    assert limiter.in_flight() == 3, "one credential holds the pair, address and account slots once each"
    for attempt in held:
        attempt.release()
    assert limiter.in_flight() == 0


def test_credential_digest_keeps_control_characters_in_the_token_and_salt_distinct() -> None:
    """The home door counts every token and salt shape the music server reads; a separator in either cannot make two guesses share a slot."""
    assert LoginGuard._credential("marwa", "first\x00second", "salt") != LoginGuard._credential(
        "marwa", "first", "second\x00salt"
    )


def test_the_account_key_folds_the_same_name_but_never_merges_long_distinct_names() -> None:
    """The music server matches a name without case, and without case only (spaces make another name to it, measured on 0.64.2), and permits names longer than the old 64-character limiter prefix."""
    prefix = "m" * 64

    assert LoginGuard._account("Marwa") == LoginGuard._account("marwa")
    assert LoginGuard._account("  marwa  ") != LoginGuard._account("marwa"), (
        "a stranger guessing at a spaced name must not slow the real one"
    )
    assert LoginGuard._account(f"{prefix}a") != LoginGuard._account(f"{prefix}b")


def test_the_address_and_the_account_have_their_own_ceilings() -> None:
    limiter = Limiter()
    guard = LoginGuard(limiter)
    one_address = [begin(guard, f"name{i}", "10.0.0.1", f"token-{i}") for i in range(LoginGuard.IN_FLIGHT_ADDRESS)]
    with pytest.raises(ApiError):
        begin(guard, "another", "10.0.0.1", "another-token")
    for attempt in one_address:
        attempt.release()

    many_addresses = [
        begin(guard, "marwa", f"10.0.{i // 200}.{i % 200}", f"token-{i}") for i in range(LoginGuard.IN_FLIGHT_ACCOUNT)
    ]
    with pytest.raises(ApiError):
        begin(guard, "marwa", "192.168.1.1", "one-too-many")
    for attempt in many_addresses:
        attempt.release()

    assert limiter.in_flight() == 0


def test_a_device_the_server_knows_is_never_held_by_what_is_in_flight() -> None:
    limiter = Limiter()
    guard = LoginGuard(limiter)
    held = [begin(guard, credential=f"token-{i}") for i in range(LoginGuard.IN_FLIGHT_PAIR)]

    for _ in range(50):
        guard.begin("marwa", "10.0.0.1", "known-token", "known-salt", vouched=True).release()

    assert limiter.in_flight() == 3 * LoginGuard.IN_FLIGHT_PAIR, "a known device reserves nothing"
    for attempt in held:
        attempt.release()


def test_failures_still_refuse_as_before() -> None:
    guard = LoginGuard(Limiter())
    for _ in range(LoginGuard.PAIR[0]):
        guard.failed("marwa", "10.0.0.1")

    with pytest.raises(ApiError) as refused:
        begin(guard)

    assert refused.value.code == "rate_limited"
    begin(guard, address="10.0.0.2").release()


def test_the_with_form_gives_the_slot_back_on_every_way_out() -> None:
    limiter = Limiter()
    guard = LoginGuard(limiter)

    with begin(guard):
        assert limiter.in_flight() == 3
    assert limiter.in_flight() == 0

    with pytest.raises(RuntimeError), begin(guard):
        raise RuntimeError("the music server fell over")
    assert limiter.in_flight() == 0

    attempt = begin(guard)
    attempt.release()
    attempt.release()  # twice is once
    assert limiter.in_flight() == 0


def test_the_ceilings_hold_a_burst_of_distinct_guesses_without_promising_a_connection_limit() -> None:
    """The account ceiling is above ordinary parallel use but below a script's sixty distinct guesses; one credential is one slot."""
    assert 12 <= LoginGuard.IN_FLIGHT_PAIR <= 32
    assert LoginGuard.IN_FLIGHT_PAIR < LoginGuard.IN_FLIGHT_ACCOUNT < LoginGuard.IN_FLIGHT_ADDRESS
