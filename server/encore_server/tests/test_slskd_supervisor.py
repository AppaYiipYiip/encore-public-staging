"""The script of the `slskd` service in `deploy/compose.yaml`, run by bash with a stand-in for slskd: it starts the program only while the settings are there, starts
it again when they change, and stops it when they go. The real image runs it in `e2e/slskd_e2e.sh` (CI)."""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

COMPOSE = Path(__file__).resolve().parents[1] / "deploy" / "compose.yaml"

pytestmark = pytest.mark.skipif(
    os.name != "posix" or shutil.which("bash") is None, reason="needs bash on Linux, as the image has"
)


def script() -> str:
    """The block under the service's `command:`, with compose's `$$` turned into the `$` the shell is given."""
    lines = COMPOSE.read_text(encoding="utf-8").splitlines()
    start = lines.index("      - |", lines.index("  slskd:")) + 1
    body = []
    for line in lines[start:]:
        if line.strip() and not line.startswith(" " * 8):
            break
        body.append(line[8:])
    text = "\n".join(body) + "\n"
    assert not re.search(r"(?<!\$)\$(?!\$)", text.replace("$$", "")), "a single $ would be taken by compose"
    return text.replace("$$", "$")


def wait(condition: Callable[[], bool], seconds: float = 12.0) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.1)
    raise AssertionError("it did not happen in time")


class Running:
    def __init__(self, tmp_path: Path) -> None:
        self.app = tmp_path / "app"
        self.app.mkdir()
        self.started = tmp_path / "started"
        program = tmp_path / "slskd"
        # says what it was started with, then stays until it is told to go
        program.write_text(f'#!/bin/sh\necho "$$ $SLSKD_APP_DIR $*" >>"{self.started}"\nexec sleep 300\n')
        program.chmod(0o755)
        env = {**os.environ, "ENCORE_SLSKD_APP": str(self.app), "ENCORE_SLSKD_PROGRAM": str(program)}
        self.process = subprocess.Popen(["bash", "-c", script()], env=env, start_new_session=True)

    def starts(self) -> list[list[str]]:
        if not self.started.exists():
            return []
        return [line.split() for line in self.started.read_text().splitlines()]

    def alive(self) -> str:
        sign = self.app / "encore-alive"
        return sign.read_text().strip() if sign.exists() else ""

    @staticmethod
    def gone(pid: str) -> bool:
        try:
            os.kill(int(pid), 0)
        except ProcessLookupError:
            return True
        return False


@pytest.fixture()
def running(tmp_path: Path) -> Iterator[Running]:
    made = Running(tmp_path)
    yield made
    if made.process.poll() is None:
        os.killpg(made.process.pid, signal.SIGKILL)
        made.process.wait()


def test_it_waits_runs_starts_again_on_a_change_and_stops_when_the_settings_go(running: Running) -> None:
    wait(lambda: running.alive() == "idle")
    time.sleep(2.5)
    assert running.starts() == [], "nothing runs before the server wrote the settings"
    conf = running.app / "encore-slskd.yml"
    conf.write_text("one")
    wait(lambda: len(running.starts()) == 1 and running.alive() == "running")
    pid, app, *arguments = running.starts()[0]
    assert app == str(running.app) and arguments == ["--config", str(conf)]
    conf.write_text("two")
    wait(lambda: len(running.starts()) == 2)
    wait(lambda: running.gone(pid))
    second = running.starts()[1][0]
    conf.unlink()
    wait(lambda: running.gone(second) and running.alive() == "idle")
    time.sleep(2.5)
    assert len(running.starts()) == 2, "it stays stopped"


def test_a_program_that_stops_is_started_again_after_a_pause_not_at_once(running: Running) -> None:
    (running.app / "encore-slskd.yml").write_text("one")
    wait(lambda: len(running.starts()) == 1)
    os.kill(int(running.starts()[0][0]), signal.SIGKILL)
    stopped = time.monotonic()
    try:
        wait(lambda: len(running.starts()) == 2, 40)
    except AssertionError as late:
        raise AssertionError(f"not started again: {running.starts()}, it says {running.alive()!r}") from late
    assert time.monotonic() - stopped >= 4, "it waits, so that a refused sign-in is not hammered"


def test_stopping_the_service_stops_the_program(running: Running) -> None:
    (running.app / "encore-slskd.yml").write_text("one")
    wait(lambda: len(running.starts()) == 1)
    pid = running.starts()[0][0]
    running.process.terminate()
    assert running.process.wait(timeout=10) == 0
    wait(lambda: running.gone(pid))
