"""Tests of the top of the board: what you asked for and the goals (one local wishes file), the goal of the day and
its score, the three works lists (a local file), and the helpers' numbers (the queue and usage.csv).
They are read fresh at every page load, and the paths come from an argument or a setting.

The rows here are MADE UP: the owner's real files are never copied into the repository, and these tests never run the
real queue (a made-up q.py in a temporary folder is used), so they are the same on every computer.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roadmap_board as rb  # noqa: E402
import roadmap_launch as launch  # noqa: E402
import roadmap_testkit as kit  # noqa: E402

USAGE = """2026-12-22T20:41,Claude,five_hour,47,2026-12-23T00:10:00.000Z
2026-12-22T20:41,Claude,seven_day,52,2026-12-25T09:00:00.000Z
2026-12-22T20:41,OpenCode,go_rolling,0,2026-12-22T22:52:06.000Z
2026-12-22T20:41,OpenCode,go_weekly,41,2026-12-28T00:00:00.000Z
2026-12-22T20:41,OpenCode,go_monthly,20,2027-01-22T12:48:06.000Z
2026-12-22T21:15,Claude,five_hour,57,2026-12-23T00:10:00.000Z
2026-12-22T21:15,OpenCode,go_rolling,38,2026-12-22T22:52:06.000Z
"""


def temp() -> Path:
    return Path(tempfile.mkdtemp())


def wish(**kw) -> dict:
    row = {"wish": "A wish", "asked": "2026-12-23", "state": "not-started", "parked": False, "next": "", "who": "", "picture": ""}
    row.update(kw)
    return row


class WishesTests(unittest.TestCase):
    """The one local file: wishes, the goal of the day and its score, the goals, the release and the install ways."""

    def write(self, data: dict) -> Path:
        p = temp() / "wishes.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        return p

    def test_every_state_in_the_words_a_person_reads(self):
        pairs = [("not-started", "thinking"), ("being-drawn", "thinking"), ("drawn", "drawn"),
                 ("being-coded", "being coded"), ("in-app", "in the app"), ("tested", "tried")]
        got = rb.read_wishes(self.write({"wishes": [wish(wish=f"w {s}", state=s) for s, _ in pairs]}))
        self.assertEqual([w["state_words"] for w in got["wishes"]], [word for _, word in pairs])

    def test_parked_adds_parked_by_you(self):
        got = rb.read_wishes(self.write({"wishes": [wish(state="not-started", parked=True)]}))
        self.assertEqual(got["wishes"][0]["state_words"], "thinking, parked by you")

    def test_a_missing_or_broken_file_is_a_calm_state_never_an_error(self):
        missing = rb.read_wishes(temp() / "wishes.json")
        self.assertEqual(missing["state"], "missing")
        self.assertEqual((missing["wishes"], missing["goals"]), ([], []))
        self.assertIsNone(missing["score"]["serious_faults_now"])
        p = temp() / "wishes.json"
        p.write_text("{not json", encoding="utf-8")
        self.assertEqual(rb.read_wishes(p)["state"], "bad")
        self.assertEqual(rb.read_wishes(self.write({"wishes": "no"}))["state"], "bad")

    def test_the_goal_and_the_score_are_read_and_a_missing_number_is_not_measured_never_zero(self):
        got = rb.read_wishes(self.write({"wishes": [], "goal": "Existing things work in daily use",
                                         "release": {"goal": "First public test release", "now": "0 of 8 conditions hold today"},
                                         "score": {"date": "2026-12-23", "serious_faults_morning": 79, "serious_faults_now": 75, "steps_total": 10}}))
        self.assertEqual(got["goal"], "Existing things work in daily use")      # the release goal never replaces it
        self.assertEqual(got["release"]["goal"], "First public test release")
        self.assertEqual(got["score"], {"date": "2026-12-23", "serious_faults_morning": 79, "serious_faults_now": 75,
                                        "steps_passing": None, "steps_total": 10})
        self.assertIsNone(got["score"]["steps_passing"])          # missing is null, never 0

    def test_a_real_zero_is_kept_and_junk_is_not_a_number(self):
        got = rb.read_wishes(self.write({"wishes": [], "score": {"steps_passing": 0, "steps_total": "ten", "serious_faults_now": -1}}))
        self.assertEqual(got["score"]["steps_passing"], 0)
        self.assertIsNone(got["score"]["steps_total"])
        self.assertIsNone(got["score"]["serious_faults_now"])

    def test_goals_come_from_the_same_file_in_plain_words(self):
        got = rb.read_wishes(self.write({"wishes": [], "goals": [{"goal": "The page tells the truth", "now": "It follows main."}]}))
        self.assertEqual(got["goals"], [{"goal": "The page tells the truth", "now": "It follows main."}])

    def test_ids_pr_numbers_file_names_and_hashes_are_refused(self):
        clean = wish(wish="A clean wish", next="nothing to see")
        rows = [clean,
                wish(wish="Fix G1 now"),
                wish(wish="See PR #305"),
                wish(wish="Edit tools/roadmap.py"),
                wish(wish="From commit 39dfb72d"),
                wish(wish="The old F1-F12 list"),
                wish(wish="Rows B-25 and D4 and P4-26 and R1")]
        got = rb.read_wishes(self.write({"wishes": rows}))
        self.assertEqual([w["wish"] for w in got["wishes"]], ["A clean wish"])
        self.assertEqual(got["refused"], 6)

    def test_a_goal_or_a_condition_with_an_id_is_refused_too(self):
        got = rb.read_wishes(self.write({"wishes": [], "goals": [{"goal": "G1 is gone", "now": "x"}, {"goal": "Fine", "now": "ok"}],
                                         "release": {"goal": "First public test release", "now": "0 of 8 conditions hold today",
                                                     "parked": "by you on 23 Dec",
                                                     "conditions": [{"condition": "F1 is fixed", "state": "not yet"},
                                                                    {"condition": "You say yes", "state": "not yet"}]}}))
        self.assertEqual([g["goal"] for g in got["goals"]], ["Fine"])
        self.assertEqual(got["release"]["parked"], "by you on 23 Dec")
        self.assertEqual(got["release"]["conditions"], [{"condition": "You say yes", "state": "not yet"}])

    def test_the_install_ways_are_read(self):
        got = rb.read_wishes(self.write({"wishes": [], "install": [{"way": "Linux", "works": "works today"},
                                                                   {"way": "Windows", "works": "not yet"},
                                                                   {"way": "Bad tools/x.py", "works": "no"}]}))
        self.assertEqual(got["install"], [{"way": "Linux", "works": "works today"}, {"way": "Windows", "works": "not yet"}])

    def test_a_picture_is_kept_only_when_it_is_a_png_or_jpeg_that_exists(self):
        d = temp()
        png, gif = d / "shot.png", d / "shot.gif"
        png.write_bytes(b"\x89PNG\r\n\x1a\n")
        gif.write_bytes(b"GIF89a")
        got = rb.read_wishes(self.write({"wishes": [wish(wish="one", picture=str(png)), wish(wish="two", picture=str(gif)),
                                                    wish(wish="three", picture=str(d / "gone.png")), wish(wish="four")]}))
        self.assertEqual([w["picture_url"] for w in got["wishes"]], ["/wish/picture/0", "", "", ""])
        self.assertEqual(got["wishes"][0]["picture"], str(png))

    def test_the_text_stays_text(self):
        evil = "<img src=x onerror=alert(1)> & <b>bold</b>"
        got = rb.read_wishes(self.write({"wishes": [wish(wish=evil)]}))
        self.assertEqual(got["wishes"][0]["wish"], evil)      # nothing stripped here or trusted later: the page sets textContent


class WorksTests(unittest.TestCase):
    """The three lists of what fully works: a number only when the separate check is done, and only lines with proof count."""

    def write(self, text: str, check: str | None = None) -> Path:
        d = temp()
        p = d / "FULLY-WORKING.md"
        p.write_text(text, encoding="utf-8")
        if check is not None:
            (d / "FULLY-WORKING-CHECK.md").write_text(check, encoding="utf-8")
        return p

    def test_a_missing_file_is_not_measured_never_zero(self):
        got = rb.read_working(temp() / "FULLY-WORKING.md")
        self.assertEqual(got["state"], "missing")
        for g in got["groups"].values():
            self.assertIsNone(g["works"])
            self.assertEqual(g["lines"], [])

    def test_no_separate_check_is_not_measured(self):
        got = rb.read_working(self.write("# Fully working\n## A. The Android app\nA works: 1 of 3\n"
                                         "1. Sign in - broken - a note\n"
                                         "2. Search - works (23 Dec) - `walk/report.md`\n"
                                         "3. Play - not tried - no walk record\n"))
        g = got["groups"]["app"]
        self.assertEqual(g["total"], 3)
        self.assertIsNone(g["works"])              # no separate check is written: not measured yet, never a guess
        self.assertEqual([r["state_words"] for r in g["lines"]], ["does not work", "works", "not tried"])

    def test_the_number_is_shown_when_the_check_agrees_with_the_list(self):
        got = rb.read_working(self.write("## A. The Android app\nA works: 1 of 2\n1. Sign in - broken\n2. Search - works - `walk/a.md`\n",
                                         "FW-checked: A 1/2, B 0/1, C 0/1\n"))
        self.assertEqual(got["groups"]["app"]["works"], 1)
        self.assertEqual(got["groups"]["app"]["total"], 2)

    def test_a_check_that_disagrees_with_the_list_is_not_measured(self):
        got = rb.read_working(self.write("## A. The Android app\nA works: 1 of 2\n1. x\n2. y\n", "FW-checked: A 2/2\n"))
        self.assertIsNone(got["groups"]["app"]["works"])

    def test_a_check_for_another_number_of_lines_is_not_measured(self):
        got = rb.read_working(self.write("## A. The Android app\nA works: 1 of 3\n1. x\n2. y\n", "FW-checked: A 1/3\n"))
        self.assertIsNone(got["groups"]["app"]["works"])    # the list says 3 lines, 2 were read

    def test_a_checked_zero_is_an_honest_zero(self):
        got = rb.read_working(self.write("## A. The Android app\nA works: 0 of 2\n1. x - broken\n2. y - not tried\n", "FW-checked: A 0/2\n"))
        self.assertEqual(got["groups"]["app"]["works"], 0)

    def test_a_broken_check_file_is_not_measured(self):
        got = rb.read_working(self.write("## A. The Android app\nA works: 1 of 1\n1. x\n", "some words, no FW-checked line\n"))
        self.assertIsNone(got["groups"]["app"]["works"])

    def test_each_group_has_its_own_list(self):
        got = rb.read_working(self.write("## A. The Android app\nA works: 1 of 1\n1. A - works - `a.md`\n"
                                         "## B. The server\nB works: 1 of 1\n1. B - works - `b.md`\n"
                                         "## C. The browser\nC works: 1 of 1\n1. C - works - `c.md`\n",
                                         "FW-checked: A 1/1, B 1/1, C 1/1\n"))
        self.assertEqual([got["groups"][k]["total"] for k in ("app", "server", "browser")], [1, 1, 1])
        self.assertEqual([got["groups"][k]["works"] for k in ("app", "server", "browser")], [1, 1, 1])

    def test_an_introduction_is_not_a_step(self):
        got = rb.read_working(self.write("## A. The Android app\n\nWhat a person does in the first hour.\n\n1. Sign in - works - `a.md`\n"))
        self.assertEqual(got["groups"]["app"]["total"], 1)

    def test_ids_hashes_and_file_names_are_not_shown(self):
        got = rb.read_working(self.write("## App\n1. P3-28 measure tools/x.py 39dfb72d - works - `walk/a.md` (B-140, #12)\n"))
        line = got["groups"]["app"]["lines"][0]
        self.assertEqual(rb.plain_problems(line["title"]), [])
        self.assertNotIn("P3-28", line["title"])
        for bad in ("P3-28", "39dfb72d", "tools/x.py", "B-140", "#12"):
            self.assertNotIn(bad, json.dumps(got))


class ClaimTests(unittest.TestCase):
    """Working now, as a person reads it: plain titles and "helpers", never an id, hash or model name."""

    ITEMS = {"P3-28": {"title": "Behind the scenes: measure the away-from-home address"}}

    def test_a_model_name_becomes_helpers(self):
        got = rb.plain_claim({"by": "Claude (Sonnet 5.6, lead) with SubQ helpers"}, self.ITEMS)
        self.assertEqual(got["by"], "helpers")

    def test_an_id_and_a_hash_become_the_plain_title_or_go(self):
        got = rb.plain_claim({"by": "Claude", "doing": "P3-28 measure 39dfb72d", "state": "Claude (Opus) stopped after 2 h"}, self.ITEMS)
        shown = json.dumps(got)
        for bad in ("P3-28", "39dfb72d", "Claude", "Sonnet", "Opus", "SubQ"):
            self.assertNotIn(bad, shown)
        self.assertIn("Behind the scenes: measure the away-from-home address", got["doing"])
        self.assertEqual(got["state"], "stopped after 2 h")

    def test_the_branch_and_the_pr_number_are_not_shown(self):
        got = rb.plain_claim({"by": "a developer", "branch": "task/P3-28-x", "pr": "305"}, self.ITEMS)
        self.assertEqual((got["branch"], got["pr"]), ("", ""))
        self.assertEqual(got["by"], "a developer")


class QueueTests(unittest.TestCase):
    def queue(self, body: str | None = None) -> Path:
        d = temp()
        if body is not None:
            (d / "q.py").write_text(body, encoding="utf-8")
        return d

    def test_the_status_line_is_read_into_done_in_work_and_waiting(self):
        d = self.queue('print("todo=5 doing=2 done=7 aside=1")\nprint("  a@w1  3 min")\n')
        self.assertEqual(rb.read_queue(d), {"state": "ok", "waiting": 5, "working": 2, "done": 7})

    def test_only_status_is_ever_run(self):
        d = self.queue('import sys\nassert sys.argv[1:] == ["status"], sys.argv\nprint("todo=1 doing=0 done=0 aside=0")\n')
        self.assertEqual(rb.read_queue(d)["state"], "ok")

    def test_the_console_window_is_asked_to_stay_hidden(self):
        seen: dict = {}

        def runner(cmd, **kw):
            seen.update(kw, cmd=cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="todo=1 doing=0 done=0 aside=0", stderr="")

        d = self.queue("")
        rb.read_queue(d, runner=runner)
        self.assertEqual(seen.get("creationflags"), launch.NO_WINDOW)
        self.assertEqual(seen.get("cwd"), str(d))
        self.assertEqual(seen["cmd"][-1], "status")

    def test_a_missing_or_failing_queue_is_a_calm_state(self):
        self.assertEqual(rb.read_queue(temp())["state"], "missing")
        self.assertEqual(rb.read_queue(self.queue("raise SystemExit(3)"))["state"], "bad")
        self.assertEqual(rb.read_queue(self.queue('print("nothing useful")'))["state"], "bad")


class UsageTests(unittest.TestCase):
    def write(self, text: str) -> Path:
        p = temp() / "usage.csv"
        p.write_text(text, encoding="utf-8")
        return p

    def test_the_newest_line_of_each_window_and_when_it_was_read(self):
        got = rb.read_usage(self.write(USAGE))
        self.assertEqual(got["state"], "ok")
        self.assertEqual(got["read_at"], "2026-12-22T21:15")
        self.assertEqual([(r["label"], r["percent"]) for r in got["rows"]],
                         [("Claude session", 57), ("Claude week", 52), ("OpenCode session", 38), ("OpenCode week", 41), ("OpenCode month", 20)])

    def test_a_junk_line_does_not_hide_the_others(self):
        got = rb.read_usage(self.write(USAGE + "junk\n2026-12-22T21:16,Claude,five_hour,not-a-number,x\n"))
        self.assertEqual(got["rows"][0], {"label": "Claude session", "percent": 57})

    def test_missing_is_a_calm_state(self):
        self.assertEqual(rb.read_usage(temp() / "usage.csv"), {"state": "missing", "rows": [], "read_at": ""})


class PathTests(unittest.TestCase):
    def test_the_defaults_name_no_person_and_a_setting_or_argument_wins(self):
        root = temp() / "checkout"      # absolute on every system: "C:/..." is a relative path on Linux
        # Windows has the owner's D: work folder; elsewhere the same layout under the home folder, because "D:/..." is a
        # relative path on Linux and would land inside the checkout (CI runs the roadmap tests on Linux).
        work = Path("D:/encore-work") if os.name == "nt" else Path.home() / "encore-work"
        op, qd, us, wf, nf, kf = rb.owner_paths(root, env={})
        self.assertEqual(op, root / "local" / "trail" / "OPEN.md")
        self.assertEqual(qd, work / "queue")
        self.assertEqual(us, qd / "usage.csv")
        self.assertEqual(wf, root / "local" / "trail" / "wishes.json")       # beside OPEN.md
        self.assertEqual(nf, root / "local" / "trail" / "roadmap-now.json")
        self.assertEqual(kf, work / "faults" / "FULLY-WORKING.md")
        self.assertEqual(rb.owner_paths(root, env={"ENCORE_OPEN_FILE": "x/OPEN.md"})[0], root / "x" / "OPEN.md")
        self.assertEqual(rb.owner_paths(root, open_file="y/OPEN.md", env={"ENCORE_OPEN_FILE": "x/OPEN.md"})[0], root / "y" / "OPEN.md")
        self.assertEqual(rb.owner_paths(root, open_file="y/OPEN.md", env={})[3], root / "y" / "wishes.json")
        self.assertEqual(rb.owner_paths(root, queue_dir="Q", env={})[1], root / "Q")
        self.assertEqual(rb.owner_paths(root, queue_dir="Q", env={})[2], root / "Q" / "usage.csv")
        self.assertEqual(rb.owner_paths(root, env={"ENCORE_WISHES_FILE": "w/wishes.json"})[3], root / "w" / "wishes.json")
        self.assertEqual(rb.owner_paths(root, wishes_file="v/wishes.json", env={"ENCORE_WISHES_FILE": "w/wishes.json"})[3], root / "v" / "wishes.json")
        self.assertEqual(rb.owner_paths(root, env={"ENCORE_WORKING_FILE": "k/works.md"})[5], root / "k" / "works.md")
        self.assertEqual(rb.owner_paths(root, working_file="j/works.md", env={"ENCORE_WORKING_FILE": "k/works.md"})[5], root / "j" / "works.md")

    def test_the_board_files_hold_no_user_folder(self):
        for name in ("roadmap_board.py", "roadmap_board.html", "roadmap_live.py"):
            text = (Path(__file__).resolve().parent / name).read_text(encoding="utf-8")
            self.assertNotIn("Users", text, name)


class BoardTopTests(unittest.TestCase):
    """The server: the files are read at every page load, and their paths are given to it."""

    def start(self) -> None:
        self.root = kit.tree()
        self.open = self.root / "owner" / "OPEN.md"                     # not the default place: the path is given
        self.open.parent.mkdir(parents=True)
        self.open.write_text("# the owner's list\n", encoding="utf-8")
        self.wishes = self.root / "owner" / "wishes.json"
        self.wishes.write_text(json.dumps({"goal": "The app works in daily use", "score": {"serious_faults_now": 75, "steps_total": 10},
                                          "wishes": [wish(wish="Welcome", state="being-coded")],
                                          "goals": [{"goal": "The page tells the truth", "now": "It follows main."}]}), encoding="utf-8")
        self.works = self.root / "owner" / "FULLY-WORKING.md"
        self.works.write_text("## App\nA works: 1 of 1\n1. Play a song - works - `walk/a.md`\n", encoding="utf-8")
        (self.root / "owner" / "FULLY-WORKING-CHECK.md").write_text("FW-checked: A 1/1\n", encoding="utf-8")
        self.queue = self.root / "queue"
        self.queue.mkdir()
        (self.queue / "q.py").write_text('print("todo=4 doing=1 done=9 aside=0")\n', encoding="utf-8")
        (self.queue / "usage.csv").write_text(USAGE, encoding="utf-8")
        self.srv = rb.make_server(self.root, 0, open_file=self.open, queue_dir=self.queue, wishes_file=self.wishes,
                                  working_file=self.works, now_file=self.root / "owner" / "roadmap-now.json")
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self._stop)

    def _stop(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()

    def state(self) -> dict:
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", "/api/state", headers={"Host": f"127.0.0.1:{self.port}"})
        data = json.loads(c.getresponse().read())
        c.close()
        return data

    def test_the_top_block_is_in_the_state(self):
        self.start()
        t = self.state()["top"]
        self.assertEqual(t["wishes"]["goal"], "The app works in daily use")
        self.assertEqual(t["wishes"]["score"]["serious_faults_now"], 75)
        self.assertIsNone(t["wishes"]["score"]["steps_passing"])
        self.assertEqual(t["wishes"]["wishes"][0]["state_words"], "being coded")
        self.assertEqual(t["working"]["groups"]["app"]["works"], 1)
        self.assertIsNone(t["working"]["groups"]["server"]["works"])
        self.assertEqual((t["queue"]["done"], t["queue"]["working"], t["queue"]["waiting"]), (9, 1, 4))
        self.assertEqual(t["usage"]["rows"][0], {"label": "Claude session", "percent": 57})
        self.assertEqual(t["usage"]["read_at"], "2026-12-22T21:15")

    def test_the_files_are_read_again_at_each_load_not_copied_at_start(self):
        self.start()
        self.assertEqual(self.state()["top"]["wishes"]["wishes"][0]["state_words"], "being coded")
        data = json.loads(self.wishes.read_text(encoding="utf-8"))
        data["wishes"][0]["state"] = "tested"
        self.wishes.write_text(json.dumps(data), encoding="utf-8")
        self.works.write_text("## App\nA works: 2 of 2\n1. Play a song - works - `walk/a.md`\n2. Search - works - `walk/b.md`\n", encoding="utf-8")
        (self.root / "owner" / "FULLY-WORKING-CHECK.md").write_text("FW-checked: A 2/2\n", encoding="utf-8")
        st = self.state()["top"]
        self.assertEqual(st["wishes"]["wishes"][0]["state_words"], "tried")
        self.assertEqual(st["working"]["groups"]["app"]["works"], 2)

    def test_a_missing_file_leaves_the_rest_of_the_board_working(self):
        self.start()
        self.wishes.unlink()
        st = self.state()
        self.assertEqual(st["top"]["wishes"]["state"], "missing")
        self.assertEqual(st["order"], ["P1-01", "P1-02", "P1-03"])

    def test_the_server_answers_on_this_computer_only(self):
        self.start()
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", "/api/state", headers={"Host": "evil.example"})
        self.assertEqual(c.getresponse().status, 403)
        c.close()

    def test_the_order_at_the_top_is_goal_wishes_changed_numbers_goals(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        order = [text.index(f'id="{i}"') for i in ("todayCard", "wishesCard", "changedCard", "headline", "goalsCard", "workingCard")]
        self.assertEqual(order, sorted(order))
        self.assertIn("renderBehind(); renderToday(); renderTop(); renderChanged(); renderHeadline();", text)

    def test_the_goals_card_says_goals_and_never_open_md_word_for_word(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        self.assertIn('"Goals"', text)
        self.assertNotIn("The four goals", text)
        self.assertNotIn("Done when:", text)
        self.assertNotIn("GOALS_HEADING", text)
        self.assertNotIn("read_goals", text)

    def test_the_blue_box_is_folded_at_the_bottom_and_the_numbers_are_one_small_line(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        footer = text[text.index("<footer>"):text.index("</footer>")]
        self.assertIn('id="pendingBox"', footer)
        self.assertIn("<details id=\"pendingBox\" hidden>", footer)
        self.assertIn('id="smallNumbers"', footer)
        self.assertLess(text.index('id="pendingBox"'), text.index("</footer>"))
        self.assertNotIn("pending", text[text.index("function renderBanners"):text.index("function renderPending")])

    def test_a_checked_time_never_stands_alone(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        self.assertIn('"Checked " + new Date().toLocaleTimeString() + freshWords()', text)
        self.assertNotIn('"Checked " + new Date().toLocaleTimeString();', text)
        self.assertIn('"Counted on " + countedOn(P.bars.generated) + freshWords()', text)


class PictureRouteTests(unittest.TestCase):
    """Only the files named in wishes.json are served, by their place in the list, and only PNG or JPEG."""

    def start(self) -> None:
        self.root = kit.tree()
        self.owner = self.root / "owner"
        self.owner.mkdir()
        self.png = self.owner / "shot.png"
        self.png.write_bytes(b"\x89PNG\r\n\x1a\nnot really, but bytes")
        (self.owner / "secret.txt").write_text("never served", encoding="utf-8")
        self.wishes = self.owner / "wishes.json"
        self.wishes.write_text(json.dumps({"wishes": [wish(wish="with a picture", picture=str(self.png)),
                                                     wish(wish="without one"),
                                                     wish(wish="a gif", picture=str(self.owner / "x.gif"))]}), encoding="utf-8")
        self.srv = rb.make_server(self.root, 0, wishes_file=self.wishes)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self._stop)

    def _stop(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()

    def get(self, path: str) -> tuple[int, bytes, str]:
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", path, headers={"Host": f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        body, ctype = r.read(), r.getheader("Content-Type") or ""
        c.close()
        return r.status, body, ctype

    def test_the_named_picture_is_served(self):
        self.start()
        code, body, ctype = self.get("/wish/picture/0")
        self.assertEqual((code, ctype), (200, "image/png"))
        self.assertEqual(body, self.png.read_bytes())

    def test_anything_else_is_refused(self):
        self.start()
        for path in ("/wish/picture/1", "/wish/picture/2", "/wish/picture/99", "/wish/picture/-1", "/wish/picture/x",
                     "/wish/picture/0/../secret.txt", "/wish/picture/../secret.txt"):
            code, body, _ = self.get(path)
            self.assertEqual(code, 404, path)
            self.assertNotIn(b"never served", body, path)
        self.assertEqual(self.get("/wish/picture/0?file=secret.txt")[1], self.png.read_bytes())   # a query never picks the file

    def test_a_deleted_picture_is_not_served_any_more(self):
        self.start()
        self.png.unlink()
        self.assertEqual(self.get("/wish/picture/0")[0], 404)


if __name__ == "__main__":
    unittest.main()
