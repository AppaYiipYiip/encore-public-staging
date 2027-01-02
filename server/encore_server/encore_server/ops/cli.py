"""`python -m encore_server op ...`: the command door onto the operations (docs/36 section 1). `encore addon`, `encore reset-password` and `encore recovery-key` run this inside the Encore
container, so the Host's terminal and (where there is one) the admin page run the same function on the same database.

    python -m encore_server op addon list [--json]
    python -m encore_server op addon set ID STATE [--risk-version N] [--json]
    python -m encore_server op addon cards                          the question list of `encore addon choose`, one card a line, its fields split by \x1f
    python -m encore_server op addon choose [--on ID]... [--off ID]... [--risk ID:N]...     several switches at once; prints `restart` when the server must restart
    python -m encore_server op soulseek status|mode|warning|off|find WORDS|get REF     mode: what is chosen (`encore` reads it before it starts slskd)
    python -m encore_server op soulseek connect ADDRESS [--use] [--risk-version N]      --use: check it, then switch to it
                                                                   slskd's key on standard input (an empty line keeps the saved one); never on the command line
    python -m encore_server op soulseek on [--risk-version N]      N: the warning the person accepted (`encore soulseek` asks them to type it)
    python -m encore_server op soulseek setup --share nothing|downloads|folder|library [--folder F] [--name N] --risk-version N
                                                                   Encore runs slskd itself; a name's password on standard input
    python -m encore_server op reset-password NAME --info          what the command must ask: owner-with-key | owner | member
    python -m encore_server op reset-password NAME                 {"password": "...", "recoveryKey": "..."} on standard input; never on the command line
    python -m encore_server op recovery-key [NAME]                 a new recovery key for an owner
    python -m encore_server op recovery-key --check                the owners who have none, one name a line

The answer is a few readable lines on standard output (`--json`: the very JSON the admin route answers with; the password operations answer `name=value` lines, which the shell reads); a
refusal is the same sentence the page shows, on standard error, with exit status 1.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from collections.abc import Sequence
from typing import Any, TextIO

from .. import own_server
from ..addons import RETIRED, YOURS, AddOn
from ..addons.lossless import ACCEPT_LABEL, ADDON
from ..config import Settings
from ..db import Database
from ..errors import ApiError
from ..host_settings import HostSettings
from ..ids import now_ms
from ..link_listing import held_back, held_back_words
from ..lossless.service import Lossless
from ..navidrome import NavidromeClient
from ..navidrome_admin import NavidromeAdmin
from ..peer_visibility import RECENT_OBSERVATION_MS, summarize
from . import addon as ops_addon
from . import reset as ops_reset

#: How long `op soulseek setup` waits for the program's sign of life.
SETUP_WAIT_S = 45

USAGE = (
    "usage: op addon list [--json] | op addon set ID STATE [--risk-version N] [--json]"
    " | op reset-password NAME [--info] | op recovery-key [NAME] | op library --check | op seen --check"
    " | op soulseek status|mode|warning|on|off|connect ADDRESS|setup --share S [--folder F] [--name N]|find WORDS|get REF"
    " | op artist-repair [--apply|--undo]"
)


def line(item: dict[str, Any]) -> str:
    """One add-on as one readable line: its id, its state, and what stands in its way."""
    if item["planned"]:
        note = f" (not built yet: {item['planned']})"
    elif item["hostManaged"]:
        note = " (changed on the computer: encore funnel / autobackup)"
    else:
        note = ""
    wait = " (waits for a restart)" if item["restartNeeded"] else ""
    return f"{item['id']:<16} {item['state'] or '?':<6} {item['title']}{note}{wait}"


def command(
    argv: Sequence[str],
    *,
    settings: Settings | None = None,
    out: TextIO | None = None,
    err: TextIO | None = None,
    stdin: TextIO | None = None,
    admin: NavidromeAdmin | None = None,
) -> int:
    out = out or sys.stdout
    err = err or sys.stderr
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    head = argv[0] if argv else ""
    if head not in ("addon", "reset-password", "recovery-key", "library", "seen", "soulseek", "artist-repair"):
        print(USAGE, file=err)
        return 2
    settings = settings or Settings.from_env()
    if not settings.db_path.exists():
        print("The server has not started yet, so there is nothing to change: start it first.", file=err)
        return 1
    db = Database(settings.db_path)
    settings = own_server.apply(settings, db)
    if head == "addon":
        return _addon(argv, db, settings, as_json, out, err)
    if head == "library":
        return _library(argv, db, out)
    if head == "seen":
        return _seen(argv, db, out, err)
    if head == "artist-repair":
        from .. import artist_repair

        apply_now = "--apply" in argv
        undo_now = "--undo" in argv
        code, lines = artist_repair.command_lines(db, apply_now=apply_now, undo_now=undo_now)
        for text in lines:
            print(text, file=out if code == 0 else err)
        return code
    if head == "soulseek":
        try:
            return _soulseek(argv[1:], db, settings, stdin or sys.stdin, out, err)
        except ApiError as refusal:
            print(refusal.message, file=err)
            return 1
    the_admin = admin or NavidromeAdmin(
        settings.navidrome_url,
        settings.navidrome_admin_user,
        settings.navidrome_admin_password,
        read_only=settings.own_music_server,
    )
    try:
        if head == "reset-password":
            return _reset_password(argv, db, the_admin, stdin or sys.stdin, out, err)
        return _recovery_key(argv, db, out)
    except ApiError as refusal:
        print(refusal.message, file=err)
        return 1


def _reset_password(argv: Sequence[str], db: Database, admin: NavidromeAdmin, stdin: TextIO, out: TextIO, err: TextIO) -> int:
    rest = [a for a in argv[1:] if a != "--info"]
    if len(rest) != 1:
        print(USAGE, file=err)
        return 2
    if "--info" in argv:
        print(ops_reset.person_state(db, rest[0]), file=out)
        return 0
    try:
        details = json.loads(stdin.read() or "{}")
        if not isinstance(details, dict):
            raise ValueError
    except ValueError:
        print("Expected the new password as JSON on standard input.", file=err)
        return 2
    done = ops_reset.reset_password(db, admin, rest[0], details.get("password"), details.get("recoveryKey"))
    print(f"name={done['name']}", file=out)
    print(f"devicesEnded={done['devicesEnded']}", file=out)
    print(f"usedKey={'true' if done['usedKey'] else 'false'}", file=out)
    if done["recoveryKey"]:
        print(f"recovery-key={done['recoveryKey']}", file=out)
    return 0


def _soulseek(argv: Sequence[str], db: Database, settings: Settings, stdin: TextIO, out: TextIO, err: TextIO) -> int:
    """Higher-quality songs from the terminal: the same service the admin page uses (`lossless/service.py`). No line holds the key."""
    navidrome = NavidromeClient(settings.navidrome_url, settings.navidrome_admin_user, settings.navidrome_admin_password)
    service = Lossless(
        db,
        settings.music_dir,
        settings.slskd_downloads,
        navidrome,
        data_dir=settings.data_dir,
        host_downloads=settings.slskd_downloads_host,
        host_music=settings.music_host,
        slskd_dir=settings.slskd_dir,
    )
    what, rest = (argv[0], list(argv[1:])) if argv else ("status", [])
    # the version of the warning the person accepted, when the command carries it (`encore` asks for the typed sentence or the accept flag first)
    version = None
    if len(rest) >= 2 and rest[-2] == "--risk-version" and rest[-1].isdigit():
        version, rest = int(rest[-1]), rest[:-2]
    if what == "warning" and not rest:
        print(f"version={ADDON.risk_text_version}", file=out)
        print(f"accepted={1 if service.accepted() else 0}", file=out)
        print(f"label={ACCEPT_LABEL}", file=out)
        print(ADDON.risk_text, file=out)
        return 0

    def running_of(addon: AddOn) -> str:
        return addon.running(settings)

    if what == "mode" and not rest:
        print(f"mode={service.mode()}", file=out)
        print(f"on={service.on_door()}", file=out)
        return 0

    # `--use` (setup's "I already run my own"): nothing is saved unless that slskd takes the key, and then it is the one in use, whatever ran before
    use = rest[-1:] == ["--use"]
    if use:
        rest = rest[:-1]
    if what == "connect" and len(rest) == 1:
        service.connect(rest[0], stdin.readline().strip(), by="command", risk_version=version, check=use)
        if use:
            ops_addon.set_state(db, running_of, "lossless", YOURS, by="command", risk_text_version=ADDON.risk_text_version)
        check = service.connection()
        print(f"Saved. {check.words}", file=out)
        return 0
    if what in ("on", "off") and not rest:
        ops_addon.set_state(
            db, running_of, "lossless", service.on_door() if what == "on" else "off", by="command", risk_text_version=version
        )
        print("Higher-quality songs is on." if what == "on" else "Higher-quality songs is off.", file=out)
        return 0
    if what == "setup":
        return _soulseek_setup(rest, version, service, stdin, out, err)
    if what == "find" and rest:
        found = service.find_songs(" ".join(rest))
        for item in found:
            print(f"{item['ref']}  {item['artist']} - {item['title']}", file=out)
        if not found:
            print("No song in your library without a lossless copy matches that.", file=out)
        return 0
    if what == "get" and len(rest) == 1:
        blocker = service.blocker()
        if blocker:
            print(blocker, file=err)
            return 1
        service.want(rest[0], by="command")
        print("Asked for. See how it goes with:  encore soulseek", file=out)
        return 0
    if what == "status" and not rest:
        status = service.status()
        print(f"Higher-quality songs: {'on' if status['on'] else 'off'}", file=out)
        where = "run by Encore" if status["mode"] == "runs" else status["address"] or "not set"
        print(f"slskd: {where}  ({status['connection']['words']})", file=out)
        print(status["downloads"]["words"], file=out)
        print(status["library"]["words"], file=out)
        counts = status["counts"]
        print(f"Your library: {counts['lossless']} lossless, {counts['other']} not, {counts['unknown']} unknown", file=out)
        seen = status["activity"]
        print(
            f"Soulseek so far: {seen['searches']} searches, {seen['found']} found, {seen['refusals']} refusals, {seen['waits']} waits,"
            f" {seen['bans']} ban messages (one search every {seen['searchEveryS']} s)",
            file=out,
        )
        for item in status["requests"][:10]:
            print(f"  {item['artist']} - {item['title']}: {item['words']}", file=out)
        return 0
    print(USAGE, file=err)
    return 2


def _soulseek_setup(argv: Sequence[str], version: int | None, service: Lossless, stdin: TextIO, out: TextIO, err: TextIO) -> int:
    """`op soulseek setup --share S [--folder F] [--name N]`: Encore runs slskd itself. A name's password comes on standard input, never on the command line.
    This stores the choices; the running server writes slskd's settings (only it may)."""
    options = dict(zip(argv[0::2], argv[1::2], strict=False))
    if len(argv) % 2 or set(options) - {"--share", "--folder", "--name"} or "--share" not in options:
        print(USAGE, file=err)
        return 2
    name = options.get("--name")
    password = stdin.readline().rstrip("\r\n") if name is not None else None
    # an install that has just started: the program's sign of life takes a few seconds
    deadline = time.monotonic() + SETUP_WAIT_S
    while not service.program_is_there() and time.monotonic() < deadline:
        time.sleep(2)
    service.setup(
        risk_version=version,
        name=name,
        password=password,
        share=options["--share"],
        folder=options.get("--folder"),
        by="command",
        apply=False,
    )
    print("Set up. Encore connects to Soulseek within a few seconds; see how it goes with:  encore soulseek", file=out)
    if options["--share"] == "nothing":
        print("You are sharing nothing.", file=out)
    return 0


def _library(argv: Sequence[str], db: Database, out: TextIO) -> int:
    """`op library --check`: one sentence when the library link is holding files back (a music folder that looks empty or partly missing, P3-33), nothing otherwise (what `encore status` reads)."""
    if argv[1:] != ["--check"]:
        print(USAGE, file=sys.stderr)
        return 2
    with db.read() as conn:
        missed, linked = held_back(conn)
    words = held_back_words(missed, linked)
    if words:
        print(words, file=out)
    return 0


def _seen(argv: Sequence[str], db: Database, out: TextIO, err: TextIO) -> int:
    """`op seen --check`: the same privacy-preserving visitor diagnosis Home shows (P3-34)."""
    if argv[1:] != ["--check"]:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        with db.read() as conn:
            classes = [
                row[0]
                for row in conn.execute(
                    "SELECT last_seen_peer_class FROM device WHERE revoked_at IS NULL AND last_seen >= ?",
                    (now_ms() - RECENT_OBSERVATION_MS,),
                ).fetchall()
            ]
    except sqlite3.OperationalError as error:
        if "no such column" not in str(error):  # a busy or damaged database is not "not started": say what it really is
            raise
        print("The server has not started since this version was installed: start it first.", file=err)
        return 1
    print(summarize(classes).sentence, file=out)
    return 0


def _recovery_key(argv: Sequence[str], db: Database, out: TextIO) -> int:
    if len(argv) > 1 and argv[1] == "--check":  # the owners who have no key, one name a line (what `encore status` reads)
        for name in ops_reset.owners_without_key(db):
            print(name, file=out)
        return 0
    made = ops_reset.new_recovery_key(db, argv[1] if len(argv) > 1 else None)
    print(f"name={made['name']}", file=out)
    print(f"recovery-key={made['recoveryKey']}", file=out)
    return 0


def _card_lines(found: list[dict[str, Any]]) -> list[str]:
    """What the terminal asks, in the order of the pages: id, kind (switch | computer | soulseek), state (on | off | unknown), what it needs, the risk text's version and
    words (empty: none), the name and the line."""
    offered = [i for i in found if i["card"] and (i["id"] != "lossless" or "runs" in i["states"] or "yours" in i["states"])]
    off = {i["id"] for i in found if i["state"] == "off"}
    lines = []
    for item in sorted(offered, key=lambda i: (i["card"]["page"], i["card"]["order"])):
        kind = (
            "soulseek"
            if item["id"] == "lossless"
            else "computer"
            if item["hostManaged"]
            else "cannot"
            if item["cannot"]
            else "switch"
        )
        # one with a warning nobody accepted, whose need is off, does nothing: asked as off, so that Enter never starts it when the need is switched on
        idle = item["riskText"] and not item["riskAccepted"] and off.intersection(item["needs"])
        state = "unknown" if item["state"] is None else "off" if item["state"] == "off" or idle else "on"
        words = " ".join((item["riskText"] or "").split())
        fields = (
            item["id"],
            kind,
            state,
            ",".join(item["needs"]),
            item["riskTextVersion"] or "",
            words,
            item["card"]["name"],
            item["cannot"] or item["card"]["line"],
            # on, with a warning nobody accepted: the terminal shows it before asking to keep it
            "1" if kind == "switch" and state == "on" and item["riskText"] and not item["riskAccepted"] else "",
        )
        lines.append("\x1f".join(str(f) for f in fields))
    return lines


def _choices(words: Sequence[str]) -> tuple[dict[str, str], dict[str, int]]:
    states: dict[str, str] = {}
    versions: dict[str, int] = {}
    for flag, value in zip(words[::2], words[1::2], strict=False):
        if flag in ("--on", "--off"):
            states[value] = "runs" if flag == "--on" else "off"
        elif flag == "--risk":
            addon_id, _, version = value.partition(":")
            if version.isdigit():
                versions[addon_id] = int(version)
    return states, versions


def _addon(argv: Sequence[str], db: Database, settings: Settings, as_json: bool, out: TextIO, err: TextIO) -> int:
    if len(argv) < 2 or argv[1] not in ("list", "set", "cards", "choose"):
        print(USAGE, file=err)
        return 2
    if argv[1] == "set" and len(argv) > 2 and argv[2] in RETIRED:
        print("Pictures and search is always on now: there is nothing to switch.", file=out)
        return 0
    store = HostSettings(db)
    try:
        boot = store.boot_states()
    except Exception:  # noqa: BLE001 - a database from before the table: the server has not been started since it was added
        print("The server has not started since this version was installed: start it first.", file=err)
        return 1

    def running_of(addon: AddOn) -> str:
        return boot.get(addon.id) or addon.running(settings)

    try:
        if argv[1] == "cards":
            for card_line in _card_lines(ops_addon.list_addons(db, running_of, settings.data_dir)):
                print(card_line, file=out)
            return 0
        if argv[1] == "choose":
            states, versions = _choices(argv[2:])
            held = ops_addon.choose(db, running_of, states, by="command", risk_text_versions=versions)
            found = ops_addon.list_addons(db, running_of, settings.data_dir)
            for item in found:
                if item["id"] in states:
                    print(line(item), file=out)
            for addon in held:
                print(f"{addon.title} stays off until you have read its warning: sudo encore addon choose", file=out)
            if any(i["restartNeeded"] for i in found):
                print("restart", file=out)
            return 0
        if argv[1] == "list":
            found = ops_addon.list_addons(db, running_of, settings.data_dir)
            print(json.dumps({"items": found}) if as_json else "\n".join(line(i) for i in found), file=out)
            return 0
        if len(argv) < 4:
            print(USAGE, file=err)
            return 2
        version: object = None
        if "--risk-version" in argv:
            at = argv.index("--risk-version")
            version = int(argv[at + 1]) if at + 1 < len(argv) and argv[at + 1].isdigit() else None
        address = argv[argv.index("--address") + 1] if "--address" in argv and argv.index("--address") + 1 < len(argv) else None
        path = argv[argv.index("--path") + 1] if "--path" in argv and argv.index("--path") + 1 < len(argv) else None
        item = ops_addon.set_state(
            db,
            running_of,
            argv[2],
            argv[3],
            by="command",
            risk_text_version=version,
            address=address,
            path=path,
            data_dir=settings.data_dir,
        )
        if as_json:
            print(json.dumps({"addon": item}), file=out)
        else:
            print(
                line(item)
                + ("  (it takes effect when the server restarts: sudo encore restart)" if item["restartNeeded"] else ""),
                file=out,
            )
        return 0
    except ApiError as refusal:
        print(refusal.message, file=err)
        return 1
