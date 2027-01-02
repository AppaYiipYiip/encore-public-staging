"""`encore backup`, `restore`, `secure` and `update` end to end (P3-30): the real script, the real database tool, a made-up install, and a stand-in for `docker`.

The stand-in understands `docker run ... python -m encore_server backup ...` (it turns each `-v host:container` into a rewrite of the container's path to the host's and
runs the real tool with the same standard input), `docker run --entrypoint cat IMAGE /app/deploy/FILE` (it prints FILE from a made-up image folder) and accepts
everything else (`docker compose stop`, `up`, `pull`) doing nothing, writing each call it understood to a log so a test can say what happened first. `id -u` says
root, `curl` says the server answers and, when asked to sign the administrator in, says what the test chose. What is NOT proved here: a real container, and a real
Navidrome (see docs/tasks P3-30 and docs/evidence e08 for the measurement).
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from encore_server import host_status
from encore_server.backup import decrypt_file, new_key, parse_secret_key
from encore_server.ids import now_ms
from tests.test_deploy_scripts import BASH, DEPLOY, function, settings_block

pytestmark = pytest.mark.skipif(BASH is None, reason="needs bash")

SERVER_DIR = Path(__file__).resolve().parent.parent


def msys(path: Path) -> str:
    """The path as bash on Windows wants it (`/c/Users/...`): GNU tar takes `C:/...` for a remote host. On Linux it is the path itself."""
    text = path.as_posix()
    if os.name == "nt" and len(text) > 2 and text[1] == ":":
        return "/" + text[0].lower() + text[2:]
    return text


FAKE_DOCKER = r"""#!/usr/bin/env bash
# A stand-in for `docker` (tests/test_deploy_flow.py). It keeps the images under their names and the one
# server container in files, as Docker does (a pull moves a tag, a tag names an image id, a container keeps
# the id it was started from), and it runs the real database tool for `docker run ... python -m encore_server backup ...`.
state="${FAKE_DOCKER_STATE:-$FAKE_LOG.state}"
mkdir -p "$state"
[ -f "$state/refs" ] || : >"$state/refs"
ref="${FAKE_REF:-encore-server:main}"
log() { echo "$*" >>"$FAKE_LOG"; }
ref_of() { awk -v r="$1" '$1 == r {id = $2} END {print id}' "$state/refs" 2>/dev/null; }
set_ref() {
    local ref=$1 id=$2 tmp="$state/refs.new"
    awk -v r="$ref" '$1 != r' "$state/refs" 2>/dev/null >"$tmp"
    printf '%s %s\n' "$ref" "$id" >>"$tmp"
    mv "$tmp" "$state/refs"
}
resolve() { case "$1" in sha256:*) echo "$1" ;; *) ref_of "$1" ;; esac; }
new_image() {
    local n=1
    [ -f "$state/count" ] && n=$(( $(cat "$state/count") + 1 ))
    echo "$n" >"$state/count"
    echo "sha256:image$n"
}
container() { [ -f "$state/container" ] && cat "$state/container"; }
if [[ " $* " == *" exec "* ]] && [ -n "${FAKE_EXEC:-}" ]; then
    log "docker:exec"
    exec "$FAKE_EXEC" "$@"
fi
if [ "${1:-}" = compose ]; then
    original="$*"
    shift
    while [ $# -gt 0 ]; do
        case "$1" in
            --project-directory | -f | -p | --env-file | --profile) shift 2 ;;
            *) break ;;
        esac
    done
    verb="${1:-}"; shift || true
    case "$verb" in
        ps)
            if [[ " $* " == *" --format "* ]]; then
                if [ -f "$state/container" ]; then
                    if [ -f "$state/stopped" ]; then st=exited; else st=running; fi
                    echo "encore-server $st"
                    echo "navidrome $st"
                fi
            else
                case " $* " in
                    *" -a "* | *" -aq "*) container ;;
                    *) [ -f "$state/stopped" ] || container ;;
                esac
            fi
            ;;
        config) if [[ " $* " == *" --images "* ]]; then echo "$ref"; fi ;;
        pull) if [ "${FAKE_FAIL:-}" = pull ]; then log "docker:compose pull"; exit 1; fi
            if [ "${FAKE_SAME_IMAGE:-}" != 1 ]; then set_ref "$ref" "$(new_image)"; fi ;;
        up)
            rm -f "$state/stopped"
            set_ref "$ref" "$(resolve "$ref")" 2>/dev/null || true
            resolve "$ref" >"$state/container"
            if [ "$(container)" = "${FAKE_BROKEN_IMAGE:-none}" ]; then
                echo migrated >"$ENCORE_DIR/data/encore.db"; echo migrated >"$ENCORE_DIR/data/encore.db-wal"
                echo migrated >"$ENCORE_DIR/navidrome/navidrome.db"
            fi
            if [ "${FAKE_FAIL:-}" = up ]; then log "docker:compose up"; exit 1; fi
            ;;
        stop) if [ "${FAKE_FAIL:-}" = stop ]; then log "docker:compose stop"; exit 1; fi
            [ -f "$state/container" ] && : >"$state/stopped" ;;
        down) rm -f "$state/container" "$state/stopped" ;;
    esac
    log "docker:$original"
    exit 0
fi
if [ "${1:-}" = inspect ] && [ "${2:-}" = --format ]; then
    log "docker:inspect $3"
    case "$3" in
        *".Image"*) container ;;
        *".State.Running"*) if [ -f "$state/container" ] && [ ! -f "$state/stopped" ]; then echo true; else echo false; fi ;;
        *".State.Restarting"*) if [ -f "$state/restarting" ]; then echo true; else echo false; fi ;;
        *".RestartCount"*) cat "$state/restarts" 2>/dev/null || echo 0 ;;
        *) exit 1 ;;
    esac
    exit 0
fi
if [ "${1:-}" = image ]; then
    shift
    case "${1:-}" in
        inspect)
            shift
            ref=""
            while [ $# -gt 0 ]; do case "$1" in --format) shift 2 ;; *) ref=$1; shift ;; esac; done
            id="$(resolve "$ref")"
            [ -n "$id" ] || exit 1
            log "docker:image inspect $ref"
            echo "$id"
            exit 0
            ;;
        tag)
            id="$(resolve "$2")"
            [ -n "$id" ] || exit 1
            set_ref "$3" "$id"
            log "docker:tag $2 $3"
            exit 0
            ;;
        ls)
            shift
            repo=""
            while [ $# -gt 0 ]; do case "$1" in --format) shift 2 ;; *) repo=$1; shift ;; esac; done
            awk -v r="$repo" '{ if (r == "" || index($1, r ":") == 1) print $1 }' "$state/refs"
            log "docker:image ls $repo"
            exit 0
            ;;
        rm)
            shift
            for ref in "$@"; do
                [ "$ref" = -f ] && continue
                awk -v r="$ref" '$1 != r' "$state/refs" >"$state/refs.new"; mv "$state/refs.new" "$state/refs"
            done
            log "docker:image rm"
            exit 0
            ;;
    esac
fi
if [ "${1:-}" = tag ]; then
    id="$(resolve "$2")"
    [ -n "$id" ] || exit 1
    set_ref "$3" "$id"
    log "docker:tag $2 $3"
    exit 0
fi
if [ "${1:-}" = rmi ]; then
    shift
    for ref in "$@"; do
        [ "$ref" = -f ] && continue
        awk -v r="$ref" '$1 != r' "$state/refs" >"$state/refs.new"; mv "$state/refs.new" "$state/refs"
    done
    log "docker:rmi"
    exit 0
fi
if [[ " $* " == *" --entrypoint cat "* ]]; then
    last="${@: -1}"
    log "fetch:$(basename "$last")"
    cat "$FAKE_IMAGE_DIR/$(basename "$last")"
    exit $?
fi
if [ "${1:-}" != run ]; then
    log "docker:${*:1:4}"
    exit 0
fi
shift
mounts=()
while [ $# -gt 0 ]; do
    case "$1" in
        --rm | -i) shift ;;
        --user | --network | --entrypoint) shift 2 ;;
        -v) mounts+=("$2"); shift 2 ;;
        --mount)
            spec="${2#type=bind,source=}"
            mounts+=("${spec%%,target=*}:$(printf '%s' "${spec#*,target=}" | cut -d, -f1)"); shift 2 ;;
        *) break ;;
    esac
done
shift   # the image
args=()
for a in "$@"; do
    for m in "${mounts[@]:-}"; do
        [ -n "$m" ] || continue
        if [[ "$m" =~ ^(.*):(/[^:]*)(:ro)?$ ]]; then host="${BASH_REMATCH[1]}"; box="${BASH_REMATCH[2]}"; else continue; fi
        if command -v cygpath >/dev/null 2>&1; then host="$(cygpath -m "$host")"; fi
        case "$a" in "$box") a="$host"; break ;; "$box"/*) a="$host${a#"$box"}"; break ;; esac
    done
    args+=("$a")
done
if [ "${FAKE_FAIL:-}" = full ]; then echo "backup: database or disk is full" >&2; exit 1; fi
echo "tool:${args[3]:-}" >>"$FAKE_LOG"
exec "$FAKE_PYTHON" "${args[@]}"
"""

FAKE_CURL = r"""#!/usr/bin/env bash
case " $* " in
    *"/rest/ping"*) if [ "${FAKE_PING:-ok}" = ok ]; then printf '{"subsonic-response":{"status":"ok","version":"1.16.1"}}'; else printf '{"subsonic-response":{"status":"failed","error":{"code":40}}}'; fi ;;
    *" -w "*) if [ "${FAKE_NO_ANSWER:-}" = 1 ] || [ "$(cat "$FAKE_DOCKER_STATE/container" 2>/dev/null)" = "${FAKE_BROKEN_IMAGE:-none}" ]; then printf 000; else printf 200; fi ;;
    *) printf '{"serverVersion":"9.9.9"}' ;;
esac
"""


# A full disk: a copy that fails has already emptied or half written its target. "copy": it fills while the databases are kept for the undo, and stays full while that
# partial copy is there. "settings": it is full when the undo puts the settings back.
FAKE_CP = r"""#!/usr/bin/env bash
src="${@: -2:1}"; dst="${@: -1}"
case "${FAKE_DISK_FULL:-}" in
    copy)
        if [[ $dst == */.update-undo/data/* ]]; then echo partial >"$dst"; exit 1; fi
        if [ -e "$ENCORE_DIR/.update-undo/data/encore.db" ] && [[ $src == */.update-undo/* ]]; then : >"$dst"; exit 1; fi ;;
    settings) if [[ $src == */.update-undo/env ]]; then : >"$dst"; exit 1; fi ;;
esac
exec /usr/bin/cp "$@"
"""


def fake_bin(tmp_path: Path) -> Path:
    folder = tmp_path / "bin"
    folder.mkdir(exist_ok=True)
    (folder / "docker").write_text(FAKE_DOCKER, encoding="utf-8", newline="\n")
    (folder / "id").write_text(
        '#!/usr/bin/env bash\n[ "${1:-}" = -u ] && echo 0 || /usr/bin/id "$@"\n', encoding="utf-8", newline="\n"
    )
    (folder / "curl").write_text(FAKE_CURL, encoding="utf-8", newline="\n")
    (folder / "chown").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8", newline="\n")
    (folder / "ip").write_text(
        '#!/usr/bin/env bash\necho "1.1.1.1 via 10.0.0.1 dev eth0 src 10.0.0.23 uid 0"\n', encoding="utf-8", newline="\n"
    )
    (folder / "fakepython").write_text(
        f'#!/usr/bin/env bash\nexec "{Path(sys.executable).as_posix()}" "$@"\n', encoding="utf-8", newline="\n"
    )
    (folder / "cp").write_text(FAKE_CP, encoding="utf-8", newline="\n")
    for name in ("docker", "id", "curl", "chown", "cp", "ip", "fakepython"):
        (folder / name).chmod(0o755)
    return folder


def database(path: Path, marker: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE note (text TEXT)")
    conn.execute("INSERT INTO note VALUES (?)", (marker,))
    conn.commit()
    conn.close()


def set_marker(path: Path, marker: str) -> None:
    """Writes a new marker into a database the Install made (the row it has)."""
    conn = sqlite3.connect(path)
    try:
        conn.execute("UPDATE note SET text = ?", (marker,))
        conn.commit()
    finally:
        conn.close()


def marker_of(path: Path) -> str:
    conn = sqlite3.connect(path)
    try:
        return str(conn.execute("SELECT text FROM note").fetchone()[0])
    finally:
        conn.close()


def fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


KEY_A = "a" * 48
KEY_B = "b" * 48
NEW_COMPOSE = "services:\n  navidrome:\n    environment:\n      ND_PASSWORDENCRYPTIONKEY: ${ENCORE_PASSWORD_KEY:-}\n"
OLD_COMPOSE = "services:\n  navidrome:\n    environment:\n      ND_LOGLEVEL: info\n"


REF = "ghcr.io/appayiipyiip/encore-server:main"
OLD_ID = "sha256:running"


class Install:
    """A made-up /opt/encore, and the image the script would pull."""

    def __init__(self, tmp_path: Path, key: str | None, label: str, compose: str = NEW_COMPOSE) -> None:
        self.root = tmp_path / f"install-{label}"
        self.root.mkdir()
        self.tmp = tmp_path
        self.bin = fake_bin(tmp_path)
        self.image = tmp_path / f"image-{label}"
        self.image.mkdir()
        (self.image / "compose.yaml").write_text(NEW_COMPOSE, encoding="utf-8", newline="\n")
        (self.image / "encore").write_text("#!/bin/sh\necho the new encore command\n", encoding="utf-8", newline="\n")
        self.log = tmp_path / f"calls-{label}.log"
        self.log.write_text("", encoding="utf-8")
        # Docker's own state for this install, kept in files the stand-in reads: the tag that is pulled moves,
        # the image ids do not, and the container keeps the id it was started from.
        self.state = tmp_path / f"state-{label}"
        self.state.mkdir()
        self.ref = REF
        self.old_id = OLD_ID
        self.set_ref(self.ref, self.old_id)
        (self.state / "container").write_text(self.old_id + "\n", encoding="utf-8", newline="\n")
        (self.root / "compose.yaml").write_text(compose, encoding="utf-8", newline="\n")
        env = f"ENCORE_PORT=4533\nENCORE_MUSIC_DIR=/music-{label}\nENCORE_NAVIDROME_ADMIN_USER=admin-{label}\nENCORE_NAVIDROME_ADMIN_PASSWORD=pw-{label}\n"
        if key is not None:
            env += f"ENCORE_PASSWORD_KEY={key}\n"
        self.set_env(env)
        database(self.root / "data" / "encore.db", f"encore-{label}")
        database(self.root / "navidrome" / "navidrome.db", f"navidrome-{label}")

    def refs(self) -> dict[str, str]:
        found = {}
        for line in (self.state / "refs").read_text(encoding="utf-8").splitlines():
            name, _, image = line.partition(" ")
            if name:
                found[name] = image
        return found

    def image_of(self, ref: str) -> str | None:
        return self.refs().get(ref)

    def set_ref(self, ref: str, image: str) -> None:
        found = self.refs() if (self.state / "refs").exists() else {}
        found[ref] = image
        (self.state / "refs").write_text(
            "".join(f"{name} {value}\n" for name, value in found.items()), encoding="utf-8", newline="\n"
        )

    def container_image(self) -> str | None:
        path = self.state / "container"
        return path.read_text(encoding="utf-8").strip() if path.exists() else None

    def set_container(self, image: str | None) -> None:
        path = self.state / "container"
        if image is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(image + "\n", encoding="utf-8", newline="\n")

    def stop_container(self) -> None:
        """It exists but is stopped: `compose ps -q` lists nothing, `compose ps -aq` lists it."""
        (self.state / "stopped").write_text("", encoding="utf-8")

    def restart_count(self, count: int) -> None:
        (self.state / "restarts").write_text(str(count) + "\n", encoding="utf-8")

    def record(self) -> dict[str, str]:
        path = self.root / "update-record.txt"
        if not path.is_file():
            return {}
        return dict(line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines() if "=" in line)

    def way_back_tag(self) -> str:
        return self.record()["image"]

    def newest_backup(self) -> Path:
        files = [p for p in self.backups.iterdir() if re.fullmatch(r"encore-backup-.*\.tar\.gz(\.age)?", p.name)]
        return max(files, key=lambda p: p.stat().st_mtime)

    def set_env(self, text: str) -> None:
        (self.root / ".env").write_text(text, encoding="utf-8", newline="\n")

    @property
    def env(self) -> str:
        return (self.root / ".env").read_text(encoding="utf-8")

    def setting(self, name: str) -> str | None:
        """One value of .env, as the script's env_value would read it (the first line, unquoted)."""
        for line in self.env.splitlines():
            if line.startswith(name + "="):
                value = line.split("=", 1)[1].strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                return value.replace("$$", "$")
        return None

    def put_setting(self, name: str, value: str) -> None:
        """Changes one value of .env, as the script's set_env does (one line, quoted), keeping the rest."""
        lines = [line for line in self.env.splitlines() if not line.startswith(name + "=")]
        lines.append(f'{name}="{value}"')
        self.set_env("\n".join(lines) + "\n")

    @property
    def backups(self) -> Path:
        return self.root / "backups"

    @property
    def mark(self) -> Path:
        return self.root / "navidrome" / ".encore-password-key.sha256"

    def lock_with(self, public: str) -> None:
        (self.root / "backup.pub").write_text(f"# test\n{public}\n", encoding="utf-8", newline="\n")

    def calls(self) -> list[str]:
        return self.log.read_text(encoding="utf-8").splitlines()

    def env_for(self, extra_env: dict[str, str] | None = None) -> dict[str, str]:
        # Compose picks the image from .env, so the stand-in does too: a test that changes ENCORE_IMAGE/TAG gets the tag it set.
        image, tag = self.setting("ENCORE_IMAGE"), self.setting("ENCORE_TAG")
        ref = f"{image}:{tag}" if image and tag else self.ref
        default = {
            "PATH": f"{msys(self.bin)}:/usr/bin:/bin",
            "ENCORE_DIR": msys(self.root),
            "ENCORE_BIN": msys(self.root / "encore-command"),
            "FAKE_PYTHON": msys(self.bin / "fakepython"),
            "FAKE_IMAGE_DIR": msys(self.image),
            "FAKE_LOG": msys(self.log),
            "FAKE_DOCKER_STATE": msys(self.state),
            "FAKE_REF": ref,
            "FAKE_PING": "ok",
            "FAKE_FAIL": "",
            "ENCORE_UPDATE_PROBE_S": "0",
            "PYTHONPATH": SERVER_DIR.as_posix(),
            "PYTHONUTF8": "1",
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        }
        return {**default, **(extra_env or {})}

    def shell(self, command: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        assert BASH is not None
        return subprocess.run(
            [BASH, "-c", command],
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
            env=self.env_for(extra_env),
            cwd=SERVER_DIR,
        )

    def encore(
        self, *args: str, stdin: str | bytes = "", ping: str = "ok", fail: str = "", extra_env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        assert BASH is not None
        env = {**self.env_for(extra_env), "FAKE_PING": ping, "FAKE_FAIL": fail}
        exact = isinstance(
            stdin, bytes
        )  # byte for byte: text mode would turn a newline into CR LF on Windows, and the helper's grammar is exact
        done = subprocess.run(
            [BASH, str(DEPLOY / "encore"), *args],
            input=stdin,
            capture_output=True,
            text=not exact,
            check=False,
            timeout=120,
            env=env,
            cwd=SERVER_DIR,
        )
        if exact:
            return subprocess.CompletedProcess(
                done.args, done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")
            )
        return done


def secret_in(text: str) -> str:
    found = re.findall(r"AGE-SECRET-KEY-1[A-Z0-9]+", text)
    assert len(found) == 1, f"the secret must be shown exactly once, found {len(found)}"
    return found[0]


# ---------------------------------------------------------------------------------------------------------------------- backup and restore


def test_a_backup_of_an_install_with_a_backup_key_is_locked_and_nothing_plain_is_left(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "one")
    public, secret = new_key()
    install.lock_with(public)
    result = install.encore("backup")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "locked" in result.stdout and secret not in result.stdout + result.stderr
    files = sorted(p.name for p in install.backups.iterdir())
    assert len(files) == 1 and files[0].startswith("encore-backup-") and files[0].endswith(".tar.gz.age"), files
    blob = (install.backups / files[0]).read_bytes()
    assert b"encore-one" not in blob and KEY_A.encode() not in blob and b"pw-one" not in blob, (
        "nothing readable in a locked backup"
    )
    assert not list(install.root.glob(".backup-*")), "the private folders are gone"


def test_without_a_backup_key_a_backup_is_plain_and_says_so(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "one")
    result = install.encore("backup")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "NOT locked" in result.stdout and "encore secure" in result.stdout
    assert [p.name.endswith(".tar.gz") for p in install.backups.iterdir()] == [True]


def test_a_cut_run_leaves_nothing_that_the_next_backup_trips_over(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "one")
    install.backups.mkdir()
    (install.backups / "encore-backup-20261101-030000.tar.gz.age.part").write_bytes(b"half")
    assert install.encore("backup", "--quiet").returncode == 0
    assert not list(install.backups.glob("*.part"))


def test_restoring_a_locked_backup_with_its_key_puts_the_data_and_the_key_back_and_keeps_that_key_for_the_next_backups(
    tmp_path: Path,
) -> None:
    source = Install(tmp_path, KEY_A, "one")
    public, secret = new_key()
    source.lock_with(public)
    assert source.encore("backup").returncode == 0
    locked = next(source.backups.iterdir())
    # another computer: its own data, its own password key and ITS OWN backup key (a different one, which nobody saved)
    target = Install(tmp_path, KEY_B, "two")
    other_public, _ = new_key()
    target.lock_with(other_public)
    key_file = tmp_path / "saved-key.txt"
    key_file.write_text(secret + "\n", encoding="utf-8", newline="\n")
    target.mark.write_text(fingerprint(KEY_B) + "\n", encoding="utf-8")
    result = target.encore("restore", str(locked), "--key-file", str(key_file), "--yes")
    assert result.returncode == 0, result.stdout + result.stderr
    assert marker_of(target.root / "data" / "encore.db") == "encore-one"
    assert marker_of(target.root / "navidrome" / "navidrome.db") == "navidrome-one"
    env = target.env
    assert f"ENCORE_PASSWORD_KEY={KEY_A}" in env and KEY_B not in env, (
        "the backup's key replaces this install's: the accounts in the copy are locked with it"
    )
    assert "ENCORE_NAVIDROME_ADMIN_PASSWORD=pw-one" in env and "ENCORE_MUSIC_DIR=/music-two" in env and "ENCORE_PORT=4533" in env
    assert target.mark.read_text(encoding="utf-8").strip() == fingerprint(KEY_A)
    aside = next(target.root.glob("before-restore-*"))
    assert marker_of(aside / "data" / "encore.db") == "encore-two", "what was there is set aside, not deleted"
    assert not list(target.root.glob(".restore-*")), "the private folders are gone"
    assert secret not in result.stdout + result.stderr
    # the install's backups are now locked with the key the Host just used, so the one key they saved opens everything from now on
    pub_lines = [
        line
        for line in (target.root / "backup.pub").read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    ]
    assert pub_lines == [str(parse_secret_key(secret).to_public())] and other_public not in pub_lines
    assert "locked with the key you just used" in result.stdout
    assert target.encore("backup", "--quiet").returncode == 0
    newest = max(target.backups.iterdir(), key=lambda p: p.stat().st_mtime)
    opened = tmp_path / "opened-after-restore.tar.gz"
    decrypt_file(newest, opened, parse_secret_key(secret))
    assert opened.stat().st_size > 0


def test_a_wrong_key_changes_nothing_and_says_so(tmp_path: Path) -> None:
    source = Install(tmp_path, KEY_A, "one")
    public, _ = new_key()
    _, wrong = new_key()
    source.lock_with(public)
    assert source.encore("backup").returncode == 0
    locked = next(source.backups.iterdir())
    target = Install(tmp_path, KEY_B, "two")
    target.lock_with(new_key()[0])
    before_env, before_pub = target.env, (target.root / "backup.pub").read_text(encoding="utf-8")
    key_file = tmp_path / "wrong-key.txt"
    key_file.write_text(wrong + "\n", encoding="utf-8", newline="\n")
    result = target.encore("restore", str(locked), "--key-file", str(key_file), "--yes")
    assert result.returncode != 0 and "does not open this backup" in result.stderr
    assert wrong not in result.stdout + result.stderr
    assert target.env == before_env and marker_of(target.root / "data" / "encore.db") == "encore-two"
    assert (target.root / "backup.pub").read_text(encoding="utf-8") == before_pub, (
        "a failed restore must not change the key the backups are locked with"
    )
    assert not list(target.root.glob("before-restore-*")), "nothing was set aside: nothing was started"


def test_a_locked_backup_without_any_key_is_refused_and_so_is_a_key_file_option_without_a_file(tmp_path: Path) -> None:
    source = Install(tmp_path, KEY_A, "one")
    public, _ = new_key()
    source.lock_with(public)
    assert source.encore("backup").returncode == 0
    locked = next(source.backups.iterdir())
    target = Install(tmp_path, KEY_B, "two")
    result = target.encore("restore", str(locked), "--yes", stdin="")
    assert result.returncode != 0 and "backup key" in result.stderr
    assert marker_of(target.root / "data" / "encore.db") == "encore-two"
    dangling = target.encore("restore", str(locked), "--yes", "--key-file")
    assert dangling.returncode != 0 and "--key-file needs" in dangling.stderr


def test_an_old_plain_backup_still_restores_and_leaves_the_installs_own_key(tmp_path: Path) -> None:
    source = Install(tmp_path, KEY_A, "one")
    assert source.encore("backup").returncode == 0  # plain: no backup key
    plain = next(source.backups.iterdir())
    assert plain.name.endswith(".tar.gz")
    # remove the key from the backup's settings file: a backup made before keys existed
    old = tmp_path / "old.tar.gz"
    with tarfile.open(plain) as source_tar, tarfile.open(old, "w:gz") as target_tar:
        for member in source_tar.getmembers():
            data = source_tar.extractfile(member)
            if member.name.endswith("env") and data is not None:
                text = "".join(
                    line for line in data.read().decode().splitlines(keepends=True) if "ENCORE_PASSWORD_KEY" not in line
                ).encode()
                member.size = len(text)
                target_tar.addfile(member, io.BytesIO(text))
            else:
                target_tar.addfile(member, data)
    target = Install(tmp_path, KEY_B, "two")
    result = target.encore("restore", msys(old), "--yes")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "not locked" in result.stdout
    assert marker_of(target.root / "navidrome" / "navidrome.db") == "navidrome-one"
    assert f"ENCORE_PASSWORD_KEY={KEY_B}" in target.env and KEY_A not in target.env


# ---------------------------------------------------------------------------------------------------------------------- encore secure


def test_secure_on_a_fresh_install_proves_the_key_makes_the_backup_key_and_shows_the_secret_once(tmp_path: Path) -> None:
    """What the installer does at its end (`encore secure --installer`) on the install it has just started."""
    install = Install(tmp_path, KEY_A, "fresh")
    result = install.encore("secure", "--installer")
    assert result.returncode == 0, result.stdout + result.stderr
    secret = secret_in(result.stdout)
    assert "AGE-SECRET-KEY" not in result.stderr
    assert install.mark.read_text(encoding="utf-8").strip() == fingerprint(KEY_A), (
        "the key is marked once the music server accepted it"
    )
    keys = [
        line
        for line in (install.root / "backup.pub").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    assert len(keys) == 1 and keys[0].startswith("age1") and keys[0] == str(parse_secret_key(secret).to_public())
    for file in install.root.rglob("*"):
        if file.is_file() and file.suffix != ".db":
            assert b"AGE-SECRET-KEY" not in file.read_bytes(), f"the secret half reached {file}"
    before = {p: p.read_bytes() for p in (install.root / ".env", install.root / "backup.pub", install.mark)}
    again = install.encore("secure", "--installer")
    assert again.returncode == 0 and "Backups are locked" in again.stdout and "AGE-SECRET-KEY" not in again.stdout
    assert {p: p.read_bytes() for p in before} == before, "a second run changes nothing"
    assert not install.backups.exists() or not list(install.backups.iterdir()), "nothing is backed up when nothing is changed"


def test_a_key_the_music_server_does_not_accept_is_not_marked_as_the_right_one(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "fresh")
    result = install.encore("secure", "--installer", ping="fail")
    assert result.returncode != 0 and "NOT marked" in result.stderr
    assert not install.mark.exists(), "a wrong fingerprint would lock the right key out"


def test_secure_locks_the_plain_backups_of_before_and_keeps_their_order(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "old")
    assert install.encore("backup", "--quiet").returncode == 0
    first = next(install.backups.iterdir())
    os.utime(first, (1_700_000_000, 1_700_000_000))
    second = first.with_name("encore-backup-20261101-030000.tar.gz")
    second.write_bytes(first.read_bytes())
    os.utime(second, (1_700_100_000, 1_700_100_000))
    result = install.encore("secure", "--installer")
    assert result.returncode == 0, result.stdout + result.stderr
    secret = secret_in(result.stdout)
    assert "older backup(s) were locked" in result.stdout
    names = sorted(p.name for p in install.backups.iterdir())
    assert all(name.endswith(".tar.gz.age") for name in names) and len(names) == 2, f"no plain archive may remain: {names}"
    locked = install.backups / "encore-backup-20261101-030000.tar.gz.age"
    assert locked.stat().st_mtime == pytest.approx(1_700_100_000, abs=2), (
        "the age of a backup is kept: the keep-seven rule goes by it"
    )
    opened = tmp_path / "opened.tar.gz"
    decrypt_file(locked, opened, parse_secret_key(secret))
    with tarfile.open(opened) as archive:
        assert {"encore.db", "navidrome.db", "env"} <= {m.name.removeprefix("./") for m in archive.getmembers()}


# ---------------------------------------------------------------------------------------------------------------------- encore update


def test_update_of_an_install_from_before_keys_backs_up_first_then_makes_the_key_and_proves_it(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "before", compose=OLD_COMPOSE)
    result = install.encore("update")
    assert result.returncode == 0, result.stdout + result.stderr
    calls = install.calls()
    first_backup = next(i for i, call in enumerate(calls) if call == "tool:--encore-db")
    first_fetch = next(i for i, call in enumerate(calls) if call.startswith("fetch:"))
    assert first_backup < first_fetch, f"the backup must come before anything is fetched or replaced: {calls}"
    kept = next(i for i, call in enumerate(calls) if call.startswith("docker:tag "))
    pulled = next(i for i, call in enumerate(calls) if " pull" in call and call.startswith("docker:compose"))
    assert first_backup < pulled, f"the backup must come before anything is fetched or replaced: {calls}"
    assert pulled < kept, f"the program is kept after the pull moved the tag, never from it: {calls}"
    record = install.record()
    assert record["image"].startswith("ghcr.io/appayiipyiip/encore-server:before-update-")
    assert "backup" in record and record["backup"].endswith(".tar.gz")
    assert "A backup was made first" in result.stdout
    assert list(install.backups.iterdir()), "the backup exists"
    assert (install.root / "compose.yaml").read_text(encoding="utf-8") == NEW_COMPOSE
    assert host_path(install, record["compose"]).read_text(encoding="utf-8") == OLD_COMPOSE
    key = re.search(r'^ENCORE_PASSWORD_KEY="([A-Za-z0-9]{48})"$', install.env, flags=re.M)
    assert key is not None, install.env
    assert install.mark.read_text(encoding="utf-8").strip() == fingerprint(key.group(1)), (
        "the key is marked after the start that proved it"
    )
    assert "Your backups are not locked yet" in result.stdout
    # the stand-in server cannot say what was chosen, which counts as Encore's own: its program is brought up to date after the server
    assert any(call.endswith("up -d slskd") for call in install.calls()), calls
    assert (install.root / "encore-command").read_text(encoding="utf-8").startswith("#!/bin/sh"), (
        "the new command replaced the old one last"
    )


def test_update_of_an_install_whose_key_was_lost_is_refused_and_changes_nothing(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "lost", compose=OLD_COMPOSE)
    install.mark.write_text(fingerprint(KEY_A) + "\n", encoding="utf-8")
    compose_before = (install.root / "compose.yaml").read_bytes()
    env_before = install.env
    result = install.encore("update")
    assert result.returncode != 0 and "no longer in" in result.stderr
    assert (install.root / "compose.yaml").read_bytes() == compose_before, "the deployment file must not be replaced"
    assert install.env == env_before and not (install.root / "compose.yaml.before-update").exists()
    assert not (install.root / "encore-command").exists()


def test_update_of_an_install_whose_key_was_changed_is_refused_too(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_B, "changed", compose=NEW_COMPOSE)
    install.mark.write_text(fingerprint(KEY_A) + "\n", encoding="utf-8")
    result = install.encore("update")
    assert result.returncode != 0 and "is not the one" in result.stderr
    assert f"ENCORE_PASSWORD_KEY={KEY_B}" in install.env


def test_a_new_version_that_does_not_answer_is_undone_with_the_data_and_settings_from_before(tmp_path: Path) -> None:
    """A locked backup and an install from before keys: the undo needs neither the backup key nor a person."""
    install = Install(tmp_path, None, "undo", compose=OLD_COMPOSE)
    install.lock_with(new_key()[0])
    env_before = install.env
    broken = {"FAKE_BROKEN_IMAGE": "sha256:image1", "ENCORE_UPDATE_WAIT_TRIES": "1"}
    result = install.encore("update", extra_env=broken)
    assert result.returncode != 0 and "went back by itself" in result.stderr, result.stdout + result.stderr
    assert install.container_image() == OLD_ID and install.image_of(REF) == OLD_ID
    assert (install.root / "compose.yaml").read_text(encoding="utf-8") == OLD_COMPOSE
    assert install.env == env_before and not install.mark.exists(), "the key made for the new version is gone again"
    assert marker_of(install.root / "data" / "encore.db") == "encore-undo"
    assert marker_of(install.root / "navidrome" / "navidrome.db") == "navidrome-undo"
    assert not (install.root / "data" / "encore.db-wal").exists(), "the new version's log beside the old database would damage it"
    assert list(install.root.glob("failed-update-*/data/encore.db")), "what the new version left is set aside, not deleted"
    assert not (install.root / ".update-undo").exists() and not install.record()
    assert "updateUndoneAt" in (install.root / "data" / "host-status.json").read_text(encoding="utf-8")
    again = install.encore("update")
    assert again.returncode == 0, "the next update needs no editing: " + again.stdout + again.stderr
    assert "updateUndoneAt" not in (install.root / "data" / "host-status.json").read_text(encoding="utf-8")


def test_when_the_data_cannot_be_copied_the_new_version_is_never_started(tmp_path: Path) -> None:
    """The pull has already moved the tag: starting "what was there" without moving it back starts the new program on the live data."""
    install = Install(tmp_path, None, "nocopy", compose=OLD_COMPOSE)
    env_before = install.env
    broken = {"FAKE_BROKEN_IMAGE": "sha256:image1", "ENCORE_UPDATE_WAIT_TRIES": "1"}
    result = install.encore("update", fail="stop", extra_env=broken)
    assert result.returncode != 0 and "stopped before anything was replaced" in result.stderr, result.stdout + result.stderr
    assert install.container_image() == OLD_ID and install.image_of(REF) == OLD_ID
    assert marker_of(install.root / "data" / "encore.db") == "encore-nocopy"
    assert marker_of(install.root / "navidrome" / "navidrome.db") == "navidrome-nocopy"
    assert install.env == env_before and not install.record()


def test_a_disk_that_fills_while_the_data_is_copied_leaves_the_settings_whole_and_the_old_version_running(
    tmp_path: Path,
) -> None:
    install = Install(tmp_path, None, "fullcopy", compose=OLD_COMPOSE)
    env_before = install.env
    result = install.encore("update", extra_env={"FAKE_DISK_FULL": "copy"})
    assert result.returncode != 0 and "The version from before runs" in result.stderr, result.stdout + result.stderr
    assert install.env == env_before and install.container_image() == OLD_ID


def test_a_disk_that_is_full_during_the_undo_does_not_empty_the_settings(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "fullundo")
    broken = {"FAKE_BROKEN_IMAGE": "sha256:image1", "ENCORE_UPDATE_WAIT_TRIES": "1", "FAKE_DISK_FULL": "settings"}
    result = install.encore("update", extra_env=broken)
    assert result.returncode != 0 and "did not work either" in result.stderr, result.stdout + result.stderr
    assert "ENCORE_NAVIDROME_ADMIN_PASSWORD=" in install.env and "ENCORE_PASSWORD_KEY=" in install.env


def test_a_later_update_that_keeps_no_copy_leaves_the_one_a_failed_undo_left(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "leftover")
    kept = install.root / ".update-undo" / "data" / "encore.db"
    kept.parent.mkdir(parents=True)
    kept.write_text("the only copy", encoding="utf-8")
    result = install.encore("update", "--skip-backup")
    assert result.returncode == 0, result.stdout + result.stderr
    assert kept.read_text(encoding="utf-8") == "the only copy"


def test_when_going_back_does_not_answer_either_the_way_back_by_hand_is_kept_and_printed(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "undofails")
    result = install.encore("update", extra_env={"FAKE_NO_ANSWER": "1", "ENCORE_UPDATE_WAIT_TRIES": "1"})
    assert result.returncode != 0 and "did not work either" in result.stderr, result.stdout + result.stderr
    assert install.record()["backup"] in result.stderr and "sudo encore restore" in result.stderr
    assert marker_of(install.root / "data" / "encore.db") == "encore-undofails"


def test_when_the_new_version_does_not_start_the_way_back_names_the_old_program_the_old_file_and_the_backup(
    tmp_path: Path,
) -> None:
    """The old deployment file alone starts the NEW program again (the tag moves), so the sentence needs the kept image, the file and the backup made first."""
    install = Install(tmp_path, None, "stuck", compose=OLD_COMPOSE)
    result = install.encore("update", fail="up")
    assert result.returncode != 0
    text = result.stderr
    record = install.record()
    name, _, tag = record["image"].rpartition(":")
    assert (
        f"ENCORE_IMAGE={name}" in text
        and f"ENCORE_TAG={tag}" in text
        and record["compose"] in text
        and "sudo encore restore" in text
        and record["backup"] in text
    ), text
    assert record["backup"].endswith(".tar.gz") and install.image_of(record["image"]) == OLD_ID
    assert host_path(install, record["compose"]).read_text(encoding="utf-8") == OLD_COMPOSE


def host_path(install: Install, path: str) -> Path:
    """A path the script (bash) wrote, as this Python can open it."""
    if os.name != "nt":
        return Path(path)
    if re.match(r"^/[a-z]/", path):
        return Path(path[1].upper() + ":" + path[2:])
    return Path(path)


def follow_the_sentence(
    install: Install, key_file: Path | None = None, extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Does exactly what the printed "To go back" says, with the values the record names."""
    record = install.record()
    name, _, tag = record["image"].rpartition(":")
    install.put_setting("ENCORE_IMAGE", name)
    install.put_setting("ENCORE_TAG", tag)
    copied = install.shell(f'cp -p "{record["compose"]}" "$ENCORE_DIR/compose.yaml"')
    assert copied.returncode == 0, copied.stderr
    args = ["restore", record["backup"], "--yes"]
    if key_file is not None:
        args += ["--key-file", str(key_file)]
    return install.encore(*args, extra_env=extra_env)


def test_a_failed_second_update_goes_back_to_the_program_and_data_from_before_it(tmp_path: Path) -> None:
    """The way back is the LAST program that answered and the backup made just before THIS update, never the one of the update before it."""
    install = Install(tmp_path, None, "two")
    assert install.encore("update").returncode == 0
    v2 = install.container_image()
    set_marker(install.root / "data" / "encore.db", "encore-after-two")
    set_marker(install.root / "navidrome" / "navidrome.db", "navidrome-after-two")
    second = install.encore("update", fail="up")
    assert second.returncode != 0
    record = install.record()
    assert install.image_of(record["image"]) == v2, "the program that answered before this update"
    back = follow_the_sentence(install)
    assert back.returncode == 0, back.stdout + back.stderr
    assert marker_of(install.root / "data" / "encore.db") == "encore-after-two"
    assert marker_of(install.root / "navidrome" / "navidrome.db") == "navidrome-after-two"
    assert install.container_image() == v2


def test_a_failed_update_run_again_and_failing_keeps_the_first_way_back(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "rerun")
    assert install.encore("update", fail="up").returncode != 0
    record = install.record()
    assert install.encore("update", fail="up").returncode != 0
    again = install.record()
    assert again["image"] == record["image"] and again["backup"] == record["backup"]
    assert install.image_of(record["image"]) == OLD_ID
    back = follow_the_sentence(install)
    assert back.returncode == 0, back.stdout + back.stderr
    assert marker_of(install.root / "data" / "encore.db") == "encore-rerun"


def test_an_update_with_nothing_new_leaves_the_way_back_alone(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "noop")
    assert install.encore("update").returncode == 0
    assert install.record().get("finished") == "yes", "a finished update says so, last"
    record = (install.root / "update-record.txt").read_text(encoding="utf-8")
    again = install.encore("update", extra_env={"FAKE_SAME_IMAGE": "1"})
    assert again.returncode == 0, again.stdout + again.stderr
    assert (install.root / "update-record.txt").read_text(encoding="utf-8") == record


def test_a_nothing_new_update_that_fails_does_not_offer_the_old_way_back(tmp_path: Path) -> None:
    """It would put old data back under a program that already changed it: say nothing was changed instead."""
    install = Install(tmp_path, None, "noopfail")
    assert install.encore("update").returncode == 0
    result = install.encore("update", fail="up", extra_env={"FAKE_SAME_IMAGE": "1"})
    assert result.returncode != 0
    assert "Nothing was changed by this update" in result.stderr, result.stderr
    assert "ENCORE_TAG=" not in result.stderr and "encore restore" not in result.stderr


def test_a_nothing_new_update_that_fails_after_an_unfinished_one_offers_its_way_back(tmp_path: Path) -> None:
    """The container already runs the new program, but the update that changed it never finished: its way back is
    the only one there is, and a person whose server is down must be told it again even if nothing new was pulled."""
    install = Install(tmp_path, None, "rerunnothing")
    assert install.encore("update", fail="up").returncode != 0
    first = install.record()
    result = install.encore("update", fail="up", extra_env={"FAKE_SAME_IMAGE": "1"})
    assert result.returncode != 0
    assert "ENCORE_TAG=" in result.stderr and first["backup"] in result.stderr, result.stderr
    assert install.record().get("backup") == first["backup"], "the unfinished record is kept, not replaced"


def test_a_nothing_new_skip_backup_update_that_fails_after_an_unfinished_one_offers_its_way_back(tmp_path: Path) -> None:
    """--skip-backup makes no backup for THIS run, but an earlier unfinished update still has one to go back to."""
    install = Install(tmp_path, None, "rerunnothing2")
    assert install.encore("update", fail="up").returncode != 0
    first = install.record()
    result = install.encore("update", "--skip-backup", fail="up", extra_env={"FAKE_SAME_IMAGE": "1"})
    assert result.returncode != 0
    assert "ENCORE_TAG=" in result.stderr and first["backup"] in result.stderr, result.stderr


def old_style_way_back(install: Install, image_id: str, backup: Path) -> str:
    """A record as the old script wrote it: a fixed tag, the old compose name, no marker."""
    tag = f"{REF.rsplit(':', 1)[0]}:before-update"
    install.set_ref(tag, image_id)
    (install.root / "compose.yaml.before-update").write_text(OLD_COMPOSE, encoding="utf-8", newline="\n")
    (install.root / "update-record.txt").write_text(f"made=old\nwas=old\nimage={tag}\nbackup={msys(backup)}\n", encoding="utf-8")
    return tag


def test_an_interrupted_update_that_already_tagged_the_new_program_is_judged_by_the_running_one(tmp_path: Path) -> None:
    """The old script tagged the NEW program as `before-update` and was interrupted before starting it. The record looks
    finished (the tag it names is the one running under the old reading), but the container still runs the OLD program:
    reading the container, not the tag, is what tells them apart and replaces the bogus record."""
    install = Install(tmp_path, None, "taggednew")
    assert install.encore("backup", "--quiet").returncode == 0
    tag = old_style_way_back(install, OLD_ID, install.newest_backup())
    install.set_ref(REF, "sha256:new-program")
    install.set_ref(tag, "sha256:new-program")
    install.set_container(OLD_ID)
    result = install.encore("update")
    assert result.returncode == 0, result.stdout + result.stderr
    record = install.record()
    assert install.image_of(record["image"]) == OLD_ID
    assert install.image_of(tag) is None, "the bogus record's tag is removed"


def test_an_old_style_record_counts_as_finished_when_the_server_answers_from_another_program(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "olddone")
    assert install.encore("backup", "--quiet").returncode == 0
    tag = old_style_way_back(install, OLD_ID, install.newest_backup())
    install.set_container("sha256:running-v2")
    result = install.encore("update")
    assert result.returncode == 0, result.stdout + result.stderr
    record = install.record()
    assert record["image"] != tag and install.image_of(tag) is None, "a finished record is replaced and its tag removed"


def test_an_old_style_record_is_kept_when_the_running_program_is_the_one_it_kept(tmp_path: Path) -> None:
    """The old script could tag the NEW program, so a record is kept unless another program answers."""
    install = Install(tmp_path, None, "oldkeep")
    assert install.encore("backup", "--quiet").returncode == 0
    backup = install.newest_backup()
    tag = old_style_way_back(install, OLD_ID, backup)
    install.set_container(OLD_ID)
    result = install.encore("update")
    assert result.returncode == 0, result.stdout + result.stderr
    record = install.record()
    assert record["image"] == tag and record["backup"] == msys(backup)
    assert install.image_of(tag) == OLD_ID


def backup_faults(result: subprocess.CompletedProcess[str]) -> str:
    return result.stdout + result.stderr


def no_update_started(install: Install) -> bool:
    return not any(
        " pull" in call or call.startswith("docker:tag") or call.startswith("fetch:") or " up " in f" {call} "
        for call in install.calls()
    )


def test_a_failed_backup_stops_the_update_before_anything_changes(tmp_path: Path) -> None:
    """The fault: the old command said "updating anyway". A full disk now stops it, with the reason and what to do."""
    install = Install(tmp_path, None, "full")
    compose_before = (install.root / "compose.yaml").read_bytes()
    env_before = install.env
    result = install.encore("update", fail="full")
    text = backup_faults(result)
    assert result.returncode != 0
    assert "stopped before changing anything" in text and "disk is full" in text and "--skip-backup" in text, text
    assert (install.root / "compose.yaml").read_bytes() == compose_before and install.env == env_before
    assert not (install.root / "update-record.txt").exists()
    assert no_update_started(install), install.calls()


def fake_tar(install: Install, *, cut: str, suffix: str = ".part") -> Path:
    """A `tar` that writes the whole archive and then cuts it, as a run killed while it wrote would: [cut] is "fail" (exit 137)
    or "pretend" (exit 0, so the caller keeps a file that only looks finished). Only an archive it CREATES is cut."""
    path = install.bin / "tar"
    ending = "137" if cut == "fail" else "0"
    path.write_text(
        '#!/usr/bin/env bash\nreal=/usr/bin/tar; [ -x "$real" ] || real=/bin/tar\n"$real" "$@"\ncode=$?\n'
        "[ $code -eq 0 ] || exit $code\n"
        'case " $* " in *" -c"*) ;; *) exit 0 ;; esac\n'
        'for a in "$@"; do case "$a" in *'
        + suffix
        + ') head -c 20 "$a" >"$a.cut" && mv "$a.cut" "$a"; exit '
        + ending
        + " ;; esac; done\n",
        encoding="utf-8",
        newline="\n",
    )
    path.chmod(0o755)
    return path


def test_a_backup_killed_half_way_stops_the_update_and_the_next_run_clears_the_partial_file(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "cut")
    cut = fake_tar(install, cut="fail")
    result = install.encore("update")
    text = backup_faults(result)
    assert result.returncode != 0 and "stopped before changing anything" in text, text
    assert list(install.backups.glob("*.tar.gz.part")), "the half-written archive is left as a .part file"
    assert not list(install.backups.glob("encore-backup-*.tar.gz"))
    assert no_update_started(install), install.calls()
    cut.unlink()
    again = install.encore("update")
    assert again.returncode == 0, again.stdout + again.stderr
    assert not list(install.backups.glob("*.part")) and list(install.backups.glob("encore-backup-*.tar.gz"))


def test_a_backup_file_that_is_cut_while_the_command_said_ok_is_refused(tmp_path: Path) -> None:
    """The exit code is not enough: the file itself must open and hold the databases."""
    install = Install(tmp_path, None, "sneaky")
    fake_tar(install, cut="pretend")
    result = install.encore("update")
    text = backup_faults(result)
    assert result.returncode != 0 and "stopped before changing anything" in text and "cannot be trusted" in text, text
    assert "cannot be opened" in text, text
    assert no_update_started(install), install.calls()


def test_an_update_interrupted_after_the_tag_changed_keeps_its_way_back_on_the_next_run(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "interrupted", compose=OLD_COMPOSE)
    first = install.encore("update", fail="up")
    assert first.returncode != 0 and "ENCORE_IMAGE=" in first.stderr and "ENCORE_TAG=" in first.stderr
    record = install.record()
    assert "finished" not in record, "a failed update is not marked finished"
    assert install.image_of(record["image"]) == OLD_ID
    # as after a power cut, which nothing undoes: the new program is what the tag names and what the container runs
    install.set_ref(REF, "sha256:image1")
    install.set_container("sha256:image1")
    second = install.encore("update")
    assert second.returncode == 0, second.stdout + second.stderr
    again = install.record()
    assert again["image"] == record["image"] and again["backup"] == record["backup"]


def test_with_no_container_and_no_image_the_update_refuses_before_changing_anything(tmp_path: Path) -> None:
    """Nothing is there to keep as the way back: the update stops (loudly) instead of pretending it has one."""
    install = Install(tmp_path, None, "lost")
    install.set_container(None)
    (install.state / "refs").write_text("", encoding="utf-8")
    result = install.encore("update")
    assert result.returncode != 0
    assert "The way back could not be recorded" in result.stderr and "--skip-backup" in result.stderr, result.stderr
    assert not any(call.startswith("docker:tag") for call in install.calls())
    assert not any(" up " in f" {call} " for call in install.calls())


@pytest.mark.parametrize("where", ["stopped", "absent"])
def test_the_running_program_comes_from_the_container_not_from_the_tag(tmp_path: Path, where: str) -> None:
    install = Install(tmp_path, None, where)
    install.set_ref(REF, "sha256:pulled-early")
    if where == "absent":
        install.set_container(None)
    else:
        install.stop_container()
    result = install.encore("update")
    assert result.returncode == 0, result.stdout + result.stderr
    record = install.record()
    assert install.image_of(record["image"]) == (OLD_ID if where == "stopped" else "sha256:pulled-early")


def test_a_changed_image_name_keeps_the_running_program_under_the_new_name(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "renamed")
    install.set_env(install.env + "ENCORE_IMAGE=example.invalid/other\n")
    install.ref = "example.invalid/other:main"
    install.set_ref(install.ref, OLD_ID)
    result = install.encore("update")
    assert result.returncode == 0, result.stdout + result.stderr
    record = install.record()
    assert record["image"].startswith("example.invalid/other:before-update-")
    assert install.image_of(record["image"]) == OLD_ID


def test_only_the_exact_skip_flag_is_accepted(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "flags")
    for bad in ("--skip_backup", "--skipbackup", "--skip-backup=1", "-skip-backup"):
        refused = install.encore("update", bad)
        assert refused.returncode != 0 and "Unknown option" in refused.stderr, (bad, refused.stderr)
        assert not any(" pull" in call for call in install.calls()), bad
    extra = install.encore("update", "--skip-backup", "extra")
    assert extra.returncode != 0 and "Unknown option" in extra.stderr
    assert install.encore("update", "--skip-backup").returncode == 0


def test_without_a_database_the_update_is_refused_unless_the_skip_flag_is_given(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "skip")
    (install.root / "data" / "encore.db").unlink()
    refused = install.encore("update")
    assert refused.returncode != 0 and "no database to back up" in refused.stderr, refused.stderr
    assert not any(" pull" in call for call in install.calls())
    went = install.encore("update", "--skip-backup")
    assert went.returncode == 0, went.stdout + went.stderr
    assert "No backup is made first" in went.stdout
    assert not install.backups.exists() or not list(install.backups.glob("encore-backup-*"))
    assert not any(call.startswith("tool:") for call in install.calls())


def test_skip_backup_keeps_no_record_and_offers_no_way_back(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "nobackup")
    assert install.encore("update", "--skip-backup").returncode == 0
    assert not (install.root / "update-record.txt").exists()
    assert not any("before-update" in ref for ref in install.refs()), install.refs()
    failed = install.encore("update", "--skip-backup", fail="up")
    assert failed.returncode != 0
    assert "No backup was made" in failed.stderr and "ENCORE_TAG=" not in failed.stderr, failed.stderr


def test_a_successful_restore_forgets_the_record_but_keeps_the_tag_and_env(tmp_path: Path) -> None:
    """A restore is not an update: the record is not offered again, but ENCORE_IMAGE/TAG and the tag they name stay."""
    install = Install(tmp_path, None, "restored")
    assert install.encore("update").returncode == 0
    record = install.record()
    env_image, env_tag = install.setting("ENCORE_IMAGE"), install.setting("ENCORE_TAG")
    back = install.encore("restore", record["backup"], "--yes")
    assert back.returncode == 0, back.stdout + back.stderr
    assert not (install.root / "update-record.txt").exists()
    assert install.image_of(record["image"]) == OLD_ID, "the kept tag is not removed"
    assert host_path(install, record["compose"]).exists(), "the deployment file copy is not removed"
    assert (install.setting("ENCORE_IMAGE"), install.setting("ENCORE_TAG")) == (env_image, env_tag), "no setting moved"


def test_a_restore_that_is_not_the_way_back_leaves_the_pinned_tag_alone(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "pinned")
    assert install.encore("backup", "--quiet").returncode == 0
    other = install.newest_backup()
    assert install.encore("update").returncode == 0
    install.put_setting("ENCORE_TAG", "0.5.0")
    install.set_ref(f"{REF.rsplit(':', 1)[0]}:0.5.0", "sha256:pinned")
    back = install.encore("restore", str(other), "--yes")
    assert back.returncode == 0, back.stdout + back.stderr
    assert install.setting("ENCORE_TAG") == "0.5.0", "a person's own pin is never overwritten"
    assert install.image_of(f"{REF.rsplit(':', 1)[0]}:0.5.0") == "sha256:pinned"
    assert not (install.root / "update-record.txt").exists()


def test_restore_takes_the_update_lock(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "restorelock")
    assert install.encore("backup", "--quiet").returncode == 0
    backup = install.newest_backup()
    flock = install.bin / "flock"
    flock.write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8", newline="\n")
    flock.chmod(0o755)
    result = install.encore("restore", str(backup), "--yes")
    assert result.returncode != 0 and "Another update or backup is running" in result.stderr, result.stderr


def test_the_printed_way_back_keeps_the_old_program_for_the_next_start(tmp_path: Path) -> None:
    """The whole sentence, in order, then status, then a plain start: the OLD program must still run the OLD data."""
    install = Install(tmp_path, None, "whole")
    assert install.encore("update").returncode == 0
    record = install.record()
    set_marker(install.root / "data" / "encore.db", "encore-changed-after")
    back = follow_the_sentence(install)
    assert back.returncode == 0, back.stdout + back.stderr
    assert install.setting("ENCORE_TAG") == record["image"].rpartition(":")[2], "the sentence's tag stays in .env"
    assert install.image_of(record["image"]) == OLD_ID, "the tag ENCORE_TAG names is still there"
    status = install.encore("status")
    assert status.returncode == 0, status.stdout + status.stderr
    started = install.encore("start")
    assert started.returncode == 0, started.stdout + started.stderr
    assert install.container_image() == OLD_ID, "a plain start runs the kept program"
    assert marker_of(install.root / "data" / "encore.db") == "encore-whole", "on the restored data"


def test_an_update_after_the_printed_way_back_says_what_to_set_and_keeps_the_tag(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "afterback")
    assert install.encore("update").returncode == 0
    record = install.record()
    assert follow_the_sentence(install).returncode == 0
    result = install.encore("update")
    assert result.returncode != 0
    assert "names the program kept from before an update" in result.stderr, result.stderr
    assert "ENCORE_TAG" in result.stderr and "nothing was downloaded or changed" in result.stderr
    assert install.image_of(record["image"]) == OLD_ID, "the way back is not lost"


def test_a_successful_skip_backup_update_finishes_an_earlier_record(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "skipfinish")
    assert install.encore("update", fail="up").returncode != 0
    assert install.record().get("finished") != "yes"
    went = install.encore("update", "--skip-backup")
    assert went.returncode == 0, went.stdout + went.stderr
    assert install.record().get("finished") == "yes", "a success never leaves an unfinished record"


def test_a_nothing_new_update_that_succeeds_finishes_an_earlier_record(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "noopfinish")
    assert install.encore("update", fail="up").returncode != 0
    assert install.record().get("finished") != "yes"
    assert install.encore("update", extra_env={"FAKE_SAME_IMAGE": "1"}).returncode == 0
    assert install.record().get("finished") == "yes"


def test_a_new_way_back_prunes_the_ones_nobody_can_reach(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "prune")
    dead = f"{REF.rsplit(':', 1)[0]}:before-update-19990101T000000Z-dead"
    install.set_ref(dead, "sha256:dead")
    stale = install.root / "compose.yaml.before-update-19990101T000000Z-dead"
    stale.write_text(OLD_COMPOSE, encoding="utf-8", newline="\n")
    assert install.encore("update").returncode == 0
    record = install.record()
    assert install.image_of(dead) is None and not stale.exists()
    assert install.image_of(record["image"]) == OLD_ID


def test_a_failed_pull_leaves_the_way_back_alone(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "pullfail")
    assert install.encore("update").returncode == 0
    record = (install.root / "update-record.txt").read_text(encoding="utf-8")
    install.log.write_text("", encoding="utf-8")
    result = install.encore("update", fail="pull")
    assert result.returncode != 0
    assert (install.root / "update-record.txt").read_text(encoding="utf-8") == record
    assert not any(" up " in f" {call} " for call in install.calls())


def test_the_old_command_can_be_made_safe_by_running_the_new_one_from_the_new_image(tmp_path: Path) -> None:
    """A server in the field runs its OLD encore command first, which has neither the checked backup nor the right
    way back. The instruction in docs/22: pull with the old compose, take the new command out of the new image, run THAT."""
    install = Install(tmp_path, None, "old", compose=OLD_COMPOSE)
    (install.image / "encore").write_text((DEPLOY / "encore").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    result = install.shell(old_command_steps(install))
    assert result.returncode == 0 and "block=0" in result.stdout, result.stdout + result.stderr
    record = install.record()
    assert install.image_of(record["image"]) == OLD_ID, "the manual pull moved the tag; the running program is still kept"
    assert install.container_image() != OLD_ID
    assert (install.root / "compose.yaml").read_text(encoding="utf-8") == NEW_COMPOSE
    assert (install.root / "encore-command").read_text(encoding="utf-8").startswith("#!/usr/bin/env bash")


def old_command_steps(install: Install, tmpdir: Path | None = None) -> str:
    """The block of docs/22 section 1, with this install's folder and its own temp folder. In a subshell: `set -e` must
    not stay in the person's shell, and the block's own exit status is printed after it."""
    return f"""
(
set -e
tmp="$(mktemp -p "{msys(tmpdir or install.tmp)}")"
trap 'rm -f "$tmp"' EXIT
docker compose --project-directory "$ENCORE_DIR" pull encore-server
image="$(docker compose --project-directory "$ENCORE_DIR" config --images encore-server)"
docker run --rm --entrypoint cat "$image" /app/deploy/encore >"$tmp"
[ -s "$tmp" ]
bash -n "$tmp"
bash "$tmp" update
)
printf 'block=%s\\n' "$?"
"""


def test_the_old_command_steps_stop_when_the_new_command_cannot_be_read(tmp_path: Path) -> None:
    """Not silently doing nothing: an empty file (a failed docker run) ends the block before anything is run, and the shell goes on."""
    install = Install(tmp_path, None, "empty", compose=OLD_COMPOSE)
    (install.image / "encore").unlink()
    before = install.container_image()
    result = install.shell(old_command_steps(install))
    assert result.returncode == 0, "the person's shell is not killed by the block's set -e"
    assert "block=0" not in result.stdout, result.stdout
    assert install.container_image() == before
    assert not list(tmp_path.glob("tmp*")), "the temp file is removed, even when it stops early"


def test_the_old_command_steps_stop_when_the_new_command_is_not_valid_bash(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "invalid", compose=OLD_COMPOSE)
    (install.image / "encore").write_text("this is not bash (\n", encoding="utf-8", newline="\n")
    before = install.container_image()
    result = install.shell(old_command_steps(install))
    assert result.returncode == 0 and "block=0" not in result.stdout
    assert install.container_image() == before


def test_rotation_never_deletes_the_archive_the_record_names(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "rotate")
    assert install.encore("update").returncode == 0
    assert install.encore("update", fail="up").returncode != 0
    named = host_path(install, install.record()["backup"])
    for _ in range(8):
        assert install.encore("update", fail="up").returncode != 0
    assert named.exists(), "the archive the way back names is never rotated out"
    assert host_path(install, install.record()["backup"]) == named


def test_rotation_keeps_the_named_archive_even_when_the_clock_makes_it_the_oldest(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "rotateclock")
    assert install.encore("update").returncode == 0
    assert install.encore("update", fail="up").returncode != 0
    named = host_path(install, install.record()["backup"])
    os.utime(named, (1, 1))
    for _ in range(8):
        assert install.encore("backup", "--quiet").returncode == 0
    assert named.exists()


def test_the_way_back_names_this_runs_archive_not_the_newest_by_time(tmp_path: Path) -> None:
    """The clock moved back: the archive made now can look older than one in the folder, and is still the one named."""
    install = Install(tmp_path, None, "clock")
    assert install.encore("backup", "--quiet").returncode == 0
    old = install.newest_backup()
    future = time.time() + 3600
    os.utime(old, (future, future))
    assert install.encore("update", fail="up").returncode != 0
    named = host_path(install, install.record()["backup"])
    assert named != old and named.exists()


def test_a_cut_locked_archive_left_in_the_folder_is_not_this_runs_backup(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "lockedcut")
    public, secret = new_key()
    install.lock_with(public)
    assert install.encore("backup", "--quiet").returncode == 0
    good = install.newest_backup()
    blob = good.read_bytes()
    cut = blob.index(b"--- ") + 8
    partial = install.backups / "encore-backup-20990101-000000.tar.gz.age"
    partial.write_bytes(blob[:cut])
    future = time.time() + 3600
    os.utime(partial, (future, future))
    assert install.encore("update", fail="up").returncode != 0
    assert host_path(install, install.record()["backup"]) != partial
    key_file = tmp_path / "key.txt"
    key_file.write_text(secret + "\n", encoding="utf-8", newline="\n")
    back = follow_the_sentence(install, key_file=key_file)
    assert back.returncode == 0, back.stdout + back.stderr


def fake_date(install: Install) -> None:
    """A clock stuck in one second, so two backups really get the same name."""
    path = install.bin / "date"
    path.write_text(
        '#!/usr/bin/env bash\ncase "$*" in\n  "-u +%Y%m%d-%H%M%S") echo 20260101-000000 ;;\n  *) exec /usr/bin/date "$@" ;;\nesac\n',
        encoding="utf-8",
        newline="\n",
    )
    path.chmod(0o755)


def test_two_backups_in_the_same_second_are_two_files(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "second")
    fake_date(install)
    assert install.encore("backup", "--quiet").returncode == 0
    assert install.encore("backup", "--quiet").returncode == 0
    assert len(list(install.backups.glob("encore-backup-*"))) == 2


def test_a_cut_plain_archive_is_not_locked_and_kept(tmp_path: Path) -> None:
    """A locked backup cannot be opened again without the Host's key: its plain form is checked before it is locked."""
    install = Install(tmp_path, KEY_A, "stagedcut")
    public, _ = new_key()
    install.lock_with(public)
    fake_tar(install, cut="pretend", suffix=".tar.gz")
    result = install.encore("backup")
    assert result.returncode != 0
    assert "not usable" in result.stderr, result.stderr
    assert not list(install.backups.glob("*.age")), "a backup that did not check is never locked and kept"


def test_a_record_that_cannot_be_written_stops_the_update(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "nowrite")
    (install.root / "update-record.txt").mkdir()
    result = install.encore("update")
    assert result.returncode != 0 and "The way back could not be recorded" in result.stderr, result.stderr
    assert not any(" up " in f" {call} " for call in install.calls())
    assert [ref for ref in install.refs() if "before-update" in ref] == [], "the new tag is taken back"


def test_a_kill_between_the_new_tag_and_the_record_leaves_the_old_record(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "killrecord")
    assert install.encore("update").returncode == 0
    old = (install.root / "update-record.txt").read_text(encoding="utf-8")
    mv = install.bin / "mv"
    mv.write_text(
        '#!/usr/bin/env bash\nfor a in "$@"; do case "$a" in *.update-record-*) exit 1 ;; esac; done\nexec /usr/bin/mv "$@"\n',
        encoding="utf-8",
        newline="\n",
    )
    mv.chmod(0o755)
    result = install.encore("update")
    assert result.returncode != 0 and "The way back could not be recorded" in result.stderr, result.stderr
    assert (install.root / "update-record.txt").read_text(encoding="utf-8") == old, "the old record is complete and untouched"


def test_a_second_encore_cannot_work_while_the_lock_is_held(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "locked")
    flock = install.bin / "flock"
    flock.write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8", newline="\n")
    flock.chmod(0o755)
    result = install.encore("backup", "--quiet")
    assert result.returncode != 0 and "Another update or backup is running" in result.stderr, result.stderr


def test_the_interrupted_update_test_is_red_without_the_container_read(tmp_path: Path) -> None:
    """A mutation check: with `running` taken from the tag again, the interrupted-update test must fail."""
    text = (DEPLOY / "encore").read_text(encoding="utf-8")
    old = '    running="$(running_server_image)"\n    [ -n "$running" ] || running="$(image_id_of "$image:$tag")"\n'
    assert old in text
    mutant = tmp_path / "mutant"
    shutil.copytree(DEPLOY, mutant)
    (mutant / "encore").write_text(
        text.replace(old, '    running="$(image_id_of "$image:$tag")"\n', 1), encoding="utf-8", newline="\n"
    )
    saved = DEPLOY
    globals()["DEPLOY"] = mutant
    try:
        case = tmp_path / "case"
        case.mkdir()
        with pytest.raises(AssertionError):
            test_an_interrupted_update_that_already_tagged_the_new_program_is_judged_by_the_running_one(case)
    finally:
        globals()["DEPLOY"] = saved


def test_a_backup_problem_is_named_before_anything_is_trusted(tmp_path: Path) -> None:
    """The file itself is checked: empty, cut, without a database, or at another schema version than the live one."""
    install = Install(tmp_path, None, "check")
    assert install.encore("backup", "--quiet").returncode == 0
    good = install.newest_backup()
    assert run_backup_problem(install, good) == "", "the control: a good backup has nothing wrong"
    empty = tmp_path / "empty.tar.gz"
    empty.write_bytes(b"")
    assert "empty" in run_backup_problem(install, empty)
    cut = tmp_path / "cut.tar.gz"
    cut.write_bytes(good.read_bytes()[:100])
    assert "cannot be opened" in run_backup_problem(install, cut)
    conn = sqlite3.connect(install.root / "data" / "encore.db")
    conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, at INTEGER NOT NULL)")
    conn.execute("INSERT INTO schema_migrations VALUES (2, '002', 0)")
    conn.commit()
    conn.close()
    older = tmp_path / "older.tar.gz"
    make_archive(older, schema=1)
    text = run_backup_problem(install, older)
    assert "version 1 while the one on this computer is at 2" in text, text


def make_archive(path: Path, *, schema: int) -> None:
    work = path.parent / (path.name + "-work")
    work.mkdir()
    conn = sqlite3.connect(work / "encore.db")
    conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, at INTEGER NOT NULL)")
    conn.execute("INSERT INTO schema_migrations VALUES (?, '001', 0)", (schema,))
    conn.commit()
    conn.close()
    database(work / "navidrome.db", "navidrome")
    (work / "env").write_text("A=1\n", encoding="utf-8")
    (work / "manifest.txt").write_text("format=1\n", encoding="utf-8")
    with tarfile.open(path, "w:gz") as archive:
        for member in sorted(work.iterdir()):
            archive.add(member, arcname="./" + member.name)


def run_backup_problem(install: Install, file: Path) -> str:
    text = (
        settings_block(DEPLOY / "encore")
        + "\n"
        + "\n".join(function(name) for name in ("image_ref", "backup_tool", "db_schema", "backup_problem"))
    )
    script = f'DIR="{msys(install.root)}"; BACKUP_DIR="$DIR/backups"; set -Eeuo pipefail\n{text}\nbackup_problem "{msys(file)}" "{install.ref}"'
    assert BASH is not None
    done = subprocess.run(
        [BASH, "-c", script], capture_output=True, text=True, check=False, timeout=120, env=install.env_for(), cwd=SERVER_DIR
    )
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_the_installer_tells_the_host_where_the_admin_pages_are() -> None:
    install = (DEPLOY / "install.sh").read_text(encoding="utf-8")
    assert "There is no Encore admin page" not in install
    assert "http://${HOST_IP}:${PORT}/admin" in install


# ---------------------------------------------------------------------------------------------------- the folder an install lives in (`--dir`)
# The installer may put the install anywhere, but the command it installs looked only in /opt/encore: with `--dir /srv/encore` the keys step ended in an
# error (the recovery key was never shown), the helper was not installed, and an old /opt/encore would even have been touched instead.


def test_every_call_of_the_installed_command_names_the_folder() -> None:
    calls = [
        line
        for line in (DEPLOY / "install.sh").read_text(encoding="utf-8").splitlines()
        if re.search(r"(?<![\w./])/usr/local/bin/encore\s", line)
    ]
    assert len(calls) >= 3, "the installer runs the command it installed (the keys, the helper, the nightly backup)"
    for line in calls:
        assert 'ENCORE_DIR="$DIR"' in line, f"this call would look in /opt/encore, not in the install: {line}"


def test_the_installer_records_the_folder_for_a_later_plain_encore(tmp_path: Path) -> None:
    """A person who runs `encore` later must reach the install `--dir` made, not only /opt/encore: the folder is recorded once, in a fixed place."""
    body = function("record_install_dir", DEPLOY / "install.sh")
    record = tmp_path / "etc" / "encore" / "install-dir"
    install_dir = tmp_path / "srv" / "encore"
    script = f"DIR={install_dir.as_posix()}; DIR_FILE={record.as_posix()}; set -Eeuo pipefail\n{body}\nrecord_install_dir"
    done = subprocess.run([BASH, "-c", script], capture_output=True, text=True, check=False, timeout=60)
    assert done.returncode == 0, done.stderr
    assert record.read_text(encoding="utf-8") == install_dir.as_posix() + "\n"


def test_a_plain_encore_finds_an_install_outside_opt_encore(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "found")
    record = tmp_path / "install-dir"
    record.write_text(install.root.as_posix() + "\n", encoding="utf-8", newline="\n")
    found = install.encore("status", extra_env={"ENCORE_DIR": "", "ENCORE_DIR_FILE": msys(record)})
    assert found.returncode == 0, found.stdout + found.stderr
    assert "not installed here" not in found.stdout + found.stderr
    # A folder named for this one call wins over the record.
    record.write_text((tmp_path / "the-other-install").as_posix() + "\n", encoding="utf-8", newline="\n")
    chosen = install.encore("status", extra_env={"ENCORE_DIR_FILE": msys(record)})
    assert chosen.returncode == 0, chosen.stdout + chosen.stderr


def test_a_persons_backup_does_not_print_the_machine_line(tmp_path: Path) -> None:
    """`archive=...` is how the update finds the exact backup it just made: a person running `encore backup` has no use for it."""
    install = Install(tmp_path, KEY_A, "person")
    for args in (("backup",), ("backup", "--quiet")):
        result = install.encore(*args)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "archive=" not in result.stdout, f"a machine line was shown to a person: {args}"


def choose(
    tmp_path: Path,
    dir_: str,
    *,
    given: bool,
    record: Path,
    containers: tuple[str, ...] = (),
    command: bool = False,
    default: str = "/opt/encore",
) -> subprocess.CompletedProcess[str]:
    """Runs the installer's own choice of folder, and its refusal of a second install, in `tmp_path`. `containers` are the folders Docker says the Encore
    containers were made from, `command` whether the `encore` command is installed. Prints the folder it settled on."""
    stubs = tmp_path / "docker-stub"
    stubs.mkdir(exist_ok=True)
    (stubs / "labels").write_text("".join(f"{folder}\n" for folder in containers), encoding="utf-8", newline="\n")
    (stubs / "docker").write_text(
        f'#!/bin/sh\ncase "$*" in "ps -a --filter label=com.docker.compose.project=encore "*) cat "{msys(stubs)}/labels" ;; esac\n',
        encoding="utf-8",
        newline="\n",
    )
    (stubs / "docker").chmod(0o755)
    installed = stubs / "encore-command"
    if command:
        installed.write_text("#!/bin/sh\n", encoding="utf-8", newline="\n")
        installed.chmod(0o755)
    else:
        installed.unlink(missing_ok=True)
    text = (DEPLOY / "install.sh").read_text(encoding="utf-8")
    names = [
        name for name in ("recorded_install", "live_install", "settle_dir", "refuse_second_install") if f"\n{name}()" in text
    ]
    body = "\n".join(function(name, DEPLOY / "install.sh") for name in names)
    refuse = "refuse_second_install" if "refuse_second_install" in names else ":"
    script = (
        f"set -Eeuo pipefail; PATH='{msys(stubs)}':$PATH; DIR='{dir_}'; DIR_GIVEN={int(given)}; DIR_FILE='{msys(record)}'\n"
        f"ENCORE_CMD='{msys(installed)}'; DEFAULT_DIR='{default}'; die() {{ printf '%s\\n' \"$*\" >&2; exit 1; }}\n"
        f"{body}\nsettle_dir\n{refuse}\nprintf '%s' \"$DIR\""
    )
    return subprocess.run([BASH, "-c", script], cwd=tmp_path, capture_output=True, text=True, check=False, timeout=60)


def settled(tmp_path: Path, dir_: str, **kwargs: object) -> str:
    done = choose(tmp_path, dir_, **kwargs)  # type: ignore[arg-type]
    assert done.returncode == 0, done.stderr
    return done.stdout


def an_install(tmp_path: Path, name: str) -> str:
    folder = tmp_path / name
    folder.mkdir()
    (folder / ".env").write_text('ENCORE_PORT="4533"\n', encoding="utf-8", newline="\n")
    return msys(folder)


def test_a_relative_dir_is_recorded_as_an_absolute_one(tmp_path: Path) -> None:
    """A recorded `encore` would mean another folder from wherever a later `encore` is typed."""
    chosen = settled(tmp_path, "encore", given=True, record=tmp_path / "no-record")
    assert chosen.startswith("/") and chosen.endswith("/encore"), chosen


def test_running_the_installer_again_without_dir_returns_to_the_recorded_install(tmp_path: Path) -> None:
    """ "Run the same command again" must not make a second install in /opt/encore beside the one in another folder."""
    kept = an_install(tmp_path, "kept")
    record = tmp_path / "install-dir"
    record.write_text(kept + "\n", encoding="utf-8", newline="\n")
    assert settled(tmp_path, "/opt/encore", given=False, record=record) == kept
    (tmp_path / "kept" / ".env").unlink()
    assert settled(tmp_path, "/opt/encore", given=False, record=record) == "/opt/encore", (
        "a record with no install behind it is ignored"
    )


@pytest.mark.parametrize("sign", ["containers", "recorded", "default"])
def test_a_second_install_into_another_folder_is_refused(tmp_path: Path, sign: str) -> None:
    """One computer holds one: the containers, the helper's units and the nightly timer have one name each, so a second would take over the first."""
    first = an_install(tmp_path, "first")
    record = tmp_path / "install-dir"
    if sign == "recorded":
        record.write_text(first + "\n", encoding="utf-8", newline="\n")
    done = choose(
        tmp_path,
        msys(tmp_path / "second"),
        given=True,
        record=record,
        containers=(first,) if sign == "containers" else (),
        command=sign != "containers",
        default=first if sign == "default" else "/opt/encore",
    )
    assert done.returncode != 0, "a second install was accepted"
    assert f"already installed in {first}" in done.stderr and f"ENCORE_DIR={first} encore uninstall" in done.stderr, done.stderr


def test_an_existing_install_is_neither_refused_nor_moved(tmp_path: Path) -> None:
    """Installing again, to update or repair, over every kind of install that can be there already."""
    none = tmp_path / "no-record"
    default = an_install(tmp_path, "default")
    # the default folder, from before folders were recorded
    for given in (False, True):
        assert (
            settled(tmp_path, default, given=given, record=none, containers=(default,), command=True, default=default) == default
        )
    # an earlier --dir install with no record: with the same --dir, and without it
    other = an_install(tmp_path, "other")
    assert settled(tmp_path, other, given=True, record=none, containers=(other,), command=True, default=default) == other
    assert settled(tmp_path, default, given=False, record=none, containers=(other,), command=True, default=default) == other
    # the same folder typed with a slash at the end, or through a link, is the same install and keeps the name it was given
    assert settled(tmp_path, other + "/", given=True, record=none, containers=(other,)) == other
    if os.name != "nt":
        (tmp_path / "link").symlink_to(tmp_path / "other")
        assert settled(tmp_path, msys(tmp_path / "link"), given=True, record=none, containers=(other,)).endswith("/link")


@pytest.mark.parametrize("old_is", ["recorded", "default"])
def test_the_folder_typed_again_is_not_refused_for_another_that_is_not_running(tmp_path: Path, old_is: str) -> None:
    """With no containers (a failed download, Docker stopped), an old folder's leftover settings must not beat the install the person names."""
    old, mine = an_install(tmp_path, "old"), an_install(tmp_path, "mine")
    record = tmp_path / "install-dir"
    if old_is == "recorded":
        record.write_text(old + "\n", encoding="utf-8", newline="\n")
    default = old if old_is == "default" else "/opt/encore"
    assert settled(tmp_path, mine, given=True, record=record, command=True, default=default) == mine
    # containers from the old folder say that it is the one in use
    refused = choose(tmp_path, mine, given=True, record=record, containers=(old,), command=True, default=default)
    assert refused.returncode != 0 and f"already installed in {old}" in refused.stderr, refused.stderr


def test_after_a_plain_uninstall_another_folder_may_be_chosen(tmp_path: Path) -> None:
    """The data and the record stay, but nothing runs and the command is gone: nothing can be taken over."""
    kept = an_install(tmp_path, "kept")
    record = tmp_path / "install-dir"
    record.write_text(kept + "\n", encoding="utf-8", newline="\n")
    fresh = msys(tmp_path / "fresh")
    assert settled(tmp_path, fresh, given=True, record=record) == fresh


def test_somebody_elses_containers_of_the_same_name_are_not_an_install(tmp_path: Path) -> None:
    theirs = tmp_path / "theirs"
    theirs.mkdir()
    (theirs / ".env").write_text("THEIR_SETTING=1\n", encoding="utf-8")
    mine = msys(tmp_path / "mine")
    assert settled(tmp_path, mine, given=True, record=tmp_path / "no-record", containers=(msys(theirs),)) == mine


def test_the_second_install_is_refused_before_anything_is_changed() -> None:
    install = (DEPLOY / "install.sh").read_text(encoding="utf-8")
    first = install.index("\nrefuse_second_install\n")
    assert first < install.index("Something else already uses port"), "the port check would send them to --port instead"
    again = install.index("\nrefuse_second_install\n", first + 1)
    assert again < install.index('docker pull "$IMAGE') < install.index("mv /usr/local/bin/encore.new")


def test_asking_for_sudo_keeps_the_folder_the_person_named(tmp_path: Path) -> None:
    """sudo drops the environment: without handing it on, `ENCORE_DIR=/srv/x encore status` would be about another install."""
    text = (DEPLOY / "encore").read_text(encoding="utf-8")
    start = text.index('if [ "$(id -u)" != 0 ]')
    block = text[start : text.index("\nfi\n", start) + 4]
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for name, body in (("id", "echo 1000"), ("sudo", 'printf "%s\\n" "$@"')):
        (stubs / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8", newline="\n")
        (stubs / name).chmod(0o755)
    runner = tmp_path / "runner.sh"
    runner.write_text(f'PATH="{msys(stubs)}:$PATH"\n{block}', encoding="utf-8", newline="\n")

    def asked(folder: str, record: str = "") -> list[str]:
        env = {**os.environ, "ENCORE_DIR": folder, "ENCORE_DIR_FILE": record}
        done = subprocess.run([BASH, msys(runner), "status"], env=env, capture_output=True, text=True, check=False, timeout=60)
        assert done.returncode == 0, done.stderr
        return done.stdout.splitlines()

    assert asked("", "/srv/my record")[0] == "ENCORE_DIR_FILE=/srv/my record"
    assert asked("/srv/my music", "/srv/record")[:2] == ["ENCORE_DIR=/srv/my music", "ENCORE_DIR_FILE=/srv/record"]

    assert asked("/srv/other")[0] == "ENCORE_DIR=/srv/other"
    assert asked("")[0].endswith("runner.sh"), "with no folder named, sudo gets the command as before"


def test_the_unit_line_keeps_a_folder_with_a_space_or_a_percent_sign() -> None:
    """Both systemd units name the install's folder: unquoted, a space would cut it and `%` would be read as systemd's own sign."""
    body = function("unit_env", DEPLOY / "encore")
    script = f"set -Eeuo pipefail; DIR='/srv/my music|&%x'\n{body}\nunit_env"
    done = subprocess.run([BASH, "-c", script], capture_output=True, text=True, check=False, timeout=60)
    assert done.stdout == 'Environment="ENCORE_DIR=/srv/my music|&%%x"\n', done.stdout + done.stderr
    text = (DEPLOY / "encore").read_text(encoding="utf-8")
    assert text.count("\n$(unit_env)\n") == 2, "the nightly backup and the helper session both use it"


def test_a_relative_encore_dir_is_written_into_the_system_units_in_full(tmp_path: Path) -> None:
    """systemd starts a unit from another folder, so a relative one would name nothing."""
    install = Install(tmp_path, KEY_A, "relative")
    install.put_setting("ENCORE_HELPER_GID", "999")
    units = tmp_path / "units"
    result = install.encore(
        "helper",
        "install",
        "--files-only",
        extra_env={
            "ENCORE_DIR": os.path.relpath(install.root, SERVER_DIR).replace(os.sep, "/"),
            "ENCORE_UNIT_DIR": msys(units),
            "ENCORE_TMPFILES_DIR": msys(tmp_path / "tmpfiles"),
        },
    )
    assert result.returncode == 0, result.stdout + result.stderr
    unit = (units / "encore-helper@.service").read_text(encoding="utf-8")
    line = next(line for line in unit.splitlines() if line.startswith("Environment="))
    assert line.startswith('Environment="ENCORE_DIR=/') and line.endswith('/install-relative"') and ".." not in line, line


@pytest.mark.parametrize("ending", ["a backup", "a restore", "a restore that stops with an error"])
def test_a_folder_with_an_apostrophe_leaves_no_temporary_copies(tmp_path: Path, ending: str) -> None:
    """The copies hold the accounts and keys, so they go when the command ends, whatever the folder is called."""
    install = Install(tmp_path, KEY_A, "sam's")
    result = install.encore("backup", "--quiet")
    assert result.returncode == 0, result.stdout + result.stderr
    assert not list(install.root.glob(".backup-*")), "temporary copies were left behind"
    if ending == "a backup":
        return
    if ending == "a restore":
        result = install.encore("restore", msys(install.newest_backup()), "--yes")
        assert result.returncode == 0, result.stdout + result.stderr
    else:
        broken = tmp_path / "broken.tar.gz"
        broken.write_bytes(b"not a backup")
        result = install.encore("restore", msys(broken), "--yes")
        assert result.returncode != 0
    assert not list(install.root.glob(".restore-*")), "temporary copies were left behind"


def test_the_folder_is_recorded_only_once_the_server_runs_and_only_removed_with_the_data() -> None:
    install = (DEPLOY / "install.sh").read_text(encoding="utf-8")
    recorded = install.index("\nrecord_install_dir\n")
    assert install.index('ok "Encore is running"') < recorded, "a failed run must not hide a working install"
    assert not re.search(r"\bdie \"", install[recorded:]), "recorded only after the last step that can end the install"
    uninstall = function("cmd_uninstall", DEPLOY / "encore")
    assert uninstall.index("forget_install_dir") < uninstall.index("rm -f /usr/local/bin/encore")
    assert re.search(r"forget_install_dir\n    fi\n", uninstall), "a plain uninstall keeps the data, so the folder stays recorded"


def test_uninstalling_forgets_the_folder_only_when_it_names_this_install(tmp_path: Path) -> None:
    body = function("forget_install_dir", DEPLOY / "encore")
    record = tmp_path / "install-dir"
    install_dir = tmp_path / "install"
    script = f"DIR={install_dir.as_posix()}; DIR_FILE={record.as_posix()}; set -Eeuo pipefail\n{body}\nforget_install_dir"
    record.write_text(install_dir.as_posix() + "\n", encoding="utf-8", newline="\n")
    assert subprocess.run([BASH, "-c", script], check=False, timeout=60).returncode == 0
    assert not record.exists(), "the record of the install that was removed is gone"
    record.write_text((tmp_path / "other-install").as_posix() + "\n", encoding="utf-8", newline="\n")
    assert subprocess.run([BASH, "-c", script], check=False, timeout=60).returncode == 0
    assert record.exists(), "another install's record is not removed"


def test_a_backup_tells_the_server_what_only_the_computer_knows(tmp_path: Path) -> None:
    """The container sees only /data and /music: the computer leaves host-status.json in /data (docs/36 section 2) and the server reads it as the Home page's facts."""
    install = Install(tmp_path, KEY_A, "told")
    public, _ = new_key()
    install.lock_with(public)
    install.set_env(install.env + "ENCORE_AWAY_URL=https://our-music.tail1234.ts.net\n")
    assert install.encore("backup", "--quiet").returncode == 0
    data = install.root / "data"
    assert json.loads((data / "host-status.json").read_text(encoding="utf-8"))["writtenAt"] > 0
    status = host_status.read(data)
    assert status is not None and status.fresh(now_ms() + 1000)
    assert status.last_backup is not None and status.last_backup.locked is True and status.last_backup.bytes > 0
    assert abs(status.last_backup.at - now_ms()) < 120_000
    assert status.away_address == "https://our-music.tail1234.ts.net" and status.away_key_expires_at is None, (
        "no tailscale here: no invented expiry"
    )
    assert status.backup_key_made_at is not None
    assert not list(data.glob(".host-status-*")), "no half-written file is left"


@pytest.mark.parametrize(("stored", "told"), [("1", True), ("0", False), (None, None)])
def test_the_computer_tells_the_server_whether_it_backs_up_every_night(
    tmp_path: Path, stored: str | None, told: bool | None
) -> None:
    install = Install(tmp_path, KEY_A, "nightly")
    if stored is not None:
        install.set_env(install.env + f"ENCORE_AUTOBACKUP={stored}\n")
    assert install.encore("backup", "--quiet").returncode == 0
    status = host_status.read(install.root / "data")
    assert status is not None and status.nightly_backup is told


def test_a_plain_backup_is_told_as_not_locked_and_an_odd_address_is_never_written(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "odd")
    pwned = tmp_path / "pwned"
    poisons = (
        f"https://x.example/$(touch {msys(pwned)})",
        f"https://x.example/`touch {msys(pwned)}`",
        f"https://x.example/;touch {msys(pwned)};",
        'https://x.example/"}',
    )
    for poison in poisons:
        install.set_env(install.env + f"ENCORE_AWAY_URL={poison}\n")
        assert install.encore("backup", "--quiet").returncode == 0
        raw = json.loads((install.root / "data" / "host-status.json").read_text(encoding="utf-8"))
        assert raw["lastBackup"]["locked"] is False and "away" not in raw and "backupKey" not in raw, poison
    assert not pwned.exists(), "nothing in the address was ever run"


FAKE_TAILSCALE_STATUS = {
    "Version": "1.80.0",
    "BackendState": "Running",
    "Self": {"ID": "n1", "HostName": "server", "Online": True},
    "Peer": {"nodekey:a": {"ID": "n2", "HostName": "phone", "KeyExpiry": "2031-01-01T00:00:00Z"}},
}


def install_fake_tailscale(install: Install, self_expiry: str | None) -> None:
    """A `tailscale` on this computer's PATH that answers `status --json` as the real one lays it out: Self first, then the Peer map, whose own KeyExpiry must never be taken."""
    status = {**FAKE_TAILSCALE_STATUS, "Self": {**FAKE_TAILSCALE_STATUS["Self"], "KeyExpiry": self_expiry}}
    body = json.dumps(status, indent=2)
    script = '#!/usr/bin/env bash\nif [ "$1 $2" = "status --json" ]; then cat <<\'JSON\'\n' + body + "\nJSON\nelse exit 0; fi\n"
    (install.bin / "tailscale").write_text(script, encoding="utf-8", newline="\n")
    (install.bin / "tailscale").chmod(0o755)


def test_the_away_key_expiry_comes_from_tailscale_on_this_computer(tmp_path: Path) -> None:
    """The Tailscale that gives the away address runs on the host (`encore funnel`), so its key's end is read there and told to the server: the Home page's 'key expires in N days'."""
    install = Install(tmp_path, KEY_A, "tskey")
    install.set_env(install.env + "ENCORE_AWAY_URL=https://our-music.tail1234.ts.net\n")
    ends = datetime.now(UTC).replace(microsecond=0) + timedelta(days=40)
    install_fake_tailscale(install, ends.strftime("%Y-%m-%dT%H:%M:%SZ"))
    assert install.encore("backup", "--quiet").returncode == 0
    status = host_status.read(install.root / "data")
    assert status is not None and status.away_address == "https://our-music.tail1234.ts.net"
    assert status.away_key_expires_at == int(ends.timestamp()) * 1000, "the node's own key, not a peer's"


def test_a_key_that_never_expires_is_not_given_the_expiry_of_a_peer(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "tsnull")
    install.set_env(install.env + "ENCORE_AWAY_URL=https://our-music.tail1234.ts.net\n")
    install_fake_tailscale(install, None)
    assert install.encore("backup", "--quiet").returncode == 0
    status = host_status.read(install.root / "data")
    assert status is not None and status.away_address is not None and status.away_key_expires_at is None


def test_update_restore_and_secure_write_the_status_too(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "all")
    assert install.encore("secure", "--installer").returncode == 0
    assert host_status.read(install.root / "data") is not None
    status_file = install.root / "data" / "host-status.json"
    status_file.unlink()
    assert install.encore("update").returncode == 0
    assert host_status.read(install.root / "data") is not None, "update writes it"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such file modes")
def test_what_a_restore_sets_aside_is_closed_to_other_accounts_and_so_is_what_one_set_aside_before(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "one")
    earlier = install.root / "before-restore-20260101-000000"
    own = install.root / "a-folder-of-the-persons"
    for folder in (earlier, own):
        folder.mkdir()
        folder.chmod(0o755)
    assert install.encore("backup", "--quiet").returncode == 0
    assert earlier.stat().st_mode & 0o777 == 0o700
    archive = next(install.backups.glob("encore-backup-*"))
    result = install.encore("restore", str(archive), "--yes")
    assert result.returncode == 0, result.stdout + result.stderr
    aside = [folder for folder in install.root.glob("before-restore-*") if folder != earlier]
    assert len(aside) == 1 and aside[0].stat().st_mode & 0o777 == 0o700
    assert own.stat().st_mode & 0o777 == 0o755, "only Encore's own folders are touched"
