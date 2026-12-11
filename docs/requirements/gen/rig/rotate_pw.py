"""SUPERSEDED by reset_rig_pw.py (10 Dec 2026): this writes the new password only at the end, so a refusal half-way loses it (it did).

Makes a fresh random password for the throwaway test accounts of the rig and sets it for the names given.

The password lives only in C:/dev/encore-shots-rig/pw.txt (outside the repository). Nothing is printed.
Usage: python rotate_pw.py OLD_PASSWORD_FILE_OR_VALUE name [name ...]   (first run: OLD is the value the accounts were made with)
Later runs: pass the word "file" as OLD to read the current one from pw.txt.
"""
import json, os, secrets, sys, urllib.request

PW_FILE = "C:/dev/encore-shots-rig/pw-current.txt"
BASE = "http://localhost:4533/encore/api/v1"


def call(path, body, token=None):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b"{}")


old = sys.argv[1]
if old == "file":
    old = open(PW_FILE, encoding="utf-8").read().strip()
new = "rig" + secrets.token_hex(10)  # letters and digits only: adb types them without trouble
for name in sys.argv[2:]:
    out = call("/auth/login", {"username": name, "password": old, "deviceName": "rig-rotate", "deviceKind": "browser"})
    token = out.get("token") or out.get("deviceToken") or (out.get("data") or {}).get("token")
    if not token:
        print(name, "no token in the answer; keys:", sorted(out)[:6]); sys.exit(1)
    call("/me/password", {"oldPassword": old, "newPassword": new}, token)
    print(name, "rotated")
os.makedirs(os.path.dirname(PW_FILE), exist_ok=True)
open(PW_FILE, "w", encoding="utf-8").write(new)
print("new password saved to pw.txt")
