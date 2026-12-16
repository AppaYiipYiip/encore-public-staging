"""Makes the rig's two accounts on a fresh Encore server (the walker's VM 109 rig, 16 Dec 2026): riley (owner) and sara (guest).

  python vm_setup.py http://192.168.11.106:4533

Needs the server's setup code (K7M-4PX, the rig's) and a LAN address. The new password is made here, written to
C:/dev/encore-shots-rig/pw-current.txt (the old one is kept as pw-pc-rig-old.txt) and appended to pw.txt (the grep guard's list);
it is never printed. Sara gets the same password: a throwaway rig account.
"""
import json, os, secrets, shutil, sys, urllib.request, urllib.error
BASE = sys.argv[1].rstrip("/") + "/encore/api/v1"
RIG = "C:/dev/encore-shots-rig"

def call(method, path, body=None, headers=None):
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(BASE + path, json.dumps(body).encode() if body is not None else None, h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")

pw = "Rig-" + secrets.token_urlsafe(12)
if os.path.exists(f"{RIG}/pw-current.txt") and not os.path.exists(f"{RIG}/pw-pc-rig-old.txt"):
    shutil.copy(f"{RIG}/pw-current.txt", f"{RIG}/pw-pc-rig-old.txt")
open(f"{RIG}/pw-current.txt", "w", encoding="utf-8").write(pw)
open(f"{RIG}/pw.txt", "a", encoding="utf-8").write("\n" + pw + "\n")
st, d = call("POST", "/setup/owner", {"username": "riley", "password": pw, "name": "Riley Park"}, {"X-Setup-Code": "K7M-4PX"})
print("owner:", st, list((d.get("data") or d).keys())[:6])
tok = None
st, d = call("POST", "/auth/login", {"username": "riley", "password": pw, "deviceName": "rig-walker", "deviceKind": "browser"})
dd = d.get("data") or d
tok = dd.get("token") or dd.get("deviceToken")
print("login:", st, bool(tok))
open(f"{RIG}/token-riley.txt", "w", encoding="utf-8").write(tok or "")
st, d = call("POST", "/invites", {"role": "guest"}, {"Authorization": "Bearer " + tok})
print("invite:", st)
inv = (d.get("data") or d).get("invite", {})
code = inv.get("code") or inv.get("token")
st, d = call("POST", "/auth/join", {"code": code, "username": "sara", "password": pw, "displayName": "Sara", "deviceName": "rig-walker"})
print("join sara:", st)
