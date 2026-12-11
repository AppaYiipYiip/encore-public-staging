"""Times the Encore server's own answers with curl (M-2, M-3, M-9, library sync: the part of a wait that is the server's).

    python -I server_timing.py [REPEATS]      (default 10; the rig server must be up on localhost:4533)

The numbers are for a server on THIS PC reached over loopback: no network, no router, no Funnel is in the path, so they are the
floor of what a phone sees, not what a phone sees. The test account `riley` signs in with the password in
C:/dev/encore-shots-rig/pw.txt; the password and the token are never printed or written. Output: one line per request with
n, median, worst (ms) of the time to the first byte and of the whole answer, as curl's -w reports them.
"""
import json
import os
import statistics
import subprocess
import sys
import urllib.request

BASE = "http://127.0.0.1:4533/encore/api/v1"  # not "localhost": Windows tries ::1 first and waits about 200 ms before it falls back to IPv4 (a first run showed 212 ms for everything)
PW_FILE = "C:/dev/encore-shots-rig/pw-current.txt"  # pw.txt is the list of private strings for the grep guard
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10


def login():
    pw = open(PW_FILE, encoding="utf-8").read().strip()
    body = json.dumps({"username": "riley", "password": pw, "deviceName": "rig-timing", "deviceKind": "browser"}).encode()
    req = urllib.request.Request(BASE + "/auth/login", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        out = json.loads(r.read())
    return out.get("token") or out.get("deviceToken") or (out.get("data") or {}).get("token")


def curl(path, token=None, method="GET", body=None, header_range=None):
    """One request; returns (ms to first byte, ms in all, bytes, http status)."""
    cmd = ["curl", "-s", "-o", "NUL" if os.name == "nt" else "/dev/null", "-m", "60", "-w", "%{time_starttransfer} %{time_total} %{size_download} %{http_code}", "-X", method]
    if token:
        cmd += ["-H", "Authorization: Bearer " + token]
    if body is not None:
        cmd += ["-H", "Content-Type: application/json", "--data-binary", json.dumps(body)]
    if header_range:
        cmd += ["-H", "Range: bytes=" + header_range]
    cmd.append(path if path.startswith("http") else BASE + path)
    out = subprocess.run(cmd, capture_output=True, text=True).stdout.split()
    return float(out[0]) * 1000, float(out[1]) * 1000, int(out[2]), out[3]


def get_json(path, token):
    req = urllib.request.Request(BASE + path, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def report(label, fn):
    rows = [fn() for _ in range(N)]
    first, total = [r[0] for r in rows], [r[1] for r in rows]
    codes = sorted({r[3] for r in rows})
    print(f"{label:<44} n={N:<3} first byte p50 {statistics.median(first):7.1f} ms worst {max(first):7.1f} | whole p50 {statistics.median(total):7.1f} ms worst {max(total):7.1f} | {rows[0][2]} bytes, status {','.join(codes)}")


token = login()
if not token:
    sys.exit("could not sign in")
print(f"server timing, {N} repeats each, loopback on this PC, curl -w; build of the server = this checkout")
report("GET /info (no sign-in)", lambda: curl("/info"))
report("POST /auth/login", lambda: curl("/auth/login", method="POST", body={"username": "riley", "password": open(PW_FILE, encoding="utf-8").read().strip(), "deviceName": "rig-timing", "deviceKind": "browser"}))
report("GET /me", lambda: curl("/me", token))
report("GET /playlists", lambda: curl("/playlists", token))
report("GET /library/changes (the library pull)", lambda: curl("/library/changes", token))
report("GET /playback", lambda: curl("/playback", token))
report("GET /jams/current", lambda: curl("/jams/current", token))
report("GET /notifications", lambda: curl("/notifications", token))
# The server's part of a press on a song that is on the server: the address of its stream, then the first bytes of the file
# (through the music server). The phone adds its own player start-up on top of these two.
refs = get_json("/library/changes", token).get("refs") or []
if refs:
    rid = refs[0]["id"]
    report("GET /refs/{id}/stream-url", lambda: curl(f"/refs/{rid}/stream-url", token))
    url = get_json(f"/refs/{rid}/stream-url", token)["url"]
    host = BASE.split("/encore/")[0]
    report("GET the stream, Range 0- (first bytes)", lambda: curl(host + url, token, header_range="0-"))
