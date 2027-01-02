"""The shell scripts that install and look after a server (docs/tasks P3-05): the parts that only read text are tested here as plain functions,
so they do not wait for a real Tailscale or a real machine. The scripts as a whole are proved on clean machines (docs/evidence/c01, c02)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

DEPLOY = Path(__file__).resolve().parent.parent / "deploy"


def find_bash() -> str | None:
    """A bash that works: ENCORE_BASH if set, else the first on the path that runs (on Windows the first one can be the WSL stub)."""
    for candidate in (os.environ.get("ENCORE_BASH"), shutil.which("bash")):
        if not candidate:
            continue
        try:
            probe = subprocess.run([candidate, "-c", "echo ok"], capture_output=True, text=True, check=False, timeout=30)
        except (OSError, subprocess.SubprocessError):
            continue
        if probe.returncode == 0 and probe.stdout.strip() == "ok":
            return candidate
    return None


BASH = find_bash()

pytestmark = pytest.mark.skipif(BASH is None, reason="needs bash")

# What `tailscale funnel status` prints (its documented text), for a computer that has nothing, one site of ours, and one that
# already serves another service on 443 with ours next to it on 8443.
NOTHING = "No serve config\n"
OURS_ON_443 = """# Funnel on:
#     - https://encore-home.tail1234.ts.net

https://encore-home.tail1234.ts.net (Funnel on)
|-- / proxy http://127.0.0.1:4533

"""
OTHER_ON_443 = """# Funnel on:
#     - https://box.tail1234.ts.net

https://box.tail1234.ts.net (Funnel on)
|-- / proxy http://127.0.0.1:3000

"""
BOTH = """# Funnel on:
#     - https://box.tail1234.ts.net
#     - https://box.tail1234.ts.net:8443

https://box.tail1234.ts.net (Funnel on)
|-- / proxy http://127.0.0.1:3000

https://box.tail1234.ts.net:8443 (Funnel on)
|-- / proxy http://127.0.0.1:4533

"""
TAILNET_ONLY = """https://box.tail1234.ts.net (tailnet only)
|-- / proxy http://127.0.0.1:3000
"""


def helpers() -> str:
    """The text of the pure `funnel_*` functions of the `encore` script."""
    script = (DEPLOY / "encore").read_text(encoding="utf-8")
    start = script.index("funnel_port_in_use() {")
    end = script.index("\nfunnel_address() {", start)
    return script[start:end]


def function(name: str, path: Path | None = None) -> str:
    """The text of one function, from `name() {` to the closing brace at the start of a line."""
    text = (path or DEPLOY / "encore").read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(name)}\(\) \{{.*?^\}}\n", text, re.S | re.M)
    assert match is not None, name
    return match.group(0)


def settings_block(path: Path) -> str:
    """The block that writes and reads the settings file (.env): install.sh and `encore` carry the same copy."""
    text = path.read_text(encoding="utf-8")
    start = text.index("# BEGIN the settings file")
    end = text.index("# END the settings file")
    return text[start:end]


def run_settings(tmp_path: Path, body: str, env_text: str = "", value: str | None = None) -> subprocess.CompletedProcess[str]:
    """Runs [body] with the `encore` copy of the settings functions, on a made-up install in [tmp_path]; [value] arrives as $VALUE (never on the command line)."""
    assert BASH is not None
    (tmp_path / ".env").write_text(env_text, encoding="utf-8", newline="\n")
    script = f'DIR="{tmp_path.as_posix()}"; set -Eeuo pipefail\n{settings_block(DEPLOY / "encore")}\n{body}'
    return subprocess.run(
        [BASH, "-c", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=60,
        env={**os.environ, "VALUE": value or ""},
    )


def run(function_call: str, status: str) -> tuple[int, str]:
    assert BASH is not None
    result = subprocess.run(
        [BASH, "-c", f"{helpers()}\n{function_call}"], input=status, capture_output=True, text=True, check=False, timeout=30
    )
    return result.returncode, result.stdout.strip()


@pytest.mark.parametrize(
    ("status", "port", "used"),
    [
        (NOTHING, "443", False),
        (OURS_ON_443, "443", True),
        (OURS_ON_443, "8443", False),
        (OTHER_ON_443, "443", True),
        (OTHER_ON_443, "8443", False),
        (BOTH, "443", True),
        (BOTH, "8443", True),
        (BOTH, "10000", False),
        (TAILNET_ONLY, "443", True),
    ],
)
def test_which_public_ports_are_taken(status: str, port: str, used: bool) -> None:
    code, _ = run(f"funnel_port_in_use {port}", status)
    assert (code == 0) is used


def test_the_comment_lines_at_the_top_do_not_count_as_a_site() -> None:
    """The "# Funnel on:" list repeats every address; only the lines that start with https:// are sites."""
    code, _ = run("funnel_port_in_use 8443", "# Funnel on:\n#     - https://box.tail1234.ts.net:8443\n")
    assert code != 0


@pytest.mark.parametrize(
    ("status", "address"),
    [
        (NOTHING, ""),
        (OURS_ON_443, "https://encore-home.tail1234.ts.net"),
        (OTHER_ON_443, ""),
        (BOTH, "https://box.tail1234.ts.net:8443"),
    ],
)
def test_the_address_that_points_at_encore(status: str, address: str) -> None:
    code, out = run("funnel_address_for 4533", status)
    assert code == 0
    assert out == address


def test_a_site_of_something_else_is_not_taken_for_encore() -> None:
    """With two sites, the address given is the one whose proxy is Encore's port, not simply the first."""
    _, out = run("funnel_address_for 3000", BOTH)
    assert out == "https://box.tail1234.ts.net"


@pytest.mark.parametrize(("status", "count"), [(NOTHING, "0"), (OURS_ON_443, "1"), (BOTH, "2")])
def test_how_many_sites_there_are(status: str, count: str) -> None:
    _, out = run("funnel_site_count", status)
    assert out == count


@pytest.mark.parametrize("name", ["install.sh", "encore"])
def test_the_scripts_parse(name: str) -> None:
    assert BASH is not None
    result = subprocess.run([BASH, "-n", (DEPLOY / name).as_posix()], capture_output=True, text=True, check=False, timeout=30)
    assert result.returncode == 0, result.stderr


def test_the_help_text_lists_every_command() -> None:
    """The header comment is what `encore help` prints (lines 2 to 14): each command the script dispatches on is in it."""
    script = (DEPLOY / "encore").read_text(encoding="utf-8")
    lines = script.splitlines()[1:]
    header = "\n".join(
        lines[: next(i for i, line in enumerate(lines) if not line.startswith("#"))]
    )  # every comment line up to the first that is not one
    dispatched = set(re.findall(r"^\s{4}(\w+)\)", script.split('case "${1:-help}" in')[1], flags=re.M))
    for command in dispatched - {"help", "version", "start", "stop", "restart", "logs"}:
        assert f"encore {command}" in header, command


# ------------------------------------------------------------------------------------------------ the addresses the server tells its phones


def script_lines(*prefixes: str) -> str:
    """The single lines of the `encore` script that start with each prefix (the one-line functions and variables)."""
    lines = (DEPLOY / "encore").read_text(encoding="utf-8").splitlines()
    found = []
    for prefix in prefixes:
        matches = [line for line in lines if line.startswith(prefix)]
        assert len(matches) == 1, (prefix, matches)
        found.append(matches[0])
    return "\n".join(found)


def run_env(tmp_path: Path, body: str, env_text: str | None) -> tuple[int, str, str]:
    assert BASH is not None
    env_file = tmp_path / ".env"
    if env_text is not None:
        env_file.write_text(env_text, encoding="utf-8", newline="\n")
    functions = settings_block(DEPLOY / "encore") + "\n" + function("unset_env") + script_lines("refresh_home_url() {")
    script = f'DIR="{tmp_path.as_posix()}"; PORT=4533; host_ip() {{ echo 192.168.1.9; }}\n{functions}\n{body}'
    result = subprocess.run([BASH, "-c", script], capture_output=True, text=True, check=False, timeout=30)
    return result.returncode, result.stdout.strip(), env_file.read_text(encoding="utf-8") if env_file.exists() else ""


def test_a_setting_that_is_there_is_replaced_and_the_others_are_left_alone(tmp_path: Path) -> None:
    code, _, text = run_env(
        tmp_path, "set_env ENCORE_AWAY_URL https://b.example.ts.net", "A=1\nENCORE_AWAY_URL=https://a.example.ts.net\nZ=2\n"
    )

    assert code == 0 and text == 'A=1\nENCORE_AWAY_URL="https://b.example.ts.net"\nZ=2\n'


def test_a_setting_that_is_missing_is_added_at_the_end(tmp_path: Path) -> None:
    _, _, text = run_env(tmp_path, "set_env ENCORE_AWAY_URL https://b.example.ts.net", "A=1\n")

    assert text == 'A=1\nENCORE_AWAY_URL="https://b.example.ts.net"\n'


def test_taking_a_setting_away_removes_that_line_and_nothing_that_only_looks_like_it(tmp_path: Path) -> None:
    _, _, text = run_env(tmp_path, "unset_env ENCORE_AWAY_URL", "A=1\nENCORE_AWAY_URL=https://a\nENCORE_AWAY_URL_OTHER=keep\n")

    assert text == "A=1\nENCORE_AWAY_URL_OTHER=keep\n"


def test_taking_away_a_setting_that_is_not_there_is_not_an_error(tmp_path: Path) -> None:
    code, _, text = run_env(tmp_path, "unset_env ENCORE_AWAY_URL", "A=1\n")

    assert code == 0 and text == "A=1\n"


def test_the_home_address_is_this_computers_address_and_the_installs_port(tmp_path: Path) -> None:
    _, _, text = run_env(tmp_path, "refresh_home_url", "ENCORE_HOME_URL=http://10.0.0.5:4533\nA=1\n")

    assert text == 'ENCORE_HOME_URL="http://192.168.1.9:4533"\nA=1\n', "an address that changed (DHCP) is brought up to date"


def test_an_address_with_a_port_is_written_as_text(tmp_path: Path) -> None:
    _, _, text = run_env(tmp_path, "set_env ENCORE_AWAY_URL 'https://x.example.ts.net:8443'", "A=1\n")

    assert text.endswith('ENCORE_AWAY_URL="https://x.example.ts.net:8443"\n')


NASTY_VALUES = [
    "/srv/music",
    "/srv/my music",
    "/srv/my $music",
    "/srv/my # music",
    "/srv/my $music # old",
    "/srv/Guns N' Roses",
    '/srv/a"b',
    "/srv/back\\slash",
    "/srv/back\\",
    "/srv/tab\there",
    "/srv/müzik/日本語",
    "/srv/  spaces  ",
    "/srv/eq=x",
    "/srv/semi;colon",
    "/srv/$(echo hi)",
    "/srv/`echo hi`",
    "/srv/dollar$$x",
    "/srv/lit\\neral",
]


def test_the_installer_and_the_encore_command_read_the_settings_file_with_one_copy() -> None:
    """Two downloads, one rule: the block is the same text in both, so a fix in one cannot be forgotten in the other."""
    assert settings_block(DEPLOY / "install.sh") == settings_block(DEPLOY / "encore")


@pytest.mark.parametrize("value", NASTY_VALUES)
def test_a_value_written_to_the_settings_file_is_read_back_unchanged(tmp_path: Path, value: str) -> None:
    """F-B23: a music folder with "$" or " #" in its name was cut (compose interpolates and starts a comment)."""
    result = run_settings(tmp_path, 'set_env ENCORE_MUSIC_DIR "$VALUE"; env_value ENCORE_MUSIC_DIR', value=value)

    assert result.returncode == 0, result.stderr
    assert result.stdout == value


def test_a_dollar_is_written_doubled_and_a_hash_stays_inside_the_quotes(tmp_path: Path) -> None:
    """What the file holds, for the reader that is docker compose: "$$" is one dollar, and "#" is text in quotes."""
    result = run_settings(tmp_path, 'set_env ENCORE_MUSIC_DIR "$VALUE"', value="/srv/my $music # old")

    assert result.returncode == 0, result.stderr
    assert (tmp_path / ".env").read_text(encoding="utf-8") == 'ENCORE_MUSIC_DIR="/srv/my $$music # old"\n'


def test_a_settings_file_from_before_is_read_as_it_is(tmp_path: Path) -> None:
    """An install made before the quoting: its values are plain, and are not changed by being read."""
    result = run_settings(tmp_path, "env_value ENCORE_MUSIC_DIR", env_text="ENCORE_MUSIC_DIR=/srv/my music\nENCORE_PORT=4533\n")

    assert result.returncode == 0 and result.stdout == "/srv/my music"


def test_a_single_quoted_value_is_read_the_way_compose_reads_it(tmp_path: Path) -> None:
    result = run_settings(tmp_path, "env_value ENCORE_MUSIC_DIR", env_text="ENCORE_MUSIC_DIR='/srv/a $b # c'\n")

    assert result.returncode == 0 and result.stdout == "/srv/a $b # c"


@pytest.mark.skipif(sys.platform == "win32", reason="needs a Linux bash: a file-size limit")
@pytest.mark.parametrize("fillers", [60, 13])  # too big to copy; copied whole, and only the new text is too big
def test_a_write_that_fails_leaves_the_settings_file_whole(tmp_path: Path, fillers: int) -> None:
    """The file holds this install's only keys. A full disk (here: a file-size limit of 1024 bytes) or a power cut in the middle
    of a write must leave the old file, never half of it. Called after "||" on purpose: bash does not stop on an error inside such
    a call."""
    before = "ENCORE_PASSWORD_KEY=keepme\n" + "".join(f"FILLER_{n:02}={'x' * 60}\n" for n in range(fillers))

    result = run_settings(
        tmp_path,
        "trap '' XFSZ; ulimit -f 1; false || set_env ENCORE_AWAY_URL https://x.example.ts.net/" + "a" * 100 + " || echo refused",
        env_text=before,
    )

    assert result.stdout.strip() == "refused", result.stderr
    assert (tmp_path / ".env").read_text(encoding="utf-8") == before
    assert [p.name for p in tmp_path.iterdir()] == [".env"], "no half-written copy is left behind"


@pytest.mark.skipif(sys.platform == "win32", reason="needs Linux file modes")
def test_writing_a_setting_keeps_the_files_mode(tmp_path: Path) -> None:
    result = run_settings(
        tmp_path, 'chmod 640 "$DIR/.env"; set_env ENCORE_PORT 4600; stat -c %a "$DIR/.env"', env_text="ENCORE_PORT=4533\n"
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "640"


def test_the_installer_writes_every_value_through_the_quoting_and_refuses_a_line_break() -> None:
    install = (DEPLOY / "install.sh").read_text(encoding="utf-8")

    for key in ("ENCORE_IMAGE", "ENCORE_PORT", "ENCORE_MUSIC_DIR", "ENCORE_SERVER_NAME", "ENCORE_PASSWORD_KEY"):
        assert f"env_line {key} " in install, key
    assert "set_env ENCORE_HOME_URL " in install and "env_line ENCORE_TIME_ZONE " in install
    assert 'echo "ENCORE_MUSIC_DIR=$MUSIC_DIR"' not in install, "the folder is never written as typed"
    assert "cannot contain a line break" in install, "what the file cannot carry is refused in words"


def test_the_compose_file_hands_both_addresses_to_the_server() -> None:
    compose = (DEPLOY / "compose.yaml").read_text(encoding="utf-8")

    assert "ENCORE_HOME_URL: ${ENCORE_HOME_URL:-}" in compose and "ENCORE_AWAY_URL: ${ENCORE_AWAY_URL:-}" in compose


def test_the_installer_and_the_keeper_share_one_free_space_floor_on_the_musics_disk() -> None:
    """Audit F-B08: the installer accepted 6 GB (measured on /opt) while the keeper keeps nothing below 10 GB (measured on the
    music folder's disk): a small disk installed, played, and silently never kept. One floor, on the disk that matters."""
    from encore_server.config import Settings
    from encore_server.keeper.keeper import KeepSettings

    install = (DEPLOY / "install.sh").read_text(encoding="utf-8")
    match = re.search(r"^MIN_FREE_GB=(\d+)$", install, flags=re.M)
    assert match is not None, "the installer names the one floor it checks"
    floor = float(match.group(1))
    assert floor == KeepSettings(music_dir=Path("/music")).min_free_gb, "the keeper's floor and the installer's are one number"
    assert floor == Settings().min_free_gb, "and the setting's default is the same one"
    assert 'df --output=avail -BG "$MUSIC_DIR"' in install, "measured where the songs are kept, not where the program is"
    assert 'df --output=avail -BG "$(dirname "$DIR")"' in install, "the program's disk is still checked: the images need room"
    assert '[ "$FRESH" = 0 ] || die "There is ${FREE_GB} GB of free space' in install, (
        "an install that is here is never refused for it"
    )


def test_encore_rechecks_a_backup_place_and_does_not_take_over_someone_elses_folder(tmp_path: Path) -> None:
    """The server user can write data/backup-place: root must refuse a system folder, a symlink to one, and a non-empty folder that is not already a backup folder."""
    assert BASH is not None
    script = (DEPLOY / "encore").read_text(encoding="utf-8")
    start = script.index("backup_folder_is_ours() {")
    end = script.index("\nBACKUP_DIR=", start)
    helpers = script[start:end]
    root = Path("/tmp") / f"encore-backup-place-{tmp_path.name}"
    root.mkdir(parents=True, exist_ok=True)
    music = root / "music"
    music.mkdir()
    foreign = root / "photos"
    foreign.mkdir()
    (foreign / "holiday.txt").write_text("keep", encoding="utf-8")
    link = root / "etc-link"
    if link.exists() or link.is_symlink():
        link.unlink()
    link.symlink_to("/etc")
    body = f"""
DIR="{tmp_path.as_posix()}"
set -Eeuo pipefail
{settings_block(DEPLOY / "encore")}
{helpers}
safe_backup_place /etc && echo leaked-etc
safe_backup_place "{link.as_posix()}" && echo leaked-link
safe_backup_place "{music.as_posix()}" && echo leaked-music
safe_backup_place "{foreign.as_posix()}"
"""
    (tmp_path / ".env").write_text(f"ENCORE_MUSIC_DIR={music.as_posix()}\n", encoding="utf-8", newline="\n")
    try:
        result = subprocess.run([BASH, "-c", body], capture_output=True, text=True, encoding="utf-8", check=False, timeout=30)
        assert result.returncode == 0, result.stderr
        assert "leaked-" not in result.stdout
        assert result.stdout.strip() == f"{foreign.as_posix()}/encore-backups"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_every_service_of_the_install_compose_rotates_its_logs() -> None:
    """Audit F-B15: Docker's default `json-file` driver never rotates, so a server left running for years fills its disk with logs.
    Every service of the install's compose file gets a size-limited rotation (`docs/tasks/AUDIT-BUILT-2026-11-05.md`, B-72)."""
    compose = (DEPLOY / "compose.yaml").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^  ([a-z][a-z0-9-]*):$", compose)
    services = dict(zip(parts[1::2], parts[2::2], strict=False))
    assert set(services) == {"navidrome", "slskd", "encore-server", "encore-discovery"}, "the services are read, not assumed"
    for name, block in services.items():
        assert "logging:" in block, f"{name} has a logging block"
        assert "driver: json-file" in block, f"{name} keeps Docker's own driver"
        assert 'max-size: "10m"' in block and 'max-file: "3"' in block, f"{name} is capped at 3 x 10 MB"


def test_discovery_announces_on_the_host_network_without_publishing_a_new_port() -> None:
    compose = (DEPLOY / "compose.yaml").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^  ([a-z][a-z0-9-]*):$", compose)
    services = dict(zip(parts[1::2], parts[2::2], strict=False))
    block = services["encore-discovery"]
    assert "network_mode: host" in block, "mDNS leaves from the host's local network"
    assert "ports:" not in block, "discovery adds no reachable service port"
    assert "encore_server.discovery" in block
    assert "entrypoint:" not in block, "the image entrypoint still drops to the ordinary user"


def music_mounts(block: str) -> list[tuple[str, str, bool]]:
    """The bind mounts of a service block, as (source, target, read-only): the file is read, not assumed."""
    found = re.findall(
        r"- type: bind\n\s+source: (.+)\n\s+target: (.+)\n(\s+read_only: true\n)?",
        block,
    )
    return [(source, target, bool(ro)) for source, target, ro in found]


def test_the_music_library_is_read_only_except_the_encore_folder() -> None:
    """Audit F-B16: the web-facing Encore service mounted the Host's whole music folder read-write while the music server had it
    read-only. Every file the server writes under the music root is under Encore/ (the keeper's songs, folder and artist pictures),
    so the library is read-only and only Encore/ is writable. Long-form mounts (F-B23): a folder name with a colon in it is legal
    on Linux and the short "host:container" form would cut it in two."""
    compose = (DEPLOY / "compose.yaml").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^  ([a-z][a-z0-9-]*):$", compose)
    services = dict(zip(parts[1::2], parts[2::2], strict=False))
    root = "${ENCORE_MUSIC_DIR:?set ENCORE_MUSIC_DIR in .env}"
    assert music_mounts(services["encore-server"]) == [
        (root, "/music", True),
        (root + "/Encore", "/music/Encore", False),
    ], "the person's library is read-only, and only Encore's own folder is writable"
    assert music_mounts(services["navidrome"]) == [(root, "/music", True)], "the music server still only reads"
    assert ":/music:" not in compose and ":/music\n" not in compose, "no short-form mount of the library is left"
    install = (DEPLOY / "install.sh").read_text(encoding="utf-8")
    assert 'mkdir -p "$MUSIC_DIR/Encore"' in install, "the installer makes the one writable folder before the first start"


def test_the_installer_writes_the_home_address_on_every_run_and_the_funnel_command_the_away_one() -> None:
    install = (DEPLOY / "install.sh").read_text(encoding="utf-8")
    encore = (DEPLOY / "encore").read_text(encoding="utf-8")

    assert 'set_env ENCORE_HOME_URL "http://${HOST_IP}:${PORT}"' in install
    assert encore.count("tell_server_away") >= 4, "turning Funnel on (both ways) and off tell the server"
    assert "Your server > Add an address" not in encore, "the person is no longer asked to type the address into the app"


# ------------------------------------------------------------------------------------------------ a stopped server (B-139, 26 Nov 2026)


def test_the_version_of_a_server_that_does_not_answer_is_empty_and_never_an_error() -> None:
    """Found on a real install (26 Nov 2026): with the server STOPPED, `encore update` printed nothing and did nothing, and `encore status` printed nothing. `server_version` is `curl | sed | head`
    and the script runs under `set -Eeuo pipefail`: curl cannot connect (exit 7), the pipeline fails, and `before="$(server_version)"` ends the script without a word. The version is a nicety,
    never a reason to stop: nothing answering is an empty version."""
    functions = script_lines("server_version() {")
    # a port nothing listens on; the same strict mode as the script; the three ways the script reads the version (a variable, an echo argument, the `version` command)
    script = f'set -Eeuo pipefail; PORT=1; {functions}\nbefore="$(server_version)"; echo "encore=$(server_version)"; server_version; echo "reached:[$before]"'
    assert BASH is not None
    result = subprocess.run([BASH, "-c", script], capture_output=True, text=True, check=False, timeout=60)
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
    assert result.stdout.strip().splitlines()[-1] == "reached:[]"


def test_a_server_that_answers_gives_its_version() -> None:
    """The control of the test above: the fix must not hide a version that IS there (a throwaway local server stands in for the Encore server)."""
    import http.server
    import threading

    class Info(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - the name http.server calls
            body = b'{"name":"x","serverVersion":"9.8.7"}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Info)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        functions = script_lines("server_version() {")
        script = f"set -Eeuo pipefail; PORT={server.server_port}; {functions}\nserver_version"
        assert BASH is not None
        result = subprocess.run([BASH, "-c", script], capture_output=True, text=True, check=False, timeout=60)
    finally:
        server.shutdown()
    assert result.returncode == 0 and result.stdout.strip() == "9.8.7", (result.returncode, result.stdout, result.stderr)


# ------------------------------------------------------------------------------------------------ slskd's download folder (P4-04)


def shell_path(path: Path) -> str:
    """[path] as bash names it (Git Bash writes `C:/x` as `/c/x`)."""
    text = path.as_posix()
    return f"/{text[0].lower()}{text[2:]}" if os.name == "nt" else text


def test_the_download_folder_is_shared_read_only_while_it_exists_and_left_out_when_it_is_gone(tmp_path: Path) -> None:
    assert BASH is not None
    install, folder = tmp_path / "install", tmp_path / "slskd downloads"
    install.mkdir()
    folder.mkdir()
    (install / ".env").write_text("", encoding="utf-8")
    stubs = """
die() { echo "die: $*"; exit 1; }
ok() { echo "ok: $*"; }
guard_password_key() { :; }
wait_answers() { :; }
note() { echo "note: $*"; }
docker() { echo "docker $*" >>"$DIR/calls"; }
"""
    body = "\n".join(
        [
            f'DIR="{shell_path(install)}"; set -Eeuo pipefail',
            settings_block(DEPLOY / "encore"),
            stubs,
            function("dc"),
            function("dc_up"),
            function("holds_more_than_downloads"),
            function("soulseek_downloads"),
            f'soulseek_downloads "{shell_path(folder)}"',
            f'rmdir "{shell_path(folder)}"',
            "dc ps",
            'soulseek_downloads "/no/such/folder" || true',
        ]
    )
    done = subprocess.run([BASH, "-c", body], capture_output=True, text=True, encoding="utf-8", check=False, timeout=60)
    assert "ok: Encore can now read" in done.stdout and "die: There is no folder /no/such/folder" in done.stdout, done.stderr
    calls = (install / "calls").read_text(encoding="utf-8").splitlines()
    assert "compose.soulseek.yaml" in calls[0] and calls[0].endswith(f"up -d {ALWAYS_ON}")
    assert "compose.soulseek.yaml" not in calls[1] and calls[1].endswith("ps"), "a folder that is gone must not stop the server"
    override = (install / "compose.soulseek.yaml").read_text(encoding="utf-8")
    assert "read_only: true" in override and "ENCORE_SLSKD_DOWNLOADS: /slskd-downloads" in override
    assert "slskd downloads" in (install / ".env").read_text(encoding="utf-8")


@pytest.mark.parametrize("which", ["root", "etc", "music", "music-parent", "install"])
def test_a_folder_that_holds_more_than_downloads_is_not_shared(tmp_path: Path, which: str) -> None:
    assert BASH is not None
    install, music = tmp_path / "install", tmp_path / "library" / "music"
    install.mkdir()
    music.mkdir(parents=True)
    env = f'ENCORE_MUSIC_DIR="{shell_path(music)}"\n'
    (install / ".env").write_text(env, encoding="utf-8", newline="\n")
    folder = {
        "root": "/",
        "etc": "/etc",
        "music": shell_path(music),
        "music-parent": shell_path(music.parent),
        "install": shell_path(install),
    }[which]
    stubs = """
die() { echo "die: $*"; exit 1; }
ok() { echo "ok: $*"; }
guard_password_key() { :; }
wait_answers() { :; }
note() { echo "note: $*"; }
docker() { echo "docker $*" >>"$DIR/calls"; }
"""
    body = "\n".join(
        [
            f'DIR="{shell_path(install)}"; set -Eeuo pipefail',
            settings_block(DEPLOY / "encore"),
            stubs,
            function("dc"),
            function("dc_up"),
            function("holds_more_than_downloads"),
            function("soulseek_downloads"),
            f'soulseek_downloads "{folder}"',
        ]
    )
    done = subprocess.run([BASH, "-c", body], capture_output=True, text=True, encoding="utf-8", check=False, timeout=60)
    assert done.returncode != 0 and "die:" in done.stdout, (done.stdout, done.stderr)
    assert not (install / "compose.soulseek.yaml").exists() and not (install / "calls").exists()
    assert (install / ".env").read_text(encoding="utf-8") == env, "a refusal changes nothing"


@pytest.mark.parametrize(("said", "started"), [("mode=runs", True), ("mode=off", False), ("mode=yours", False), ("", True)])
def test_the_program_is_started_for_whoever_chose_encores_own_and_when_nobody_can_say(
    tmp_path: Path, said: str, started: bool
) -> None:
    """After an update, a restore or a start. A server that cannot say (an older one, after an undone update) keeps what every install had."""
    calls = tmp_path / "calls"
    body = "\n".join(
        [
            "set -Eeuo pipefail",
            'note() { echo "note: $*"; }',
            "wait_answers() { :; }",
            f"""dc() {{
    case "$*" in
        *"op soulseek mode") [ -n "{said}" ] || return 2; printf '%s\\non=runs\\n' "{said}" ;;
        *) echo "$*" >>"{shell_path(calls)}" ;;
    esac
}}""",
            function("soulseek_program_start"),
            function("soulseek_mode"),
            function("soulseek_program_if_wanted"),
            "soulseek_program_if_wanted",
        ]
    )
    done = subprocess.run([BASH, "-c", body], capture_output=True, text=True, encoding="utf-8", check=False, timeout=60)
    assert done.returncode == 0, done.stderr
    assert (calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []) == (["up -d slskd"] if started else [])


def soulseek_command(
    tmp_path: Path, *arguments: str, stdin: str = "", accepted: int = 0, download: int = 0
) -> tuple[int, str, list[str], str]:
    """`encore soulseek ...` with the container stood in for: what it printed, what it asked the server, and what it fed in. No person is at the keyboard."""
    calls, fed = tmp_path / "calls", tmp_path / "fed"
    body = "\n".join(
        [
            "set -Eeuo pipefail",
            'say() { printf "%s\\n" "$*"; }',
            'die() { echo "die: $*"; exit 1; }',
            "need_root() { :; }",
            f"""dc() {{
    if [ "$1" = up ]; then echo "$*" >>"{shell_path(calls)}"; return {download}; fi
    shift 5
    echo "$*" >>"{shell_path(calls)}"
    case "$*" in
        *"op soulseek warning") printf 'version=2\\naccepted={accepted}\\nlabel=I have read this and I take responsibility\\nYou must be 18 or older.\\n' ;;
        *) cat >>"{shell_path(fed)}" ;;
    esac
}}""",
            function("soulseek_program_start"),
            function("soulseek_mode"),
            function("soulseek_accept"),
            function("soulseek_setup"),
            function("cmd_soulseek"),
            'cmd_soulseek "$@"',
        ]
    )
    done = subprocess.run(
        [BASH, "-c", body, "encore", *arguments],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=60,
    )
    asked = calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []
    return done.returncode, done.stdout + done.stderr, asked, fed.read_text(encoding="utf-8") if fed.exists() else ""


@pytest.mark.parametrize(
    "command", [("on",), ("setup",), ("setup", "--share", "library"), ("connect", "http://slskd.invalid:5030")]
)
def test_without_a_person_nothing_is_turned_on_or_connected_without_the_accept_flag(
    tmp_path: Path, command: tuple[str, ...]
) -> None:
    code, said, asked, fed = soulseek_command(tmp_path, *command, stdin="I have read this and I take responsibility\nkey\n")
    assert code != 0 and "--accept-responsibility" in said and "18 or older" in said, said
    assert [line for line in asked if "warning" not in line] == [] and fed == "", (
        "the server was asked for nothing but the warning"
    )


def test_setup_without_a_person_shares_nothing_and_never_puts_the_password_on_a_command_line(tmp_path: Path) -> None:
    code, said, asked, _ = soulseek_command(tmp_path, "setup", "--accept-responsibility")
    assert code == 0, said
    assert asked[-1] == "encore_server op soulseek setup --share nothing --risk-version 2"
    code, said, asked, fed = soulseek_command(
        tmp_path, "setup", "--name", "Their Name", "--share", "downloads", "--accept-responsibility", stdin="s3cret pass\n"
    )
    assert code == 0, said
    assert asked[-1] == "encore_server op soulseek setup --share downloads --name Their Name --risk-version 2"
    assert "s3cret pass" in fed and not any("s3cret" in line for line in asked)


# ------------------------------------------------------------------------------------------------ Encore's own slskd is downloaded only when chosen

ALWAYS_ON = "navidrome encore-server encore-discovery"


def test_starting_encore_never_downloads_the_soulseek_program(tmp_path: Path) -> None:
    """`dc_up` is what `helper install` (part of every install), start, update and restore run: the Soulseek program is not part of it."""
    calls = tmp_path / "calls"
    body = "\n".join(
        ["set -Eeuo pipefail", f'dc() {{ echo "$*" >>"{shell_path(calls)}"; }}', "note() { :; }", function("dc_up"), "dc_up"]
    )
    done = subprocess.run([BASH, "-c", body], capture_output=True, text=True, encoding="utf-8", check=False, timeout=60)
    assert done.returncode == 0, done.stderr
    assert calls.read_text(encoding="utf-8").splitlines() == [f"up -d {ALWAYS_ON}"]
    services = set(yaml.safe_load((DEPLOY / "compose.yaml").read_text(encoding="utf-8"))["services"])
    assert set(ALWAYS_ON.split()) == services - {"slskd"}, "a new service must be started by name too"


def test_the_installer_downloads_and_starts_only_what_always_runs() -> None:
    install = (DEPLOY / "install.sh").read_text(encoding="utf-8")
    assert not re.search(r"dc (pull|up)[^\n]*slskd", install)
    assert re.findall(r"dc up -d([^>|\n]*)", install) == [f" {ALWAYS_ON} "]


def test_the_terminal_gets_the_program_only_when_encores_own_is_chosen(tmp_path: Path) -> None:
    code, said, asked, _ = soulseek_command(tmp_path, "setup", "--accept-responsibility")
    assert code == 0, said
    assert asked.index("up -d slskd") < next(i for i, line in enumerate(asked) if "op soulseek setup" in line), asked
    (tmp_path / "calls").unlink()
    code, said, asked, _ = soulseek_command(
        tmp_path, "connect", "http://slskd.invalid:5030", "--accept-responsibility", stdin="key-of-theirs\n"
    )
    assert code == 0, said
    assert not any(line.startswith("up ") for line in asked), "a person's own slskd: nothing is downloaded"


def test_a_program_that_cannot_be_downloaded_changes_nothing(tmp_path: Path) -> None:
    code, said, asked, fed = soulseek_command(tmp_path, "setup", "--accept-responsibility", download=1)
    assert code != 0 and "nothing was changed" in said, said
    assert not any("op soulseek setup" in line for line in asked) and fed == ""


def test_what_the_helper_runs_downloads_and_starts_the_program(tmp_path: Path) -> None:
    code, said, asked, _ = soulseek_command(tmp_path, "program")
    assert code == 0 and asked == ["up -d slskd"], said
