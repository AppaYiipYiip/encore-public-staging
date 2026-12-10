"""Shared helpers for the web screenshot scripts of the rig."""
import json, sys
sys.path.insert(0, "C:/Users/marwa/Desktop/better audio player/encore-live/server/encore_server")
from tests.devtools import Browser, find_browser  # noqa: E402

RAW = "C:/dev/encore-shots-rig/raw/"
BASE = "http://localhost:4533"


def fill(b, element_id, value):
    b.js(f"(()=>{{const e=document.getElementById({json.dumps(element_id)});e.focus();e.value={json.dumps(value)};e.dispatchEvent(new Event('input',{{bubbles:true}}));}})()")


def rig_password():
    """The throwaway password of the rig accounts: kept in a file outside the repository (see rotate_pw.py)."""
    return open("C:/dev/encore-shots-rig/pw-current.txt", encoding="utf-8").read().strip()


def sign_in(b, user="riley", password=None):
    password = password or rig_password()
    b.go(BASE + "/encore/admin")
    b.pump(0.8)
    fill(b, "user", user)
    fill(b, "password", password)
    b.js("document.querySelector('button[type=submit]').click()")
    b.pump(2.5)
