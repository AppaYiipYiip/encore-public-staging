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
import sqlite3
import subprocess
import sys
import tarfile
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
            case " $* " in
                *" -a "* | *" -aq "*) container ;;
                *) [ -f "$state/stopped" ] || container ;;
            esac
            ;;
        config) if [[ " $* " == *" --images "* ]]; then echo "$ref"; fi ;;
        pull) if [ "${FAKE_SAME_IMAGE:-}" != 1 ]; then set_ref "$ref" "$(new_image)"; fi ;;
        up)
            rm -f "$state/stopped"
            set_ref "$ref" "$(resolve "$ref")" 2>/dev/null || true
            resolve "$ref" >"$state/container"
            if [ "${FAKE_FAIL:-}" = up ]; then log "docker:compose up"; exit 1; fi
            ;;
        stop) [ -f "$state/container" ] && : >"$state/stopped" ;;
        down) rm -f "$state/container" "$state/stopped" ;;
    esac
    log "docker:$original"
    exit 0
fi
if [ "${1:-}" = inspect ] && [ "${2:-}" = --format ]; then
    log "docker:inspect"
    container
    exit $?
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
    *" -w "*) printf 200 ;;
    *) printf '{"serverVersion":"9.9.9"}' ;;
esac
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
    for name in ("docker", "id", "curl", "chown", "ip", "fakepython"):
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

    def newest_backup(self) -> Path:
        files = [p for p in self.backups.iterdir() if re.fullmatch(r"encore-backup-.*\.tar\.gz(\.age)?", p.name)]
        return max(files, key=lambda p: p.stat().st_mtime)

    def set_env(self, text: str) -> None:
        (self.root / ".env").write_text(text, encoding="utf-8", newline="\n")

    @property
    def env(self) -> str:
        return (self.root / ".env").read_text(encoding="utf-8")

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
        default = {
            "PATH": f"{msys(self.bin)}:/usr/bin:/bin",
            "ENCORE_DIR": msys(self.root),
            "ENCORE_BIN": msys(self.root / "encore-command"),
            "FAKE_PYTHON": msys(self.bin / "fakepython"),
            "FAKE_IMAGE_DIR": msys(self.image),
            "FAKE_LOG": msys(self.log),
            "FAKE_DOCKER_STATE": msys(self.state),
            "FAKE_REF": self.ref,
            "FAKE_PING": "ok",
            "FAKE_FAIL": "",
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
    kept = next(i for i, call in enumerate(calls) if call.startswith("docker:tag ") and call.endswith(":before-update"))
    pulled = next(i for i, call in enumerate(calls) if " pull" in call and call.startswith("docker:compose"))
    assert first_backup < kept < pulled, f"the running program is kept under its own name before the pull moves the tag: {calls}"
    record = (install.root / "update-record.txt").read_text(encoding="utf-8")
    assert "image=ghcr.io/appayiipyiip/encore-server:before-update" in record
    assert f"backup={install.backups}" in record.replace("\\", "/") or "backup=" in record and ".tar.gz" in record
    assert "A backup was made first" in result.stdout
    assert list(install.backups.iterdir()), "the backup exists"
    assert (install.root / "compose.yaml").read_text(encoding="utf-8") == NEW_COMPOSE
    assert (install.root / "compose.yaml.before-update").read_text(encoding="utf-8") == OLD_COMPOSE
    key = re.search(r'^ENCORE_PASSWORD_KEY="([A-Za-z0-9]{48})"$', install.env, flags=re.M)
    assert key is not None, install.env
    assert install.mark.read_text(encoding="utf-8").strip() == fingerprint(key.group(1)), (
        "the key is marked after the start that proved it"
    )
    assert "Your backups are not locked yet" in result.stdout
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


def test_when_the_new_version_does_not_start_the_way_back_names_the_old_program_the_old_file_and_the_backup(
    tmp_path: Path,
) -> None:
    """The old deployment file alone starts the NEW program again (the tag moves), so the sentence needs the kept image, the file and the backup made first."""
    install = Install(tmp_path, None, "stuck", compose=OLD_COMPOSE)
    result = install.encore("update", fail="up")
    assert result.returncode != 0
    text = result.stderr
    assert (
        "ENCORE_TAG=before-update" in text
        and "compose.yaml.before-update" in text
        and "sudo encore restore" in text
        and ".tar.gz" in text
    ), text
    record = (install.root / "update-record.txt").read_text(encoding="utf-8")
    assert "backup=" in record and ".tar.gz" in record and "image=" in record
    assert (install.root / "compose.yaml.before-update").read_text(encoding="utf-8") == OLD_COMPOSE


def before_update_ref() -> str:
    return f"{REF.rsplit(':', 1)[0]}:before-update"


def test_the_way_back_finds_the_old_program_on_the_old_data(tmp_path: Path) -> None:
    """The fault: the tag already names a newer program than the one the container runs (a pull, or a changed ENCORE_TAG), so a
    `before-update` taken from the tag is the NEW program; the way back then starts it on the restored old data and migrates it again."""
    install = Install(tmp_path, None, "back")
    install.set_ref(REF, "sha256:pulled-early")
    result = install.encore("update")
    assert result.returncode == 0, result.stdout + result.stderr
    assert install.image_of(before_update_ref()) == OLD_ID, "the program the container was started from, not the tag"
    record = dict(
        line.split("=", 1)
        for line in (install.root / "update-record.txt").read_text(encoding="utf-8").splitlines()
        if "=" in line
    )
    backup = install.newest_backup()
    assert Path(record["backup"]).name == backup.name
    # the new program changed the databases, as its migrations would
    set_marker(install.root / "data" / "encore.db", "encore-after-update")
    set_marker(install.root / "navidrome" / "navidrome.db", "navidrome-after-update")
    # exactly the way back the sentence names
    install.set_env(install.env + "ENCORE_TAG=before-update\n")
    (install.root / "compose.yaml").write_text(
        (install.root / "compose.yaml.before-update").read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
    )
    back = install.encore("restore", str(backup), "--yes", extra_env={"FAKE_REF": before_update_ref()})
    assert back.returncode == 0, back.stdout + back.stderr
    assert marker_of(install.root / "data" / "encore.db") == "encore-back"
    assert marker_of(install.root / "navidrome" / "navidrome.db") == "navidrome-back"
    assert install.container_image() == OLD_ID, "the old program runs on the old data"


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
    assert install.image_of(before_update_ref()) is None
    assert no_update_started(install), install.calls()


def fake_tar(install: Install, *, cut: str) -> Path:
    """A `tar` that writes the whole archive and then cuts it, as a run killed while it wrote would: [cut] is "fail" (exit 137)
    or "pretend" (exit 0, so the caller keeps a file that only looks finished)."""
    path = install.bin / "tar"
    ending = "137" if cut == "fail" else "0"
    path.write_text(
        '#!/usr/bin/env bash\nreal=/usr/bin/tar; [ -x "$real" ] || real=/bin/tar\n"$real" "$@"\ncode=$?\n'
        "[ $code -eq 0 ] || exit $code\n"
        'for a in "$@"; do case "$a" in *.part) head -c 20 "$a" >"$a.cut" && mv "$a.cut" "$a"; exit '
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


def test_a_second_update_keeps_the_first_way_back(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "twice", compose=OLD_COMPOSE)
    assert install.encore("update").returncode == 0
    record = (install.root / "update-record.txt").read_text(encoding="utf-8")
    first_backup = install.newest_backup()
    assert install.image_of(before_update_ref()) == OLD_ID
    second = install.encore("update")
    assert second.returncode == 0, second.stdout + second.stderr
    assert (install.root / "update-record.txt").read_text(encoding="utf-8") == record, "the first way back is not replaced"
    assert install.image_of(before_update_ref()) == OLD_ID, "not the program the second run started from"
    assert first_backup.exists(), "a backup made in the same second does not overwrite the one a way back needs"
    assert (install.root / "compose.yaml.before-update").read_text(encoding="utf-8") == OLD_COMPOSE


def test_an_update_to_the_same_version_keeps_the_running_program_and_makes_a_backup(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "same")
    result = install.encore("update", extra_env={"FAKE_SAME_IMAGE": "1"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert install.image_of(before_update_ref()) == OLD_ID
    record = (install.root / "update-record.txt").read_text(encoding="utf-8")
    assert "image=" in record and "backup=" in record and list(install.backups.glob("encore-backup-*"))


def test_an_update_interrupted_after_the_tag_changed_keeps_its_way_back_on_the_next_run(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "interrupted", compose=OLD_COMPOSE)
    first = install.encore("update", fail="up")
    assert first.returncode != 0 and "ENCORE_TAG=before-update" in first.stderr
    record = (install.root / "update-record.txt").read_text(encoding="utf-8")
    assert install.image_of(before_update_ref()) == OLD_ID
    assert install.container_image() != OLD_ID, "the failed start already moved the container to the new program"
    second = install.encore("update")
    assert second.returncode == 0, second.stdout + second.stderr
    assert install.image_of(before_update_ref()) == OLD_ID
    assert (install.root / "update-record.txt").read_text(encoding="utf-8") == record
    assert (install.root / "compose.yaml.before-update").read_text(encoding="utf-8") == OLD_COMPOSE


def test_with_no_container_and_no_image_the_sentence_says_there_is_no_way_back(tmp_path: Path) -> None:
    install = Install(tmp_path, None, "lost")
    install.set_container(None)
    (install.state / "refs").write_text("", encoding="utf-8")
    result = install.encore("update", fail="up")
    assert result.returncode != 0
    assert "There is no way back" in result.stderr, result.stderr
    assert not any(call.startswith("docker:tag") for call in install.calls())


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
    assert install.image_of(before_update_ref()) == (OLD_ID if where == "stopped" else "sha256:pulled-early")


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


def test_the_old_command_can_be_made_safe_by_running_the_new_one_from_the_new_image(tmp_path: Path) -> None:
    """A server in the field runs its OLD encore command first, which keeps no good way back. The instruction in docs/22: pull with
    the old compose, take the new command out of the new image, run THAT for the update. Proved with the real script and the fake."""
    install = Install(tmp_path, None, "old", compose=OLD_COMPOSE)
    (install.image / "encore").write_text((DEPLOY / "encore").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    new = tmp_path / "encore-new"
    steps = f"""
set -e
docker compose --project-directory "$ENCORE_DIR" pull encore-server
image="$(docker compose --project-directory "$ENCORE_DIR" config --images encore-server)"
docker run --rm --entrypoint cat "$image" /app/deploy/encore > "{msys(new)}"
chmod 755 "{msys(new)}"
bash "{msys(new)}" update
"""
    result = install.shell(steps)
    assert result.returncode == 0, result.stdout + result.stderr
    assert install.image_of(before_update_ref()) == OLD_ID, "the manual pull moved the tag; the running program is still kept"
    assert install.container_image() != OLD_ID
    assert (install.root / "compose.yaml").read_text(encoding="utf-8") == NEW_COMPOSE
    assert (install.root / "encore-command").read_text(encoding="utf-8").startswith("#!/usr/bin/env bash")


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
