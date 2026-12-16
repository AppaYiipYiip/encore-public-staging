"""Makes (or removes) a playlist of 1,000 songs on the rig for the scroll measurement (M-1, REQ-NFR-01, 13).

    python -I scroll_playlist.py make       reads the server's files (/library/files), takes the songs that are 2000 ms long (those of make_scroll_library.py),
                                            makes the playlist "Scroll test 1000" for the account `riley` and adds them in batches of 250
    python -I scroll_playlist.py long       makes "Long tone": a playlist of the one 6-minute tone song (it plays through a whole scroll run)
    python -I scroll_playlist.py delete     removes both playlists again
    python -I scroll_playlist.py time       times (curl) the server's part of what a fresh phone pulls to know the library: /library/files in pages of 500

The account's password is in C:/dev/encore-shots-rig/pw.txt (a throwaway test password) and is never printed.
"""
import json
import statistics
import subprocess
import sys
import urllib.request

BASE = "http://127.0.0.1:4533/encore/api/v1"
NAME = "Scroll test 1000"
pw = open("C:/dev/encore-shots-rig/pw-current.txt", encoding="utf-8").read().strip()
req = urllib.request.Request(BASE + "/auth/login", json.dumps({"username": "riley", "password": pw, "deviceName": "rig-playlist", "deviceKind": "browser"}).encode(), {"Content-Type": "application/json"})
_o = json.loads(urllib.request.urlopen(req).read())
tok = _o.get("token") or _o.get("deviceToken") or (_o.get("data") or {}).get("token")


def call(path, method="GET", body=None):
    r = urllib.request.Request(BASE + path, json.dumps(body).encode() if body is not None else None, {"Authorization": "Bearer " + tok, "Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(r, timeout=60) as resp:
        return json.loads(resp.read() or b"{}")


def playlists():
    out = call("/playlists")
    return out.get("items") or out.get("data", {}).get("items") or []


def files():
    since, found = "0", []
    while True:
        page = call(f"/library/files?since={since}&limit=500")
        found += page["refs"]
        if not page.get("more"):
            return found
        since = str(page["cursor"])


what = sys.argv[1]
if what == "make":
    songs = [r["id"] for r in files() if r.get("durationMs") == 2000]
    print(len(songs), "songs of 2000 ms found")
    made = call("/playlists", "POST", {"name": NAME})
    pid = made.get("id") or made.get("data", {}).get("id")
    for i in range(0, len(songs), 250):
        call(f"/playlists/{pid}/entries", "POST", {"songs": [{"ref": s} for s in songs[i:i + 250]]})
    got = call(f"/playlists/{pid}")
    print("playlist", pid, "has", len(got.get("entries") or got.get("data", {}).get("entries") or []), "entries (or see the keys:", sorted(got)[:8], ")")
elif what == "long":
    # a one-song playlist whose song is the 6-minute tone (a song that keeps playing through a whole scroll run: REQ-NFR-13)
    ref = [r["id"] for r in files() if r.get("durationMs") == 360000][0]
    made = call("/playlists", "POST", {"name": "Long tone"})
    pid = made.get("id") or made.get("data", {}).get("id")
    call(f"/playlists/{pid}/entries", "POST", {"songs": [{"ref": ref}]})
    print("playlist Long tone", pid)
elif what == "delete":
    for p in playlists():
        if p.get("name") in (NAME, "Long tone"):
            call(f"/playlists/{p['id']}", "DELETE")
            print("deleted", p["id"])
elif what == "time":
    def one(path):
        out = subprocess.run(["curl", "-s", "-o", "NUL", "-w", "%{time_starttransfer} %{time_total} %{size_download}", "-H", "Authorization: Bearer " + tok, BASE + path], capture_output=True, text=True).stdout.split()
        return float(out[0]) * 1000, float(out[1]) * 1000, int(out[2])

    def line(label, rows):
        print(f"{label}: first byte p50 {statistics.median(r[0] for r in rows):.1f} ms worst {max(r[0] for r in rows):.1f}; whole p50 {statistics.median(r[1] for r in rows):.1f} ms worst {max(r[1] for r in rows):.1f}; {rows[0][2]} bytes (10 repeats, loopback)")

    pid = [p["id"] for p in playlists() if p.get("name") == NAME][0]
    line("GET /playlists/{id} (1,000 songs)", [one("/playlists/" + pid) for _ in range(10)])
    line("GET /library/files?limit=500, first page (500 songs)", [one("/library/files?since=0&limit=500") for _ in range(10)])
    page = call("/library/files?since=0&limit=500")
    line("GET /library/files, second page", [one(f"/library/files?since={page['cursor']}&limit=500") for _ in range(10)])
    line("GET /library/changes?since=0 (the account's own)", [one("/library/changes?since=0") for _ in range(10)])
