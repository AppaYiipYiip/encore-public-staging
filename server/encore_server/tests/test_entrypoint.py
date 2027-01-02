"""The container's entrypoint (P3-25): which groups the server keeps when it drops root.

Found by the real-install job (27 Nov 2026), invisible to every other test: the entrypoint started the server with `setpriv --init-groups`, which resets the supplementary groups, so the one
group that `compose.helper.yaml`'s `group_add` gave the container (the helper socket's group, mode 660) was dropped and the running server got `Permission denied` on the socket, while
`docker compose exec` (root, which ignores permissions) worked. The entrypoint now keeps exactly that group, and nothing else (not root's group 0), and only when it is a number.
"""

from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path

import pytest

from tests.test_deploy_flow import msys
from tests.test_deploy_scripts import BASH

pytestmark = pytest.mark.skipif(BASH is None, reason="needs bash")

ENTRYPOINT = Path(__file__).resolve().parent.parent / "entrypoint.sh"


def run(
    tmp_path: Path, uid: str, gid: str | None, data: Path | None = None
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "setpriv.log"
    log.write_text("", encoding="utf-8")
    stubs = {
        "id": f"#!/usr/bin/env bash\necho {uid}\n",
        "stat": "#!/usr/bin/env bash\necho 1000\n",
        "chown": "#!/usr/bin/env bash\nexit 0\n",
        "setpriv": f'#!/usr/bin/env bash\necho "$*" >>"{msys(log)}"\n',
    }
    for name, body in stubs.items():
        path = bin_dir / name
        path.write_text(body, encoding="utf-8", newline="\n")
        path.chmod(0o755)
    env = {"PATH": f"{msys(bin_dir)}:/usr/bin:/bin"}
    if gid is not None:
        env["ENCORE_HELPER_GID"] = gid
    # never the real /data of whatever computer runs the tests
    env["ENCORE_DATA_DIR"] = msys(data or tmp_path / "no-data")
    assert BASH is not None
    done = subprocess.run(
        [BASH, str(ENTRYPOINT), "the-server", "--flag"], capture_output=True, text=True, check=False, timeout=30, env=env
    )
    return done, log.read_text(encoding="utf-8").splitlines()


def test_without_a_helper_the_server_keeps_no_group(tmp_path: Path) -> None:
    done, calls = run(tmp_path, "0", None)
    assert done.returncode == 0, done.stderr
    assert calls == ["--reuid=1000 --regid=1000 --clear-groups the-server --flag"]


def test_with_a_helper_the_server_keeps_that_one_group_and_no_other(tmp_path: Path) -> None:
    done, calls = run(tmp_path, "0", "1234")
    assert done.returncode == 0, done.stderr
    assert calls == ["--reuid=1000 --regid=1000 --groups=1234 the-server --flag"]
    assert "--init-groups" not in calls[0] and "--keep-groups" not in calls[0], (
        "the group the compose file gave is kept; root's own group 0 never is"
    )


@pytest.mark.parametrize("gid", ["12;touch x", "abc", "1 2", "-1", "0x10", "12" + chr(10) + "34", "0", "00", "007"])
def test_a_group_id_that_is_not_a_number_is_never_used(tmp_path: Path, gid: str) -> None:
    done, calls = run(tmp_path, "0", gid)
    assert done.returncode == 0
    assert calls == ["--reuid=1000 --regid=1000 --clear-groups the-server --flag"]
    assert "not a usable group number" in done.stderr


def test_when_it_is_not_started_as_root_it_just_runs_the_command(tmp_path: Path) -> None:
    done, calls = run(tmp_path, "1000", "1234")
    assert calls == [], "no privilege to drop"
    assert done.returncode != 0 or "the-server" in (done.stdout + done.stderr), (
        "it tried to run the command itself (there is no such program here)"
    )


def test_the_compose_override_gives_the_container_the_group_as_a_group_and_as_a_number_for_the_entrypoint() -> None:
    script = (Path(__file__).resolve().parent.parent / "deploy" / "encore").read_text(encoding="utf-8")
    override = script[script.index('cat >"$DIR/compose.helper.yaml"') :]
    assert 'group_add:\n      - "${ENCORE_HELPER_GID}"' in override
    assert "ENCORE_HELPER_GID: ${ENCORE_HELPER_GID}" in override, "the entrypoint reads it to keep that group when it drops root"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such file modes")
@pytest.mark.parametrize(("holds", "mode"), [(None, 0o700), ("encore.db", 0o700), ("something else", 0o755)])
def test_only_a_data_folder_that_is_encores_is_closed_to_other_accounts(tmp_path: Path, holds: str | None, mode: int) -> None:
    data = tmp_path / "data"
    data.mkdir()
    data.chmod(0o755)
    if holds:
        (data / holds).write_text("x", encoding="utf-8")
    done, _ = run(tmp_path, "0", None, data)
    assert done.returncode == 0, done.stderr
    assert stat.S_IMODE(data.stat().st_mode) == mode


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such file modes")
@pytest.mark.parametrize(("holds", "mode"), [(None, 0o700), ("navidrome.db", 0o700), ("something else", 0o755)])
def test_the_music_servers_data_folder_is_closed_the_same_way_before_the_program_starts(
    tmp_path: Path, holds: str | None, mode: int
) -> None:
    lines = (ENTRYPOINT.parent / "deploy" / "compose.yaml").read_text(encoding="utf-8").splitlines()
    start = lines.index("      - |", lines.index("  navidrome:")) + 1
    end = lines.index("    volumes:", start)
    script = "\n".join(line[8:] for line in lines[start:end]).replace("$$", "$")
    data = tmp_path / "navidrome"
    data.mkdir()
    data.chmod(0o755)
    if holds:
        (data / holds).write_text("x", encoding="utf-8")
    assert "exec /app/navidrome" in script
    script = script.replace("/data", str(data)).replace("exec /app/navidrome", "echo started")
    assert BASH is not None
    done = subprocess.run([BASH, "-c", script], capture_output=True, text=True, check=False, timeout=30)
    assert (done.returncode, done.stdout) == (0, "started\n"), done.stderr
    assert stat.S_IMODE(data.stat().st_mode) == mode
