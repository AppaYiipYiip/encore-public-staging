"""Runs tools/journeys/perf_session.py with one extra scenario, `scroll-here`: fling up and down on whatever screen is open now, touching nothing else.

    ANDROID_SERIAL=emulator-5554 python -X utf8 -I perf_here.py LABEL scroll-here [scroll-here ...]     (any scenario of perf_session.py also works)

Why: a screen cannot be read by name while a song plays (uiautomator never sees the moving progress bar as idle), so a run with a song playing (REQ-NFR-13)
opens the page and starts the song by hand first, then calls this. perf_session.py itself is not changed (the tool is shared, and a change to it goes through
the full pre-commit gate). Results go to docs/resource-samples/perf-LABEL--scroll-here.json (untracked) and a markdown row is printed.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PS = os.path.join(HERE, "..", "..", "..", "..", "tools", "journeys", "perf_session.py")
src = open(PS, encoding="utf-8").read().rsplit("\nmain()", 1)[0]
ns = {"__file__": os.path.abspath(PS), "__name__": "perf_session_wrapped"}
exec(compile(src, PS, "exec"), ns)
ns["SCENARIOS"]["scroll-here"] = lambda: ns["window"]("scroll-here", lambda: ns["fling"]())
ns["main"]()
