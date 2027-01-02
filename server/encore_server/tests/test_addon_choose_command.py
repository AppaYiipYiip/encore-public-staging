"""`encore addon choose`: the cards as a question list in the terminal (REQ-INS-15). The shell functions of the command run for real; `dc` (docker compose) is
replaced by the very program it would run in the container, on a database here."""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.host_settings import HostSettings
from encore_server.ops import cli
from tests.conftest import FakeVerifier
from tests.slskd_fake import KEY, FakeSlskd, served

pytestmark = pytest.mark.skipif(sys.platform == "win32" or shutil.which("bash") is None, reason="needs a Linux bash")

COMMAND = Path(__file__).resolve().parents[1] / "deploy" / "encore"

SHELL = r"""
set -Eeuo pipefail
GREEN="" DIM="" OFF=""
say() { printf '%s\n' "$*"; }
ok() { printf 'ok %s\n' "$*"; }
note() { printf 'note %s\n' "$*"; }
die() { printf 'die %s\n' "$*" >&2; exit 1; }
guard_password_key() { :; }
cmd_soulseek() { echo "soulseek $*" >>"$LOG"; }
soulseek_program_start() { echo program >>"$LOG"; }
wait_answers() { :; }
dc() {
    if [ "$1" = restart ]; then echo restarted >>"$LOG"; return 0; fi
    shift 4   # exec -T encore-server python
    if [ -n "${FAKE_CARDS:-}" ] && [ "$*" = "-m encore_server op addon cards" ]; then printf '%b\n' "$FAKE_CARDS"; return 0; fi
    "$PY" "$@"
}
"""


def choose(
    tmp_path: Path, *args: str, answers: str | None = "", real_soulseek: bool = False, typed: str | None = None, **env: str
) -> tuple[int, str, str]:
    text = COMMAND.read_text(encoding="utf-8")
    functions = text[text.index("# `encore addon choose`:") : text.index("# The setup page's link while")]
    if real_soulseek:  # `encore soulseek setup` itself in place of the stand-in above
        functions += (
            "need_root() { :; }\n"
            + text[text.index("# The Soulseek warning (docs/35)") : text.index("# Whether the folder $1 is more than")]
        )
    log = tmp_path / "log"
    log.write_text("", encoding="utf-8")
    more = {"LOG": str(log), "PY": sys.executable, "ENCORE_DATA_DIR": str(tmp_path / "data"), **env}
    if answers is not None:
        said = tmp_path / "answers"
        said.write_text(answers, encoding="utf-8")
        more["ENCORE_TTY"] = str(said)
    run = subprocess.run(  # noqa: S603
        ["bash", "-c", SHELL + functions + '\naddon_choose "$@"', "encore", *args],  # noqa: S607
        env={**os.environ, **more},
        cwd=COMMAND.parents[1],
        capture_output=True,
        text=True,
        **({"stdin": subprocess.DEVNULL} if typed is None else {"input": typed}),
        start_new_session=True,  # no /dev/tty: "nobody can be asked" must be true in the test
        timeout=60,
    )
    return run.returncode, run.stdout + run.stderr, log.read_text(encoding="utf-8")


@pytest.fixture()
def server(tmp_path: Path) -> Path:
    settings = Settings(data_dir=tmp_path / "data", music_dir=tmp_path / "music", navidrome_url="http://navidrome.invalid")
    with TestClient(create_app(settings, verifier=FakeVerifier())):
        pass
    return tmp_path


def chosen(tmp_path: Path) -> dict[str, str]:
    from encore_server.db import Database

    return HostSettings(Database(tmp_path / "data" / "encore.db")).addon_states()


def test_the_list_comes_from_the_server_in_the_order_of_the_pages(server: Path) -> None:
    out = io.StringIO()
    settings = Settings(data_dir=server / "data")
    assert cli.command(["addon", "cards"], settings=settings, out=out, err=io.StringIO()) == 0
    ids = [line.split("\x1f")[0] for line in out.getvalue().splitlines()]
    assert ids == [
        "youtube",
        "lossless",
        "album-pass",
        "lyrics",
        "away",
        "backups",
        "recommendations",
        "music-web-page",
    ]


def test_without_switches_off_and_an_old_catalogue_name_is_not_refused(server: Path) -> None:
    code, out, log = choose(server, "--without", "catalogue,lyrics", answers=None)
    assert code == 0, out
    assert {k: v for k, v in chosen(server).items()} == {
        "lyrics": "off",
    }
    assert log.count("restarted") == 1


def test_a_wrong_name_changes_nothing(server: Path) -> None:
    code, out, log = choose(server, "--without", "lyrics,nonsense", answers=None)
    assert code != 0 and "nonsense" in out and chosen(server) == {} and not log


def test_with_a_risk_and_nobody_to_ask_leaves_it_off_and_says_the_command(server: Path) -> None:
    code, out, log = choose(server, "--with", "music-web-page", answers=None)
    assert code == 0, out
    assert "sudo encore addon music-web-page runs --risk-version 1" in out and "music-web-page" not in chosen(server)


def test_the_questions_keep_on_enter_and_a_risk_is_never_taken_by_enter(server: Path) -> None:
    # youtube, Soulseek, real albums, lyrics and suggestions kept, the web page: yes to the switch, Enter at the warning
    code, out, log = choose(server, answers="\n\n\n\n\ny\n\n")
    assert code == 0, out
    assert "Real albums" in out and "Suggestions" in out
    assert chosen(server) == {}
    code, out, log = choose(server, answers="\n\n\n\n\ny\nyes\n")
    assert chosen(server)["music-web-page"] == "runs", out


SOULSEEK = "lossless\\x1fsoulseek\\x1foff\\x1f\\x1f2\\x1fThe servers own warning.\\x1fSongs from Soulseek\\x1fLossless copies."


def test_soulseek_is_asked_about_by_its_own_command(server: Path) -> None:
    code, out, log = choose(server, answers="n\n", FAKE_CARDS=SOULSEEK)
    assert code == 0 and "soulseek" not in log, out
    code, out, log = choose(server, answers="y\n1\n", FAKE_CARDS=SOULSEEK)
    assert "soulseek setup" in log and "--accept-responsibility" not in log, out


def test_soulseek_can_be_the_one_the_host_already_runs(server: Path) -> None:
    code, out, log = choose(server, answers="y\n2\nhttp://slskd.example:5030\n", FAKE_CARDS=SOULSEEK)
    assert code == 0, out
    assert "soulseek connect http://slskd.example:5030 --use" in log and "soulseek on" not in log, log
    assert "soulseek setup" not in log and "soulseek downloads" in out


def test_the_real_command_connects_ones_own_only_with_a_key_it_takes(server: Path) -> None:
    """`encore soulseek connect` itself, after Encore had run Soulseek here once: choosing one's own ends on one's own, and a wrong key changes nothing."""
    from encore_server.db import Database

    store = HostSettings(Database(server / "data" / "encore.db"))
    store.put("last.lossless", "runs", "test")

    def pick(address: str, key: str) -> tuple[int, str]:
        code, out, _ = choose(
            server,
            "--accept-responsibility",
            answers=f"y\n2\n{address}\n{key}\n",
            real_soulseek=True,
            FAKE_CARDS=SOULSEEK,
        )
        return code, out

    with served(FakeSlskd()) as address:
        code, out = pick(address, "a-wrong-made-up-key")
        assert code == 0 and "nothing was changed" in out, out
        assert chosen(server).get("lossless") != "yours" and store.get("lossless.address") is None
        code, out = pick(address, KEY)
        assert code == 0 and chosen(server)["lossless"] == "yours", out
        assert KEY not in out


def test_ones_own_can_be_chosen_with_nobody_to_ask_and_the_key_never_shown(server: Path) -> None:
    """The key comes from a file or standard input (REQ-INS-02's command door), never as an argument."""
    from encore_server.db import Database

    store = HostSettings(Database(server / "data" / "encore.db"))
    key_file = server / "slskd.key"
    key_file.write_bytes(KEY.encode() + b"\r\n")
    (server / "empty.key").write_text("", encoding="utf-8")

    def pick(*args: str, typed: str = "") -> tuple[int, str]:
        code, out, _ = choose(server, *args, answers=None, typed=typed, real_soulseek=True, FAKE_CARDS=SOULSEEK)
        assert KEY not in out, out
        return code, out

    with served(FakeSlskd()) as address:
        own = ("--slskd-address", address, "--slskd-key-file")
        # refused before anything is changed
        for bad in (
            ("--slskd-address", address),
            (*own, str(server / "missing.key")),
            (*own, str(server / "empty.key")),
            (*own, str(key_file)),  # the warning was never accepted
            (*own, str(key_file), "--share", "nothing", "--accept-responsibility"),
            (*own, str(key_file), "--without", "soulseek", "--accept-responsibility"),
        ):
            code, out = pick("--without", "lyrics", *bad)
            assert code != 0 and chosen(server) == {} and store.get("lossless.address") is None, (bad, out)
        code, out = pick(*own, "-", "--accept-responsibility", typed="a-wrong-made-up-key\n")
        assert code != 0 and store.get("lossless.address") is None, out
        code, out = pick(*own, "-", "--accept-responsibility", typed=KEY + "\n")
        assert code == 0 and chosen(server)["lossless"] == "yours", out
        store.put("lossless.address", "http://elsewhere.invalid", "test")
        code, out = pick(*own, str(key_file))  # again, now accepted: no flag needed
        assert code == 0 and store.get("lossless.address") == address, out


def test_enter_at_how_soulseek_runs_picks_neither(server: Path) -> None:
    code, out, log = choose(server, answers="y\n\n", FAKE_CARDS=SOULSEEK)
    assert code == 0 and "soulseek" not in log, (out, log)


def test_soulseek_without_a_person_needs_the_accept_flag(server: Path) -> None:
    code, out, log = choose(server, "--with", "soulseek", answers=None, FAKE_CARDS=SOULSEEK)
    assert code == 0 and not log and "--accept-responsibility" in out, out
    code, out, log = choose(server, "--with", "soulseek", "--accept-responsibility", answers=None, FAKE_CARDS=SOULSEEK)
    assert "soulseek setup --accept-responsibility" in log, out


def test_no_questions_asks_nothing_even_with_a_terminal(server: Path) -> None:
    code, out, log = choose(server, "--with", "music-web-page", "--no-questions", answers="yes\n")
    assert code == 0 and "sudo encore addon music-web-page runs --risk-version 1" in out, out
    assert "music-web-page" not in chosen(server)


def test_asking_for_soulseek_with_something_else_does_not_refuse_the_other(server: Path) -> None:
    """`install.sh --with soulseek,lyrics`: the list the server really gives, not a made one."""
    choose(server, "--without", "lyrics", answers=None)
    code, out, log = choose(server, "--with", "soulseek,lyrics", "--accept-responsibility", answers=None)
    assert code == 0, out
    assert chosen(server)["lyrics"] == "runs" and "soulseek setup --accept-responsibility" in log, out


def test_soulseek_chosen_with_the_installers_flag_is_set_up_by_the_real_command(server: Path) -> None:
    """The whole way: the server's own list, `encore addon choose`, `encore soulseek setup`, the server's operation. Encore's slskd is stood in for by its sign
    of life only."""
    folder = server / "slskd"
    folder.mkdir()
    (folder / "encore-alive").write_text("idle\n", encoding="utf-8")
    choose(server, "--without", "lyrics", answers=None)
    code, out, log = choose(
        server,
        "--with",
        "soulseek,lyrics",
        "--accept-responsibility",
        answers=None,
        real_soulseek=True,
        ENCORE_SLSKD_DIR=str(folder),
    )
    assert code == 0, out
    assert chosen(server)["lossless"] == "runs" and chosen(server)["lyrics"] == "runs", out
    assert "You are sharing nothing." in out and "program" in log, "the program is downloaded for this choice"


def accepted(tmp_path: Path, addon_id: str) -> int | None:
    from encore_server.db import Database

    return HostSettings(Database(tmp_path / "data" / "encore.db")).accepted_version(addon_id)


def test_real_albums_already_on_shows_its_warning_and_only_a_typed_yes_accepts_it(server: Path) -> None:
    code, out, _ = choose(server, answers="\n\n\n\n\n\n\n")  # Enter at every question
    assert code == 0, out
    assert out.index("written into the file on your disk") > out.index("Real albums"), "the warning, under its name"
    assert accepted(server, "album-pass") is None and "album-pass" not in chosen(server), "Enter changes and records nothing"
    code, out, _ = choose(server, answers="\n\nyes\n\n\n\n")
    assert code == 0 and accepted(server, "album-pass") == 1, out
    code, out, _ = choose(server, answers="\n\n\n\n\n\n\n")
    assert "written into the file on your disk" not in out, "once accepted, it is not shown again"
