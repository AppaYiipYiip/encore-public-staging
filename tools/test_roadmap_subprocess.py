"""No child of the roadmap tools may open a console window (on Windows the owner sees it as a black window flashing every second).

The board runs for hours, often under pythonw (no console), and starts git, gh and the counting script all the time - the page asks for its
state every second. On Windows a console program started by a console-less parent gets a NEW console unless CREATE_NO_WINDOW is passed, so
this reads the source: every subprocess call in tools/roadmap*.py must ask for it, and a new one cannot slip in without.
"""
from __future__ import annotations

import ast
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roadmap_launch as launch  # noqa: E402
import roadmap_work as rw  # noqa: E402

TOOLS = Path(__file__).resolve().parent
FILES = sorted(TOOLS.glob("roadmap*.py"))
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def calls_that_start_a_program(tree: ast.AST) -> list[ast.Call]:
    """subprocess.run(...), subprocess.Popen(...), a function imported from subprocess (from subprocess import Popen), and the runner/spawn
    hooks of these tools - the parameters they hand subprocess.run and subprocess.Popen to."""
    imported = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "subprocess" for a in n.names}
    out = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "subprocess") or (isinstance(f, ast.Name) and f.id in imported | {"runner", "spawn"}):
            out.append(n)
    return out


class NoConsoleWindowTests(unittest.TestCase):
    def test_every_subprocess_call_in_the_roadmap_tools_asks_for_no_console_window(self) -> None:
        missing = []
        for path in FILES:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for call in calls_that_start_a_program(tree):
                flags = [k.value for k in call.keywords if k.arg == "creationflags"]
                if not flags or (isinstance(flags[0], ast.Constant) and flags[0].value == 0):
                    missing.append(f"{path.name}:{call.lineno}")
        self.assertEqual(missing, [], "these subprocess calls would flash a console window on Windows: " + ", ".join(missing))

    def test_the_flag_is_the_platform_safe_constant(self) -> None:
        """Windows: subprocess.CREATE_NO_WINDOW; elsewhere 0 (the default), so the same call works on every platform."""
        self.assertEqual(launch.NO_WINDOW, NO_WINDOW)

    def test_git_and_gh_children_get_the_flag(self) -> None:
        seen = []

        def runner(cmd, **kw):
            seen.append(kw)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        rw.work_dir(TOOLS, runner=runner)
        rw.git_pending(TOOLS, runner=runner)
        rw.git_branch(TOOLS, runner=runner)
        rw._CACHE.clear()
        rw.github_prs(TOOLS, runner=runner)
        launch.code_date(TOOLS, ("roadmap_launch.py",), runner=runner)
        self.assertEqual(len(seen), 5)
        for kw in seen:
            self.assertEqual(kw.get("creationflags"), NO_WINDOW)

    def test_the_browser_app_window_is_started_with_the_flag_too(self) -> None:
        seen = []

        def spawn(cmd, **kw):
            seen.append(kw)

        env = {"ProgramFiles": r"C:\PF", "ProgramFiles(x86)": "", "LocalAppData": ""}
        what = launch.open_board(8765, True, env, "win32", exists=lambda p: "brave.exe" in str(p), spawn=spawn, tab=lambda url: None)
        self.assertEqual(what, "app window (brave.exe)")
        self.assertEqual(seen[0].get("creationflags"), NO_WINDOW)


if __name__ == "__main__":
    unittest.main()
