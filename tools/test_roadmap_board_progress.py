"""Tests of the board's Progress card and of the picture book served at /book/: the numbers and the moment they were
counted, the missing or broken files, the path guard, and that a page under /book/ has no way to write to the board."""
from __future__ import annotations

import http.client
import json
import os
import sys
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roadmap_board as rb  # noqa: E402
import roadmap_testkit as kit  # noqa: E402

HDR = {"X-Roadmap": "1", "Content-Type": "application/json"}


class Base(unittest.TestCase):
    def start(self, **tree_args) -> None:
        tree_args.setdefault("tasks", kit.BASE_TASKS)
        self.root = kit.tree(**tree_args)
        self.srv = rb.make_server(self.root, 0, queue_dir=self.root / "queue")   # a made-up queue folder: the tests never touch the owner's real one
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self._stop)

    def _stop(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()

    def call(self, method, path, body=None, headers=None, host=None, raw=False):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = {"Host": host or f"127.0.0.1:{self.port}"}
        h.update(headers or {})
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
        r = c.getresponse()
        data = r.read()
        hdrs = dict(r.getheaders())
        c.close()
        if raw:
            return r.status, data, hdrs
        return r.status, (json.loads(data) if (r.getheader("Content-Type") or "").startswith("application/json") else data)

    def state(self) -> dict:
        return self.call("GET", "/api/state")[1]

    def book(self) -> Path:
        d = self.root / "docs/requirements"
        d.mkdir(parents=True, exist_ok=True)
        return d


class ProgressTests(Base):
    def test_the_two_roadmap_bars_and_what_is_waiting_for_proof(self):
        self.start(order=["P1-02", "P1-03"],
                   status={"P1-01": {"state": "walked", "evidence": "walked on the pair, record t1"},
                           "P1-02": {"state": "built", "evidence": "built in #1"}})
        p = self.state()["progress"]
        # P1-01 is walked, P1-02 built, P1-03 not started: of all 3, 2 are built or done and 1 is proven
        self.assertEqual(p["built"], {"done": 2, "total": 3})
        self.assertEqual(p["proven"], {"done": 1, "total": 3})
        self.assertEqual(p["waiting"], ["P1-02"])

    def test_waiting_is_in_plan_order(self):
        self.start(order=["P1-02", "P1-03"],
                   status={"P1-02": {"state": "built", "evidence": "built in #1"},
                           "P1-03": {"state": "built", "evidence": "built in #2"}})
        self.assertEqual(self.state()["progress"]["waiting"], ["P1-02", "P1-03"])   # the plan's order, not the ids' or the file's

    def test_missing_files_are_a_short_line_and_never_an_error(self):
        self.start()
        st = self.state()
        self.assertEqual(st["progress"]["bugs"], {"state": "missing"})
        self.assertEqual(st["progress"]["bars"], {"state": "missing", "bars": []})
        self.assertEqual(st["book"], {"atlas": False, "designs": False})
        self.assertEqual(self.call("GET", "/")[0], 200)                          # the board still opens

    def test_faults_are_counted_and_the_open_serious_ones_are_listed(self):
        self.start()
        d = self.root / "docs/roadmap/progress"
        d.mkdir(parents=True)
        (d / "bugs.json").write_text(json.dumps({"updated": "2026-12-20", "bugs": [
            {"id": "B-1", "title": "Player stops", "severity": "high", "status": "open"},
            {"id": "B-2", "title": "Wrong cover", "severity": "medium", "status": "fixed"},
            {"id": "B-3", "title": "Crash on the TV", "severity": "high", "status": "walked"},
            {"id": "B-4", "title": "Not a fault", "severity": "low", "status": "dropped"},
            {"id": "B-5", "title": "Slow search", "severity": "medium", "status": "open"},
            {"id": "B-6", "title": "Small typo", "severity": "low", "status": "open"},
        ]}), encoding="utf-8")
        b = self.state()["progress"]["bugs"]
        self.assertEqual((b["state"], b["total"], b["fixed"], b["proven"]), ("ok", 5, 2, 1))   # the dropped one is not in the total
        self.assertEqual([x["id"] for x in b["open_high_medium"]], ["B-1", "B-5"])             # high first, then medium; low left out
        self.assertEqual([x["title"] for x in b["open_high_medium"]], ["Player stops", "Slow search"])

    def test_a_broken_faults_file_does_not_break_the_board(self):
        self.start()
        d = self.root / "docs/roadmap/progress"
        d.mkdir(parents=True)
        for junk in ("{not json", json.dumps({"bugs": "not a list"}), json.dumps([1, 2])):
            (d / "bugs.json").write_text(junk, encoding="utf-8")
            st = self.state()
            self.assertEqual(st["progress"]["bugs"]["state"], "bad", junk)
            self.assertEqual(self.call("GET", "/api/hello")[0], 200)

    def test_the_picture_book_bars_are_shown_and_a_zero_total_is_not_planned(self):
        self.start()
        d = self.book()
        (d / "progress.json").write_text(json.dumps({"generated": "2026-12-20", "bars": [
            {"key": "shots", "label": "Screenshots taken", "done": 167, "total": 250, "note": "of the screens in the book"},
            {"key": "tv", "label": "The TV design", "done": 0, "total": 0, "note": "waiting for the TV item"},
            {"key": "broken", "label": "Broken", "done": "x", "total": 3},
        ]}), encoding="utf-8")
        b = self.state()["progress"]["bars"]
        self.assertEqual(b["state"], "ok")
        self.assertEqual([(x["label"], x["done"], x["total"]) for x in b["bars"]],
                         [("Screenshots taken", 167, 250), ("The TV design", 0, 0)])       # the broken entry is skipped, not fatal
        (d / "progress.json").write_text("{nope", encoding="utf-8")
        self.assertEqual(self.state()["progress"]["bars"]["state"], "bad")

    def test_the_progress_card_sits_under_working_now_and_the_page_has_its_bars(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        self.assertLess(text.index('id="workingCard"'), text.index('id="progressCard"'))
        self.assertLess(text.index('id="progressCard"'), text.index('id="summary"'))
        for word in ("Roadmap items built", "Roadmap items PROVEN", "Faults found that are fixed", "Faults fixed AND proven",
                     "What is waiting for proof", "Open faults that matter", "Picture book (screens)", "Designs"):
            self.assertIn(word, text)

    def test_the_proven_bar_is_the_main_one_and_the_built_bar_is_the_pale_second(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        self.assertLess(text.index('barBlock("Roadmap items PROVEN"'), text.index('barBlock("Roadmap items built"'))   # proof first
        proven = next(line for line in text.splitlines() if 'barBlock("Roadmap items PROVEN"' in line)
        built = next(line for line in text.splitlines() if 'barBlock("Roadmap items built"' in line)
        self.assertIn(", wait)", proven)                 # the list of what waits stays under the proven bar
        self.assertIn(", true)", built)                  # built is drawn as the paler bar
        self.assertIn(".pbar.pale", text)

    def test_the_ten_second_refresh_never_rebuilds_the_drawer_under_a_half_typed_answer(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        poll = text[text.index("async function poll()"):text.index("setInterval(poll")]
        guard = poll.index('document.querySelector("#dFacts textarea")')
        self.assertLess(guard, poll.index("renderAll()"))          # the guard comes before the re-draw
        self.assertIn("return", poll[guard:poll.index("renderAll()")])

    def counter(self, body: str | None = None) -> Path:
        """A stand-in for the picture book's counter: it writes progress.json like gen/progress.py does."""
        gen = self.root / "docs/requirements/gen"
        gen.mkdir(parents=True, exist_ok=True)
        script = gen / "progress.py"
        script.write_text(body or (
            "import json, pathlib\n"
            "p = pathlib.Path(__file__).resolve().parents[1] / 'progress.json'\n"
            "p.write_text(json.dumps({'generated': '2026-01-01', 'bars': [{'key': 'a', 'label': 'Shots', 'done': 1, 'total': 2}]}))\n"
            "print('a: 1 of 2')\n"), encoding="utf-8")
        return script

    def test_the_one_command_counts_again_and_records_when(self):
        self.start()
        self.counter()
        moment = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
        r = rb.count_bars(self.root, now=moment)
        self.assertEqual((r["bars"], r["generated"]), (1, moment.isoformat(timespec="seconds")))
        data = json.loads((self.root / "docs/requirements/progress.json").read_text(encoding="utf-8"))
        self.assertEqual(data["generated"], moment.isoformat(timespec="seconds"))     # the moment is in the data
        self.assertEqual(data["bars"][0]["label"], "Shots")                            # the numbers stay the book's
        self.assertEqual(self.state()["progress"]["bars"]["generated"], moment.isoformat(timespec="seconds"))

    def test_the_counts_file_is_replaced_in_one_step_never_rewritten_in_place(self):
        self.start()
        self.counter()
        path = self.root / "docs/requirements/progress.json"
        with mock.patch.object(rb.os, "replace", wraps=os.replace) as replaced:
            rb.count_bars(self.root, now=datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc))
        replaced.assert_called_once()                          # one rename: a reader sees the old file or the new one
        src, dst = (Path(x) for x in replaced.call_args.args)
        self.assertEqual(dst, path)
        self.assertEqual(src.parent, path.parent)              # the temp file in the same folder, never another disk
        self.assertFalse(src.exists())                        # and it is gone afterwards
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["bars"][0]["label"], "Shots")

    def test_a_counter_that_writes_nothing_is_an_error_and_the_date_stays(self):
        self.start()
        d = self.root / "docs/requirements"
        d.mkdir(parents=True, exist_ok=True)
        path = d / "progress.json"
        path.write_text(json.dumps({"generated": "2026-01-01", "bars": []}), encoding="utf-8")
        self.counter("print('nothing to do')\n")
        with self.assertRaisesRegex(RuntimeError, "did not rewrite"):
            rb.count_bars(self.root, now=datetime(2026, 1, 2, tzinfo=timezone.utc))
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["generated"], "2026-01-01")   # no false "counted now"

    def test_a_counter_that_writes_junk_is_an_error_and_nothing_is_stamped(self):
        self.start()
        self.counter("open('docs/requirements/progress.json', 'w').write('not json')\n")
        with self.assertRaisesRegex(RuntimeError, "not the picture book's progress file"):
            rb.count_bars(self.root, now=datetime(2026, 1, 2, tzinfo=timezone.utc))

    def test_a_script_outside_the_checkout_is_refused(self):
        self.start()
        d = self.root / "docs/requirements"
        d.mkdir(parents=True, exist_ok=True)
        mine = d / "progress.json"
        mine.write_text(json.dumps({"generated": "2026-01-01", "bars": []}), encoding="utf-8")
        other = kit.tree()
        (other / "docs/requirements/gen").mkdir(parents=True)
        script = other / "docs/requirements/gen/progress.py"
        script.write_text("print('nothing')\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "must be inside"):
            rb.count_bars(self.root, script=script)
        self.assertEqual(json.loads(mine.read_text(encoding="utf-8"))["generated"], "2026-01-01")

    def test_counting_without_the_book_says_what_is_missing(self):
        self.start()
        with self.assertRaisesRegex(FileNotFoundError, "no counting script"):
            rb.count_bars(self.root)

    def test_the_progress_card_says_when_the_numbers_were_counted(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        self.assertIn("function countedOn(", text)
        self.assertIn("P.bars.generated", text)
        self.assertIn("Counted on", text)


class BookTests(Base):
    def book(self) -> Path:
        d = super().book()
        (d / "shots").mkdir(exist_ok=True)
        (d / "index.html").write_text("<!doctype html><title>book</title>", encoding="utf-8")
        (d / "atlas.html").write_text('<!doctype html><link rel="stylesheet" href="req.css"><img src="shots/a.png">', encoding="utf-8")
        (d / "design-index.html").write_text("<style>.x{}</style><script src=\"req.js\"></script>", encoding="utf-8")
        (d / "req.css").write_text(".x{}", encoding="utf-8")
        (d / "req.js").write_text("var x = 1;", encoding="utf-8")
        (d / "shots/a.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (d / "check.py").write_text("print(1)", encoding="utf-8")
        (d / "secret.json").write_text('{"password": "no"}', encoding="utf-8")
        (self.root / "outside.txt").write_text("the outside file", encoding="utf-8")
        return d

    def test_the_book_is_served_read_only_with_its_own_files(self):
        self.start()
        self.book()
        for path, ctype in (("/book/", "text/html"), ("/book/atlas.html", "text/html"), ("/book/atlas.html?v=2", "text/html"),
                            ("/book/design-index.html", "text/html"), ("/book/req.css", "text/css"),
                            ("/book/req.js", "text/javascript"), ("/book/shots/a.png", "image/png")):
            code, body, h = self.call("GET", path, raw=True)
            self.assertEqual(code, 200, path)
            self.assertTrue(h["Content-Type"].startswith(ctype), (path, h["Content-Type"]))
            self.assertNotIn("Access-Control-Allow-Origin", h)
        # only web content: the code and the data files in the same folder are not served
        for path in ("/book/check.py", "/book/secret.json", "/book/nothing.html"):
            self.assertEqual(self.call("GET", path, raw=True)[0], 404, path)

    def test_the_book_refuses_anything_outside_its_folder(self):
        self.start()
        self.book()
        self.assertEqual(self.call("GET", "/book/atlas.html", raw=True)[0], 200)
        for path in ("/book/../outside.txt", "/book/%2e%2e/outside.txt", "/book/..%2foutside.txt", "/book/%2e%2e%2foutside.txt",
                     "/book/%2E%2E/outside.txt", "/book//outside.txt", "/book/./outside.txt", "/book/C:/Windows/win.ini",
                     "/book/..%5coutside.txt", "/book/atlas.html%00.png", "/book/%252e%252e/outside.txt"):
            code, body, _ = self.call("GET", path, raw=True)
            self.assertEqual(code, 404, path)
            self.assertNotIn(b"the outside file", body, path)          # nothing of the outside file leaks
        self.assertEqual(self.call("GET", "/book/", host="evil.example", raw=True)[0], 403)   # another host cannot read it either

    def test_a_book_page_can_never_write_to_the_board(self):
        self.start()
        self.book()
        _, _, h = self.call("GET", "/book/atlas.html", raw=True)
        csp = h["Content-Security-Policy"]
        self.assertIn("connect-src 'none'", csp)          # no fetch, XHR, beacon or websocket: the only way a script could POST
        self.assertIn("form-action 'none'", csp)          # no form either
        self.assertIn("script-src 'self'", csp)           # its own req.js runs...
        self.assertNotIn("unsafe-inline", csp.split("script-src")[1].split(";")[0])   # ...but no inline script of its own
        self.assertIn("style-src 'self' 'unsafe-inline'", csp)                        # its inline styles do
        self.assertEqual(h.get("Cross-Origin-Opener-Policy"), "same-origin")        # a window it opens cannot be scripted back
        # the board's own page keeps 'self' for its API: the two policies are separate
        _, _, bh = self.call("GET", "/", raw=True)
        self.assertIn("connect-src 'self'", bh["Content-Security-Policy"])
        self.assertNotIn("Cross-Origin-Opener-Policy", bh)
        # what the board itself still checks: the custom header, and an Origin that is this server
        same = {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.port}"}
        note = {"item": "P1-01", "role": "owner", "by": "Owner", "body": "hello"}
        self.assertEqual(self.call("POST", "/api/notes", note, same)[0], 403)                 # no X-Roadmap
        self.assertEqual(self.call("POST", "/api/notes", note, {**HDR, "Origin": "http://evil.example"})[0], 403)   # another page
        self.assertEqual(self.call("POST", "/api/notes", note, {**HDR, "Origin": "null"})[0], 403)
        self.assertEqual(self.call("POST", "/book/atlas.html", {}, {**HDR, "Origin": f"http://127.0.0.1:{self.port}"})[0], 404)  # not a write address
        self.assertEqual(self.call("POST", "/api/notes", note, {**HDR, **same})[0], 200)      # the owner's own page still writes

    def test_the_header_links_appear_only_when_the_files_exist(self):
        self.start()
        self.assertEqual(self.state()["book"], {"atlas": False, "designs": False})
        d = self.root / "docs/requirements"
        d.mkdir(parents=True)
        (d / "atlas.html").write_text("a", encoding="utf-8")
        self.assertEqual(self.state()["book"], {"atlas": True, "designs": False})
        (d / "design-index.html").write_text("d", encoding="utf-8")
        self.assertEqual(self.state()["book"], {"atlas": True, "designs": True})


if __name__ == "__main__":
    unittest.main()
