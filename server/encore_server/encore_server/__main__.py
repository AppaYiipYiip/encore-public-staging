"""`python -m encore_server`: runs the server (the container's command); `python -m encore_server setup` does the first-install steps;
`python -m encore_server backup` copies the databases (`encore backup` uses it); any other word prints the commands and exits (B-57)."""

from __future__ import annotations

import logging
import os
import sqlite3
import sys
from types import FrameType

import uvicorn

from . import textnorm
from .addons import RUNS
from .api import create_app
from .config import Settings
from .db import Database, MigrationFailed
from .host_settings import HostSettings, addon_key
from .request_id import RequestIdFilter
from .routes.live import LARGEST_FRAME
from .sources.youtube.tools import ToolStore, activate
from .stopping import UVICORN_GRACE_S


def configure_logging(level: str) -> None:
    # `%(rid)s` is ` [<request id>]` while a request is handled (P1-19: a failure is followed from the phone to this log by that id), nothing otherwise.
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s%(rid)s: %(message)s")
    for handler in logging.getLogger().handlers:
        handler.addFilter(RequestIdFilter())
    # The loggers that would write something a login is guessed from, or where somebody was. Warnings and errors are still written.
    # * httpx logs every address it asks at INFO, and the music server is asked with the person's login token in it (token = md5 of password and salt).
    # * uvicorn logs the CALLER's address at INFO when it accepts the live channel's handshake (`<addr>:<port> - "WebSocket /encore/live" [accepted]`),
    #   even with its access log off; Docker keeps the log, so an address written once stays. Its own loggers therefore stay at WARNING.
    for noisy in ("httpx", "httpcore", "uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


USAGE = """usage: python -m encore_server [command]

  (no command)   run the server (what the container does)
  setup          the first-install steps (reads its details from standard input); `setup --administrator-only` makes only the music server's own account
  backup         copy the databases (`encore backup` uses it)
  op             a Host's operation, the command door (`encore addon` uses it)
  music-server   use | password | status: your own music server instead of the installed one (`encore music-server` uses it)
"""


class _Server(uvicorn.Server):
    """A server that can be asked to start over (the add-on cards: what was chosen is read when the server starts). A real stop (`docker stop`, Ctrl-C) always wins."""

    restart = False
    stopped_from_outside = False

    def ask_restart(self) -> None:
        self.restart = True
        self.should_exit = True

    def handle_exit(self, sig: int, frame: FrameType | None) -> None:
        self.stopped_from_outside = True
        super().handle_exit(sig, frame)


def _serve(app: object, settings: Settings) -> bool:
    """Runs until stopped. True: the server is to start again in this same process."""
    config = uvicorn.Config(
        app,  # type: ignore[arg-type]
        host=settings.host,
        port=settings.port,
        access_log=False,
        # No logging set-up of its own: uvicorn's would put `uvicorn.error` back to INFO (where the live channel's handshake writes the
        # caller's address). `configure_logging` above already set the format and which loggers are quiet.
        log_config=None,
        ws_max_size=LARGEST_FRAME,  # what a device sends on the live channel is tiny; uvicorn would take 16 MB
        # `docker stop` (so `encore update` and `encore stop`) kills the container ten seconds after SIGTERM. Uvicorn waits for every running request
        # on a stop and, with no limit of its own, was killed in the middle of its shutdown (exit code 137, AUDIT B-129). The live connections end at
        # once now (api.live); this is the bound for whatever else holds a stop, such as a long stream. The whole stop is bounded by stopping.py:
        # this grace + the lifespan's one shared budget, worst case 8.8 s of Docker's 10.
        timeout_graceful_shutdown=int(UVICORN_GRACE_S),
    )
    server = _Server(config)
    state = getattr(app, "state", None)
    if state is not None:
        state.restart = server.ask_restart
    server.run()
    if not server.started:
        raise SystemExit(3)  # as `uvicorn.run` does: the start failed
    return server.restart and not server.stopped_from_outside


def _youtube_was_chosen(settings: Settings) -> bool:
    """YouTube switched on by the Host although `.env` says off. Read here because the updater's copy must be on the path before anything imports yt_dlp."""
    if not settings.db_path.exists():
        return False
    try:
        return HostSettings(Database(settings.db_path)).get(addon_key("youtube")) == RUNS
    except sqlite3.Error:
        return False  # a database from before the table


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    # Only NO word runs the server. A word this program does not know (`--help`, `restore`, a typo) used to fall through to it: typed in the
    # container of a live install it ran the migrations and the scheduler on the live database before failing to bind the port (AUDIT B-57).
    if args[:1] in (["--help"], ["-h"], ["help"]):
        sys.stdout.write(USAGE)
        raise SystemExit(0)
    if args and args[0] not in ("setup", "backup", "music-copy", "op", "music-server"):
        sys.stderr.write(f"encore_server: do not understand {args[0]!r}\n\n{USAGE}")
        raise SystemExit(2)
    if args[:1] == ["setup"]:
        from .setup import command

        raise SystemExit(command(administrator_only=args[1:] == ["--administrator-only"]))
    if args[:1] == ["music-server"]:
        from .own_server import command as own_server_command

        raise SystemExit(own_server_command(args[1:], sys.stdin, sys.stdout, sys.stderr))
    if args[:1] == ["op"]:
        from .ops.cli import command as op_command

        raise SystemExit(op_command(args[1:]))
    if args[:1] == ["music-copy"]:
        from .music_copy import command as copy_command

        raise SystemExit(copy_command(args[1:]))
    if args[:1] == ["backup"]:
        from .backup import command as backup_command

        raise SystemExit(backup_command(args[1:]))
    try:
        # Before the settings, the tools folder or a database: a Python whose Unicode is not the pin does not start the server, and says which Python to use (P2-25).
        textnorm.require_pinned_unicode()
    except textnorm.UnicodeVersionError as refusal:
        sys.stderr.write(f"encore_server: {refusal}\n")
        raise SystemExit(1) from None
    settings = Settings.from_env()
    configure_logging(settings.log_level)
    # What this process was started with: starting over must be a fresh start. `activate` below adds the fetched yt-dlp to PYTHONPATH, and a new process that
    # inherited it took that copy for the image's own, found the stored one "not newer" and deleted the very files it was importing from.
    environment = dict(os.environ)
    # A newer yt-dlp the server fetched and checked earlier (docs/11 ADR-R39) must be first on the import path before anything imports yt_dlp.
    wanted = settings.auto_tools and (settings.youtube or _youtube_was_chosen(settings))
    active = activate(ToolStore(settings.data_dir / "tools" / "yt-dlp")) if wanted else None
    try:
        app = create_app(settings, tools_active=active)
    except MigrationFailed as refusal:
        # A server that must not start on its data says why in one sentence (what `encore logs` shows), not in a stack trace.
        sys.stderr.write(f"encore_server: {refusal}\n")
        raise SystemExit(1) from None
    if _serve(app, settings):
        logging.getLogger("encore_server").info("Starting again, to read what was chosen")
        os.execve(sys.executable, [sys.executable, "-m", "encore_server"], environment)  # noqa: S606 - this very program


if __name__ == "__main__":
    main()
