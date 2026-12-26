"""AUDIT B-57: `python -m encore_server` with a word it does not know must not start the server.

Before, everything that was not `setup` or `backup` fell through to `uvicorn.run`: `--help`, `restore` or a typo, typed in the container of a live
install, ran the migrations and the scheduler on the live database and then failed to bind a port the real server holds (on a stopped install it
started a second server). Only no argument runs the server (the container's command)."""

from __future__ import annotations

from typing import Any

import pytest

from encore_server import __main__ as entry


def _nothing_may_start(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the server was started")

    monkeypatch.setattr(entry, "_serve", boom)
    monkeypatch.setattr(entry, "create_app", boom)
    monkeypatch.setattr(entry.Settings, "from_env", boom)


@pytest.mark.parametrize("word", ["--help", "-h", "help"])
def test_a_request_for_help_names_the_commands_and_starts_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], word: str
) -> None:
    _nothing_may_start(monkeypatch)

    with pytest.raises(SystemExit) as stop:
        entry.main([word])

    assert stop.value.code == 0
    out = capsys.readouterr().out
    assert "setup" in out and "backup" in out


@pytest.mark.parametrize("args", [["restore"], ["--halp"], ["setpu"], ["serve", "now"]])
def test_a_word_it_does_not_know_is_refused_with_the_commands_and_starts_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    _nothing_may_start(monkeypatch)

    with pytest.raises(SystemExit) as stop:
        entry.main(args)

    assert stop.value.code == 2
    err = capsys.readouterr().err
    assert args[0] in err, "it says which word it did not understand"
    assert "setup" in err and "backup" in err


def test_the_server_is_run_with_a_stop_that_ends_inside_dockers_grace(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    """AUDIT B-129, second layer: `docker stop` kills the container ten seconds after SIGTERM. Uvicorn waits for every running request on a stop (a long
    stream, an import's download); without its own limit the server was killed (exit code 137) in the middle of its shutdown. The live connections are
    fixed at their source (tests/test_graceful_stop.py); this is the bound for whatever else could hold a stop."""
    seen: dict[str, Any] = {}
    settings = entry.Settings(data_dir=tmp_path, youtube=False, auto_tools=False)

    def run(server: Any) -> None:
        seen.update(vars(server.config))
        server.started = True

    monkeypatch.setattr(entry._Server, "run", run)
    monkeypatch.setattr(entry, "create_app", lambda settings, **kwargs: object())
    monkeypatch.setattr(entry.Settings, "from_env", staticmethod(lambda: settings))

    entry.main([])

    assert 0 < seen["timeout_graceful_shutdown"] < 10
    assert seen["ws_max_size"] <= 64 * 1024, "what a device sends on the live channel is tiny"


@pytest.mark.parametrize(("outside", "again"), [(False, True), (True, False)])
def test_a_server_starts_over_only_when_it_asked_and_nobody_stopped_it(
    monkeypatch: pytest.MonkeyPatch, outside: bool, again: bool
) -> None:
    """A `docker stop` that arrives while the server is starting over must stop it, not be answered with a new start."""

    def run(server: Any) -> None:
        server.started = True
        server.ask_restart()
        if outside:
            server.handle_exit(15, None)

    monkeypatch.setattr(entry._Server, "run", run)

    assert entry._serve(object(), entry.Settings(youtube=False)) is again
