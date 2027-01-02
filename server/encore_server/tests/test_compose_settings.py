"""The install's compose file passes every Host setting to the server, and an unset one still means the default (install hunt, 22 Dec 2026, F-I1).

`deploy/compose.yaml` is what a Host's install runs, and `encore update` replaces it with the copy inside the image: a setting that
`Settings.from_env` reads but this file does not pass can never be set, however plainly the documents say "put it in `.env`"
(docs/21 for the proxies, docs/22 for the scan, docs/35 for the music server's page).

The second trap is compose's own: a variable that `.env` does not set arrives as an EMPTY string, not as "not set". `int("")` and
`float("")` stop the server at start, and an empty log level is not a level. So every optional setting is written `${NAME:-<the
server's own default>}`, and the test below simulates an `.env` with nothing in it and asks for the same `Settings` as no variables at all.

A new setting must be added in both places. One that is not the Host's is named in `INTERNAL` with the reason.
"""

from __future__ import annotations

import re
from pathlib import Path

from encore_server.config import Settings

SERVER = Path(__file__).resolve().parents[1]
COMPOSE = SERVER / "deploy" / "compose.yaml"
CONFIG = SERVER / "encore_server" / "config.py"

#: The settings the server reads that are NOT the Host's to set in `.env`, so the compose file does not pass them.
INTERNAL = {
    "ENCORE_DATA_DIR": "the container's data folder: compose mounts it at /data",
    "ENCORE_MUSIC_DIR": "the library inside the container is /music: compose uses this name for the host path of the mount",
    "ENCORE_HOST": "the container listens on every interface; the published port is the only way in",
    "ENCORE_PORT": "the port inside the container is fixed at 4533: ENCORE_PORT is the host's side of the mapping",
    "ENCORE_HELPER_SOCKET": "written by the compose override `encore helper install` makes",
    "ENCORE_HELPER_TOKEN": "written by the compose override `encore helper install` makes",
    "ENCORE_SLSKD_DOWNLOADS": "written by the compose override `encore soulseek downloads` makes",
    "ENCORE_SLSKD_DOWNLOADS_HOST": "written by the same override: the folder's place on the computer",
    "ENCORE_MUSIC_HOST": "written by the same override: the music folder's place on the computer",
    "ENCORE_WEB_APP_DIR": "where the built browser app lies: the image will carry it in the package; only tests and development name another folder",
    "ENCORE_FAULT": "test fault injection, never an install",
    "ENCORE_SLSKD_DIR": "set in the image: where compose mounts the folder shared with the Soulseek program",
    "ENCORE_SLSKD_SERVER": "a test's stand-in for the Soulseek server, never an install",
    "ENCORE_TEST_NO_CATALOGUE": "keeps the project's own test rigs off the internet, never an install",
}


def read_settings() -> set[str]:
    """Every `ENCORE_*` name `Settings.from_env` reads, taken from the source text."""
    return set(re.findall(r'e\.get\("(ENCORE_[A-Z0-9_]+)"', CONFIG.read_text(encoding="utf-8")))


def compose_environment() -> dict[str, str]:
    """The encore-server service's environment, as name -> the compose expression that fills it."""
    text = COMPOSE.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^  ([a-z][a-z0-9-]*):$", text)
    services = dict(zip(parts[1::2], parts[2::2], strict=False))
    block = services["encore-server"]
    environment = block.split("environment:", 1)[1].split("ports:", 1)[0]
    return dict(re.findall(r"(?m)^\s+(ENCORE_[A-Z0-9_]+):\s*(.+?)\s*$", environment))


def unset_value(expression: str) -> str:
    """What compose hands over when `.env` has no line for it: the `:-` default, empty for `:-`/`:?`/no default, or the literal."""
    found = re.fullmatch(r"\$\{(ENCORE_[A-Z0-9_]+)(?::-([^}]*)|:\?[^}]*)?\}", expression)
    if found is None:
        assert "${" not in expression, f"a compose expression this test does not know: {expression}"
        return expression
    return found.group(2) or ""


def test_the_scan_really_reads_both_files() -> None:
    """The guard of the guards: a scan that silently matches nothing would pass every test below."""
    assert {"ENCORE_YOUTUBE", "ENCORE_TIME_ZONE", "ENCORE_SETUP_CODE"} <= read_settings()
    assert {"ENCORE_YOUTUBE", "ENCORE_SERVER_NAME", "ENCORE_NAVIDROME_URL"} <= set(compose_environment())


def test_every_setting_the_server_reads_is_passed_by_the_install_compose_file() -> None:
    """A Host setting the server reads but compose does not pass is one nobody can set: `.env` is the only door, and `encore update` rewrites the file."""
    assert set(INTERNAL) <= read_settings(), "an INTERNAL entry is no longer read by the server: remove it"
    missing = read_settings() - set(compose_environment())
    assert not (missing - set(INTERNAL)), (
        f"deploy/compose.yaml does not pass {sorted(missing - set(INTERNAL))}: a Host can set it in .env and the server never sees it. "
        "Pass it there with the server's default after `:-`, or name it in INTERNAL with why it is not the Host's."
    )


def test_an_unset_variable_reaches_the_server_exactly_as_not_passing_it() -> None:
    """Compose writes an EMPTY string for a variable that is not set: for a number that is a crash at start, so the default must be in the compose file."""
    simulated = {name: unset_value(expression) for name, expression in compose_environment().items()}
    assert Settings.from_env(simulated) == Settings.from_env({}), (
        'with nothing in .env the server must get the defaults it gets today: a `${NAME:-}` on a number (int("") stops the '
        "server) or a compose default that differs from the server's is the fault"
    )
