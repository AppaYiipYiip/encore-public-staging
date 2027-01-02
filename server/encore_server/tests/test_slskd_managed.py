"""Encore's own slskd (docs/35 "Runs"): the yes that comes first, the settings file that switches it on and off, and what the page is told.

slskd itself is replaced by `slskd_fake.py`; the real program is proved in `e2e/slskd_e2e.sh` (CI), with no route to Soulseek.
"""

from __future__ import annotations

import io
import json
import os
import re
import time
from pathlib import Path
from typing import Any

import httpx
import pytest

from encore_server.addons.lossless import ACCEPT_LABEL, ADDON
from encore_server.config import Settings
from encore_server.errors import ApiError
from encore_server.helper import HelperAnswer
from encore_server.host_settings import HostSettings, addon_key
from encore_server.lossless import managed
from encore_server.lossless.service import RUN_KEY, RUN_NAME, RUN_PASSWORD, Lossless
from encore_server.lossless.slskd import Slskd
from encore_server.ops import addon as ops_addon
from encore_server.ops import cli
from tests.test_lossless import ARTIST, Rig

VERSION = ADDON.risk_text_version


class Own:
    """A server with Encore's own slskd beside it: the shared folder, and a sign of life when [there]."""

    def __init__(self, tmp_path: Path, *, there: bool = True) -> None:
        self.rig = Rig(tmp_path, connect=False, on=False)
        self.folder = tmp_path / "slskd"
        self.folder.mkdir()
        self.signed_in = True
        self.watching = True  # slskd still tries to sign in
        self.answering = True
        self.messages: list[dict[str, str]] = []  # from Soulseek's own "server"
        self.found = True  # Soulseek's address can be looked up
        self.asked: list[tuple[str, str]] = []
        self.service = self.make()
        if there:
            self.alive()

    def alive(self) -> None:
        sign = self.folder / managed.ALIVE_NAME
        sign.write_text("idle\n")
        os.utime(sign, (self.rig.clock.now, self.rig.clock.now))

    def make(self, helper: Any = None) -> Lossless:
        def answer(request: httpx.Request) -> httpx.Response:
            if not self.answering:
                raise httpx.ConnectError("nothing there")
            assert request.url.host == "slskd" and request.url.port == 5030, "Encore's own slskd is asked, at its own address"
            assert request.headers["X-API-Key"] == HostSettings(self.rig.db).get(RUN_KEY)
            self.asked.append((request.method, request.url.path))
            if request.url.path.endswith("/conversations/server/messages"):
                return httpx.Response(200, json=self.messages)
            return httpx.Response(
                200,
                json={
                    "server": {"isConnected": self.signed_in, "isLoggedIn": self.signed_in, "isTransitioning": False},
                    "connectionWatchdog": {"isEnabled": self.watching and not self.signed_in},
                    "shares": {"scanning": False, "scanPending": False},
                },
            )

        return Lossless(
            self.rig.db,
            self.rig.music,
            None,
            self.rig.navidrome,  # type: ignore[arg-type]
            slskd_factory=lambda address, key: Slskd(address, key, client=httpx.Client(transport=httpx.MockTransport(answer))),
            clock=self.rig.clock,
            slskd_dir=self.folder,
            resolves=lambda server: self.found,
            helper=helper,
        )

    def setup(self, **over: Any) -> None:
        said: dict[str, Any] = {"risk_version": VERSION, "name": None, "password": None, "share": "nothing", "by": "p_owner"}
        said.update(over)
        self.service.setup(**said)

    def written(self) -> dict[str, Any]:
        lines = (self.folder / managed.CONFIG_NAME).read_text(encoding="utf-8").splitlines()
        return json.loads("\n".join(line for line in lines if not line.startswith("#")))

    def config_is_there(self) -> bool:
        return (self.folder / managed.CONFIG_NAME).exists()

    def watch(self, after: float = 20) -> None:
        self.rig.clock.now += after
        self.alive()
        self.service.watch()

    def log(self, line: str) -> None:
        (self.folder / "logs").mkdir(exist_ok=True)
        (self.folder / "logs" / "slskd-1.log").write_text(line + "\n", encoding="utf-8")


@pytest.fixture()
def own(tmp_path: Path) -> Own:
    return Own(tmp_path)


def test_nothing_is_written_saved_or_switched_on_without_the_yes(own: Own) -> None:
    for wrong in (None, VERSION - 1, True, "2"):
        with pytest.raises(ApiError) as refused:
            own.setup(risk_version=wrong)
        assert refused.value.details and refused.value.details["acceptLabel"] == ACCEPT_LABEL
        assert "18 or older" in refused.value.details["riskText"]
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists() and HostSettings(own.rig.db).get(RUN_NAME) is None
    assert own.service.mode() == "off" and ACCEPT_LABEL == "I have read this and I take responsibility"
    # and the add-on's own switch refuses it too, even with an account saved
    HostSettings(own.rig.db).put_many({RUN_NAME: "somebody", RUN_PASSWORD: "secret", RUN_KEY: "k" * 40}, "x")
    with pytest.raises(ApiError, match="Read the warning"):
        ops_addon.set_state(own.rig.db, lambda _: "off", "lossless", "runs", by="p_owner")


def test_the_yes_is_recorded_with_who_when_and_which_words(own: Own) -> None:
    before = int(time.time() * 1000)
    own.setup()
    stored = json.loads(HostSettings(own.rig.db).get("accepted.lossless") or "{}")
    assert stored["by"] == "p_owner" and stored["version"] == VERSION and before <= stored["at"] <= time.time() * 1000 + 1000


def test_changed_words_stop_everything_until_they_are_accepted_again(own: Own) -> None:
    own.setup()
    assert (own.folder / managed.CONFIG_NAME).exists() and own.service.on()
    HostSettings(own.rig.db).accept("lossless", VERSION - 1, "p_owner")  # what was accepted is older than what is shown now
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists(), "slskd is stopped"
    assert not own.service.on() and own.service.blocker() == "Read the warning and accept it first."
    assert own.service.connection().state == "accept"
    ops_addon.set_state(own.rig.db, lambda _: "off", "lossless", "runs", by="p_owner", risk_text_version=VERSION)
    own.service.reconcile()
    assert own.service.on() and (own.folder / managed.CONFIG_NAME).exists()


def test_an_account_is_made_once_and_used_again(own: Own) -> None:
    own.setup()
    first = own.service.account()
    assert first["made"] is True and 1 <= len(first["name"]) <= 30 and len(first["password"]) >= 16
    ops_addon.set_state(own.rig.db, lambda _: "off", "lossless", "off", by="p_owner")
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists()
    own.setup()
    assert own.service.account() == first, "off and on again signs in as the same account"
    own.setup(name="Their Name", password='p"a#s: s')
    assert own.service.account() == {"name": "Their Name", "password": 'p"a#s: s', "made": False}
    assert own.written()["soulseek"]["username"] == "Their Name" and own.written()["soulseek"]["password"] == 'p"a#s: s', (
        "quotes and # arrive as typed"
    )
    own.setup()
    assert own.service.account() == first, "the account Encore made was kept while theirs was used"


def test_the_settings_share_nothing_replace_the_web_sign_in_and_hold_the_key(own: Own) -> None:
    own.setup()
    settings = own.written()
    assert settings["shares"]["directories"] == [] and settings["soulseek"]["distributed_network"] == {"disabled": True}
    assert "cache" not in settings["shares"]
    assert settings["transfers"]["upload"] == {"slots": 2, "speed_limit": 500}
    sign_in = settings["web"]["authentication"]
    assert sign_in["username"] != "slskd" and sign_in["password"] != "slskd" and len(sign_in["password"]) >= 24
    assert sign_in["api_keys"]["encore"] == {
        "key": HostSettings(own.rig.db).get(RUN_KEY),
        "role": "readwrite",
        "cidr": "0.0.0.0/0,::/0",
    }
    assert settings["directories"] == {"downloads": "/app/downloads", "incomplete": "/app/incomplete"}
    assert settings["web"]["https"]["disabled"] is True and settings["flags"]["no_version_check"] is True
    assert (own.folder / "downloads").is_dir() and (own.folder / "incomplete").is_dir()
    if os.name == "posix":
        assert (own.folder / managed.CONFIG_NAME).stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize(
    ("share", "folder", "directories"),
    [
        ("nothing", None, []),
        ("downloads", None, ["/music/Encore/From Soulseek"]),
        ("folder", "My recordings", ["/music/My recordings"]),
        ("library", None, ["/music"]),
    ],
)
def test_each_of_the_four_answers_shares_exactly_what_it_says(
    own: Own, share: str, folder: str | None, directories: list[str]
) -> None:
    (own.rig.music / "My recordings").mkdir()
    own.setup(share=share, folder=folder)
    shares = own.written()["shares"]
    assert shares["directories"] == directories
    assert own.service.status()["run"]["share"] == share
    if directories:
        assert shares["cache"] == {"retention": 60} and "distributed_network" not in own.written()["soulseek"]
    if share == "downloads":
        assert (own.rig.music / "Encore" / "From Soulseek").is_dir(), "there before slskd looks"


def test_pictures_and_documents_are_never_shared_and_folders_are_never_left_out() -> None:
    folders = ("/music", "/music/a", "/music/a/.hidden", "/music/2020 Live", "/music/The .Wave")
    rules = [re.compile(rule, re.IGNORECASE) for rule in (*managed.NEVER_SHARED, managed.only_music(folders))]
    hidden = lambda path: any(rule.search(path) for rule in rules)  # noqa: E731
    for never in (
        "/music/a/cover.JPG",
        "/music/a/notes.txt",
        "/music/a/.hidden/x.flac",
        "/music/a/list.m3u8",
        "/music/a/.encore-lossless-1.flac",
    ):
        assert hidden(never), never
    for music in ("/music/a/song.flac", "/music/a/song.mp3", "/music/2020 Live/song.ogg", "/music/The .Wave", "/music/2020 Live"):
        assert not hidden(music), music


@pytest.mark.parametrize("folder", ["", "/", "..", "a/../..", "no-such-folder", ".hidden", "a\\b", None, 5])
def test_only_a_folder_inside_the_music_library_can_be_shared(own: Own, folder: object) -> None:
    (own.rig.music / "a").mkdir()
    (own.rig.music / ".hidden").mkdir()
    with pytest.raises(ApiError):
        own.setup(share="folder", folder=folder)
    assert own.service.mode() == "off"


def test_the_folders_offered_are_the_persons_own(own: Own) -> None:
    for name in ("b", "A", ".trash"):
        (own.rig.music / name).mkdir()
    assert own.service.folders() == ["A", "b", ARTIST], "not the hidden ones, nor Encore's own"


def test_changing_what_is_shared_leaves_the_account(own: Own) -> None:
    with pytest.raises(ApiError, match="Turn on"):
        own.service.change_share("library", None, by="p")
    own.setup(name="Their Name", password="secret")
    own.service.change_share("library", None, by="p")
    assert own.written()["shares"]["directories"] == ["/music"] and own.service.account()["name"] == "Their Name"
    with pytest.raises(ApiError):
        own.service.change_share("all", None, by="p")


def test_the_same_choice_again_leaves_the_file_as_it_is(own: Own) -> None:
    own.setup()
    path = own.folder / managed.CONFIG_NAME
    os.utime(path, (1, 1))
    own.service.reconcile()
    assert path.stat().st_mtime == 1, "a rewrite would start slskd again"


def test_setup_says_in_words_when_the_program_is_not_here(tmp_path: Path) -> None:
    own = Own(tmp_path, there=False)
    with pytest.raises(ApiError, match="sudo encore soulseek program"):
        own.setup()
    status = own.service.status()["run"]
    assert status["available"] is False and "sudo encore soulseek program" in status["unavailable"]
    old = Lossless(own.rig.db, own.rig.music, None, own.rig.navidrome)  # type: ignore[arg-type]
    with pytest.raises(ApiError, match="Connect your own slskd instead"):
        old.setup(risk_version=VERSION, name=None, password=None, share="nothing", by="x")
    assert HostSettings(own.rig.db).get(RUN_NAME) is None
    own.alive()
    own.rig.clock.now += managed.ALIVE_S + 1
    with pytest.raises(ApiError, match="not running"):
        own.setup()  # a sign of life that is old is none


class Computer:
    """The helper of the computer: it notes what it was asked, and answers [answer]."""

    def __init__(self, answer: HelperAnswer | None = None) -> None:
        self.asked: list[str] = []
        self.answer = answer or HelperAnswer(done="The Soulseek program is being downloaded and started.")

    def available(self) -> bool:
        return True

    def call(self, action: str) -> HelperAnswer:
        self.asked.append(action)
        return self.answer


def test_choosing_encores_own_on_a_page_asks_the_computer_for_the_program(tmp_path: Path) -> None:
    own = Own(tmp_path, there=False)
    computer = Computer()
    own.service = own.make(computer)
    assert own.service.status()["run"]["available"] is True and computer.asked == [], "offered, and nothing is downloaded yet"
    with pytest.raises(ApiError):
        own.setup(share="everything")
    assert computer.asked == [], "an answer that cannot be downloads nothing"
    own.setup()
    assert computer.asked == ["soulseek.start"] and own.service.mode() == "runs"
    assert own.service.connection().state == "starting" and "Getting" in own.service.connection().words
    own.service.reconcile()
    assert own.config_is_there(), "the program reads it when it arrives"


def test_a_computer_that_will_not_get_the_program_leaves_nothing_saved(tmp_path: Path) -> None:
    own = Own(tmp_path, there=False)
    own.service = own.make(Computer(HelperAnswer(failed="Another request is running. Try again in a minute.")))
    with pytest.raises(ApiError, match="Another request is running"):
        own.setup()
    assert HostSettings(own.rig.db).get(RUN_NAME) is None and own.service.mode() == "off"


def test_switching_a_saved_account_on_again_asks_for_the_program_only_after_the_yes(tmp_path: Path) -> None:
    own = Own(tmp_path, there=False)
    computer = Computer()
    own.service = own.make(computer)
    own.service.bring_program(VERSION, by="p_owner")
    assert computer.asked == [], "no account is saved: the switch itself will say so"
    HostSettings(own.rig.db).put_many({RUN_NAME: "somebody", RUN_PASSWORD: "secret"}, "x")
    own.service.bring_program(None, by="p_owner")
    assert computer.asked == []
    own.service.bring_program(VERSION, by="p_owner")
    assert computer.asked == ["soulseek.start"]
    assert own.service.status()["mode"] == "off"


def test_the_command_says_what_is_chosen(own: Own) -> None:
    """`encore` reads this after an update to know whether Encore's own program is wanted."""
    settings = Settings(
        data_dir=own.rig.db.path.parent, music_dir=own.rig.music, navidrome_url="http://navidrome.invalid", slskd_dir=own.folder
    )

    def mode() -> list[str]:
        out = io.StringIO()
        assert cli.command(["soulseek", "mode"], settings=settings, out=out, err=io.StringIO()) == 0
        return out.getvalue().split()

    assert mode() == ["mode=off", "on=yours"]
    own.setup()
    assert mode() == ["mode=runs", "on=runs"]


@pytest.mark.parametrize(
    "bad",
    [
        {"share": "everything"},
        {"share": None},
        {"name": "only a name"},
        {"password": "only a password"},
        {"name": " padded ", "password": "x"},
        {"name": "x" * 31, "password": "x"},
        {"name": "né", "password": "x"},
        {"name": "fine", "password": ""},
        {"name": "fine", "password": "line\nbreak"},
    ],
)
def test_what_cannot_be_is_refused_and_nothing_is_saved(own: Own, bad: dict[str, Any]) -> None:
    with pytest.raises(ApiError):
        own.setup(**bad)
    assert HostSettings(own.rig.db).get(RUN_NAME) is None and own.service.mode() == "off"


def test_the_connection_says_starting_connected_or_refused(own: Own) -> None:
    own.setup()
    own.answering = False
    assert own.service.connection().state == "starting"
    own.answering, own.signed_in = True, False
    assert own.service.connection().state == "starting", "it still tries: the server cannot be reached"
    own.found = False
    assert own.service.connection().state == "nodns" and "ad blocker" in own.service.connection().words
    own.found, own.watching = True, False
    own.signed_in = True
    assert own.service.connection().state == "connected"


def test_switching_off_with_the_command_is_followed_by_the_server(own: Own) -> None:
    own.setup()
    HostSettings(own.rig.db).put(addon_key("lossless"), "off", "command")  # what `encore addon lossless off` stores
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists()


def test_neither_the_password_nor_the_key_is_in_the_status(own: Own) -> None:
    own.setup()
    stored = HostSettings(own.rig.db)
    said = json.dumps(own.service.status())
    assert stored.get(RUN_PASSWORD) not in said and stored.get(RUN_KEY) not in said  # type: ignore[operator]
    assert own.service.status()["mode"] == "runs" and own.service.status()["run"]["name"] == stored.get(RUN_NAME)


def test_the_own_slskd_of_a_person_is_kept_while_encores_runs(own: Own) -> None:
    own.service.connect("http://theirs.invalid:5030", "their-key-0000000000", by="x", risk_version=VERSION)
    own.setup()
    assert own.service.status()["address"] == "http://theirs.invalid:5030" and own.service.status()["keySet"] is True
    assert own.service._stored()[0] == managed.ADDRESS  # noqa: SLF001
    ops_addon.set_state(own.rig.db, lambda _: "off", "lossless", "yours", by="x", risk_text_version=VERSION)
    assert own.service._stored() == ("http://theirs.invalid:5030", "their-key-0000000000")  # noqa: SLF001
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists()


def test_a_made_up_name_that_is_taken_is_replaced_a_few_times_and_only_until_it_has_signed_in(own: Own) -> None:
    own.setup()
    own.signed_in, own.watching = False, False
    own.log("[ERR] Disconnected from the Soulseek server: invalid username or password")
    names = [own.service.account()["name"]]
    assert own.service.connection().words == "That name is taken. Encore is trying another."
    for _ in range(5):
        own.watch()
        names.append(own.service.account()["name"])
    assert len(set(names)) == 4, "three more names, then it says so"
    assert own.written()["soulseek"]["username"] == names[-1]
    refused = own.service.connection()
    assert refused.state == "refused" and "Encore made" in refused.words
    # a name that has signed in is never replaced
    own.signed_in = True
    own.watch()
    own.signed_in = False
    kept = own.service.account()["name"]
    HostSettings(own.rig.db).put("lossless.run.tries", "0", "x")
    own.watch()
    assert own.service.account()["name"] == kept


def test_a_persons_own_name_is_never_replaced(own: Own) -> None:
    own.setup(name="Their Name", password="wrong")
    own.signed_in, own.watching = False, False
    own.log("[ERR] Disconnected from the Soulseek server: invalid username or password")
    own.watch()
    assert own.service.account()["name"] == "Their Name"
    refused = own.service.connection()
    assert refused.state == "refused" and "month" in refused.words


def test_signed_in_elsewhere_says_so_and_reconnect_starts_it_again(own: Own) -> None:
    own.setup()
    own.signed_in, own.watching = False, False
    own.log("[ERR] Disconnected from the Soulseek server: another client logged in using the same username")
    gone = own.service.connection()
    assert gone.state == "elsewhere" and "press Reconnect" in gone.words
    before = (own.folder / managed.CONFIG_NAME).read_text(encoding="utf-8")
    own.service.reconnect(by="p")
    after = (own.folder / managed.CONFIG_NAME).read_text(encoding="utf-8")
    assert before != after and before.split("\n", 1)[1] == after.split("\n", 1)[1], "the same choices, started again"


@pytest.mark.parametrize("why", ["ban", "silent"])
def test_a_ban_or_a_sign_in_nobody_answers_stops_slskd_for_half_an_hour(own: Own, why: str) -> None:
    own.setup()
    if why == "ban":
        own.messages = [{"timestamp": "2026-12-26T10:00:00Z", "message": "You are temporarily banned from searching"}]
        own.watch()
    else:
        own.signed_in = False
        own.watch()
        assert own.config_is_there(), "a few minutes are not too long"
        own.watch(after=200)
    assert not own.config_is_there(), "slskd itself is stopped, not only the searches"
    line = own.service.connection()
    assert line.state == "paused" and "30 minutes" in line.words
    with pytest.raises(ApiError, match="30 minutes"):
        own.service.reconnect(by="p")
    own.signed_in = True
    own.rig.clock.now += 31 * 60
    own.service.reconcile()
    assert own.config_is_there()
    own.watch()
    assert own.config_is_there(), "the message already acted on does not stop it again"


def test_a_song_waits_while_encores_own_program_starts_or_pauses(own: Own) -> None:
    own.setup()
    own.answering = False
    own.service.want(own.rig.ref, by="x")
    assert own.service.step() is True
    request = own.service.requests()[0]
    assert request["state"] == "queued" and "Starting" in request["words"]


def test_the_search_pace_a_few_quick_ones_then_wait_and_never_the_same_twice_in_ten_minutes(own: Own) -> None:
    own.setup()
    pace = own.service._pace  # noqa: SLF001
    for n in range(3):
        assert pace(f"song {n}", again=False) is None
        own.service._searched(f"song {n}")  # noqa: SLF001
    assert pace("song 9", again=False) == "wait"
    assert pace("song 1", again=False) == "repeat" and pace("song 1", again=True) == "wait"
    own.rig.clock.now += 91
    assert pace("song 9", again=False) is None and pace("song 1", again=False) == "repeat"
    own.rig.clock.now += 600
    assert pace("song 1", again=False) is None
    # and it is remembered across a restart of the server
    own.service._searched("song 1")  # noqa: SLF001
    assert own.make()._pace("song 1", again=False) == "repeat"  # noqa: SLF001


def test_what_soulseek_did_is_counted_and_a_ban_slows_the_searching(own: Own) -> None:
    own.setup()
    assert own.service.activity() == dict.fromkeys(("searches", "found", "refusals", "waits", "bans"), 0)
    assert own.service.status()["activity"]["searchEveryS"] == 30
    own.service._count("searches")  # noqa: SLF001
    detail: dict[str, Any] = {}
    own.service._count("waits", detail)  # noqa: SLF001
    own.service._count("waits", detail)  # noqa: SLF001 - once for one request
    own.messages = [{"timestamp": "2026-12-26T10:00:00Z", "message": "You have been banned"}]
    own.watch()
    seen = own.service.status()["activity"]
    assert (seen["searches"], seen["waits"], seen["bans"], seen["searchEveryS"]) == (1, 1, 1, 60)
    own.service._searched("a")  # noqa: SLF001
    own.service._searched("b")  # noqa: SLF001
    own.service._searched("c")  # noqa: SLF001
    own.rig.clock.now += 100
    assert own.service._pace("d", again=False) == "wait", "a slower pace holds longer"  # noqa: SLF001
    own.rig.clock.now += 90
    assert own.service._pace("d", again=False) is None  # noqa: SLF001


def test_a_song_in_hand_is_asked_again_when_slskd_is_started_again_with_other_choices(own: Own) -> None:
    own.setup()
    own.service.want(own.rig.ref, by="x")
    with own.rig.db.tx() as conn:
        conn.execute('UPDATE lossless_want SET state = \'searching\', detail = \'{"search": "s1", "mode": "runs"}\'')
    own.service.change_share("nothing", None, by="p")
    assert own.service.requests()[0]["state"] == "searching", "nothing changed, nothing is started again"
    own.service.change_share("library", None, by="p")
    assert own.service.requests()[0]["state"] == "queued"


def test_the_command_sets_it_up_without_writing_slskds_settings_itself(own: Own, tmp_path: Path) -> None:
    """`encore soulseek setup` runs as another process (and another user): it stores the choices, and the server's worker writes the file."""
    settings = Settings(
        data_dir=own.rig.db.path.parent, music_dir=own.rig.music, navidrome_url="http://navidrome.invalid", slskd_dir=own.folder
    )
    sign = own.folder / managed.ALIVE_NAME
    sign.write_text("idle\n")  # now, by the real clock: the command has its own

    def run(*argv: str, stdin: str = "") -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = cli.command(["soulseek", *argv], settings=settings, out=out, err=err, stdin=io.StringIO(stdin))
        return code, out.getvalue(), err.getvalue()

    code, _, err = run("setup", "--share", "nothing")
    assert code == 1 and "accept it first" in err and HostSettings(own.rig.db).get(RUN_NAME) is None
    code, out, _ = run("setup", "--share", "nothing", "--risk-version", str(VERSION))
    assert code == 0 and "You are sharing nothing." in out
    assert not own.config_is_there(), "only the server writes it"
    assert json.loads(HostSettings(own.rig.db).get("accepted.lossless") or "{}")["by"] == "command"
    code, out, _ = run("setup", "--share", "library", "--name", "Their Name", "--risk-version", str(VERSION), stdin="pass word\n")
    assert code == 0 and "sharing nothing" not in out
    assert own.service.account() == {"name": "Their Name", "password": "pass word", "made": False}
    own.service.reconcile()
    assert own.written()["soulseek"]["username"] == "Their Name"
    assert run("setup", "--name", "x", "--risk-version", str(VERSION))[0] == 2, "what to share has no default here"


@pytest.mark.parametrize(
    ("message", "stops"),
    [
        ("You are banned for 30 minutes", True),
        ("A temporary ban was applied", True),
        ("Low bandwidth today", False),
        ("This room is abandoned", False),
    ],
)
def test_only_the_word_ban_is_a_ban(own: Own, message: str, stops: bool) -> None:
    own.setup()
    own.messages = [{"timestamp": "2026-12-26T10:00:00Z", "message": message}]
    own.watch()
    assert own.config_is_there() is not stops


# ---------------------------------------------------------------------------------------------------------------------- what a share really offers

NOT_FOR_STRANGERS = [
    "bank.csv",
    "passwords.kdbx",
    "id.pem",
    "server.key",
    "mail.eml",
    "book.pages",
    "novel.epub",
    "old.bak",
    "contacts.sqlite",
    "clip.m4v",
    "photo.jfif",
    "passwords",
    "README",
    ".env",
    "song.flac.txt",
    "cover.jpg",
    "notes.txt",
    ".encore-lossless-1.flac",
]
MUSIC = ["one.flac", "two.MP3", "three.m4a", "four.ogg", "five.Opus"]
FOLDERS = ["Album", "Vol. 2", "Mr.Smith", "U.S.A", "Live (2001) [vinyl] + more", "backup.old/Inner"]


def offered(config: dict[str, Any], music: Path) -> set[str]:
    """What slskd would offer of [music], filtering as its source does (0.26.2 `ShareScanner`): every filter is tried, without case, on each folder's full
    path (a folder that matches is left out, its own folders are tried for themselves) and on each file's full path."""
    rules = [re.compile(rule, re.IGNORECASE) for rule in config["shares"]["filters"]]
    hidden = lambda path: any(rule.search(path) for rule in rules)  # noqa: E731
    found: set[str] = set()
    for share in config["shares"]["directories"]:
        root = music / share.removeprefix("/music").strip("/")
        for folder, _, files in os.walk(root):
            inside = "/music/" + Path(folder).relative_to(music).as_posix() if Path(folder) != music else "/music"
            if Path(folder) != root and hidden(inside):
                continue
            found |= {f"{inside}/{name}" for name in files if not hidden(f"{inside}/{name}")}
    return found


@pytest.mark.parametrize("share", ["library", "folder"])
def test_only_music_is_offered_whatever_else_lies_in_the_folder(own: Own, share: str) -> None:
    music = own.rig.music / "Mine"
    for folder in FOLDERS:
        (music / folder).mkdir(parents=True, exist_ok=True)
        for name in MUSIC + NOT_FOR_STRANGERS:
            (music / folder / name).write_bytes(b"x")
    for name in NOT_FOR_STRANGERS:
        (music / name).write_bytes(b"x")
    own.setup(share=share, folder="Mine" if share == "folder" else None)
    got = offered(own.written(), own.rig.music)
    got = {path for path in got if path.startswith("/music/Mine/")}
    assert got == {f"/music/Mine/{folder}/{name}" for folder in FOLDERS for name in MUSIC}


def test_a_folder_added_later_joins_within_the_hour_and_never_offers_more_than_music(own: Own) -> None:
    own.setup(share="library")
    (own.rig.music / "Later").mkdir()
    for name in ("new.flac", "secret"):
        (own.rig.music / "Later" / name).write_bytes(b"x")
    assert offered(own.written(), own.rig.music).isdisjoint({"/music/Later/secret"})
    own.rig.clock.now += 3601
    own.service.reconcile()
    assert "/music/Later/new.flac" in offered(own.written(), own.rig.music)
    assert "/music/Later/secret" not in offered(own.written(), own.rig.music)


# ---------------------------------------------------------------------------------------------------------------------- what survives


@pytest.mark.parametrize("again", [{}, {"name": "Another Name", "password": "x"}], ids=["the same account", "another account"])
def test_turning_it_off_and_on_does_not_end_the_pause_for_a_ban(own: Own, again: dict[str, str]) -> None:
    own.setup()
    own.messages = [{"timestamp": "2026-12-26T10:00:00Z", "message": "You are banned for 30 minutes"}]
    own.watch()
    ops_addon.set_state(own.rig.db, lambda _: "off", "lossless", "off", by="p")
    own.setup(**again)
    assert own.service.connection().state == "paused" and not own.config_is_there()


def test_an_outage_is_not_taken_for_a_sign_in_nobody_answers(own: Own) -> None:
    own.setup()
    own.signed_in, own.found = False, False  # the internet is gone: the name cannot be looked up
    for _ in range(20):
        own.watch(after=30)
    own.found = True
    own.watch(after=20)
    assert own.config_is_there() and own.service.connection().state == "starting", "the minutes without a lookup do not count"
    own.watch(after=200)
    assert own.service.connection().state == "paused", "and three minutes of no answer still do"


def test_signed_in_elsewhere_is_remembered_over_a_restart(own: Own) -> None:
    own.setup()
    own.signed_in, own.watching = False, False
    own.log("[ERR] Disconnected from the Soulseek server: another client logged in using the same username")
    own.watch()
    assert not own.config_is_there(), "slskd is left stopped, so nothing signs in again and throws the other program off"
    restarted = own.make()
    restarted.reconcile()
    own.log("[INF] Attempting to connect to the Soulseek server...")  # whatever the log says by then
    assert not own.config_is_there() and restarted.connection().state == "elsewhere"
    restarted.reconnect(by="p")
    assert own.config_is_there()


# ---------------------------------------------------------------------------------------------------------------------- names, and a write that fails


@pytest.mark.skipif(os.name != "posix", reason="only Linux keeps a name that is not UTF-8")
def test_a_folder_name_that_is_not_utf_8_is_left_out_and_stops_nothing(own: Own) -> None:
    """Old libraries have them (Latin-1 names). Such a folder cannot be written into slskd's settings: it is not offered, and everything else is."""
    bad = os.fsencode(own.rig.music) + b"/Caf\xe9"
    os.mkdir(bad)
    os.mkdir(bad + b"/Inside")
    for inside in (bad + b"/a.flac", bad + b"/Inside/b.flac"):
        with open(inside, "wb") as handle:
            handle.write(b"x")
    (own.rig.music / "Fine").mkdir()
    (own.rig.music / "Fine" / "c.flac").write_bytes(b"x")
    own.setup(share="library")
    got = offered(own.written(), own.rig.music)
    assert "/music/Fine/c.flac" in got and not any("Caf" in path for path in got), got
    name = os.fsdecode(b"Caf\xe9")
    assert name not in own.service.folders(), "nor offered to be picked"
    with pytest.raises(ApiError):
        own.service.change_share("folder", name, by="p")


@pytest.mark.parametrize(
    "failure", [OSError(28, "No space left on device"), ValueError("cannot be written")], ids=["a full disk", "anything"]
)
def test_settings_that_cannot_be_written_never_leave_the_old_share_running(
    own: Own, monkeypatch: pytest.MonkeyPatch, failure: Exception
) -> None:
    (own.rig.music / "A").mkdir()
    (own.rig.music / "B").mkdir()
    own.setup(share="folder", folder="A")
    assert own.written()["shares"]["directories"] == ["/music/A"]

    def fail(*_: object) -> None:
        raise failure

    monkeypatch.setattr(managed.os, "replace", fail)
    own.service.change_share("folder", "B", by="p")
    assert not own.config_is_there(), "slskd is stopped rather than left sharing what was taken back"
    line = own.service.connection()
    assert not line.ok and "could not be written" in line.words, line
    monkeypatch.undo()
    own.service.reconcile()
    assert own.written()["shares"]["directories"] == ["/music/B"] and own.service.connection().state == "connected"
