"""A fresh password for the rig's throwaway accounts through the Host's own reset (`op reset-password`, docs/36 section 6), printing nothing secret.

  python -I reset_rig_pw.py riley sara

Unlike rotate_pw.py (which changes the password through the API and writes pw.txt only at the end, so a refusal half-way loses the new password:
it did, on 10 Dec 2026), this writes the new password to pw-current.txt (and adds it to the list pw.txt) BEFORE it changes anything, then resets each account at the "computer" with the
server's own command (every device of the person is signed out; an owner's recovery key is replaced and saved next to pw.txt, never printed).
Run it with the rig server's settings (start_server.sh); it needs no old password.
"""
import json
import os
import secrets
import subprocess
import sys

RIG = "C:/dev/encore-shots-rig"
PW_FILE = RIG + "/pw-current.txt"  # the current password only
LIST_FILE = RIG + "/pw.txt"  # every private string, old and current, one a line: what the grep guard reads
SERVER = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "server", "encore_server"))
PY = "C:/dev/venv-encore-server-312/Scripts/python.exe"
ENV = dict(os.environ, ENCORE_DATA_DIR=RIG + "/encore-data2", ENCORE_MUSIC_DIR=RIG + "/music", ENCORE_NAVIDROME_URL="http://localhost:4534",
           ENCORE_NAVIDROME_ADMIN_USER="encore-admin", ENCORE_NAVIDROME_ADMIN_PASSWORD="rig-admin-0000-test")

new = "rig" + secrets.token_hex(10)  # letters and digits only: adb types them without trouble
open(PW_FILE, "w", encoding="utf-8").write(new)
open(LIST_FILE, "a", encoding="utf-8").write(new + "
")
for name in sys.argv[1:]:
    r = subprocess.run([PY, "-m", "encore_server", "op", "reset-password", name], cwd=SERVER, env=ENV, input=json.dumps({"password": new}),
                       capture_output=True, text=True)
    lines = r.stdout.splitlines()
    keys = [l for l in lines if l.startswith("recovery-key=")]
    if keys:
        open(f"{RIG}/recovery-key-{name}.txt", "w", encoding="utf-8").write(keys[0].split("=", 1)[1] + "\n")
    shown = [l for l in lines if not l.startswith("recovery-key=")]
    print(name, "exit", r.returncode, "|", " ".join(shown), "|", r.stderr.strip()[:200], "| recovery key saved" if keys else "")
print("new password saved to pw-current.txt and added to pw.txt (not printed)")
