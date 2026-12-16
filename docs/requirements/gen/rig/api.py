"""One call to the rig's Encore API as a rig account, printing the status and the start of the answer (never the password or a token).

  python -I api.py METHOD PATH [JSON_BODY] [--user riley]      e.g. python -I api.py PUT /people/sara '{"role": "inviter"}'

Signs in once per account as the device "rig-walker" (kind browser) and keeps the token in C:/dev/encore-shots-rig/token-<user>.txt
(outside the repository) for the next calls; the password is the rig's (pw-current.txt).
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:4533/encore/api/v1"
RIG = "C:/dev/encore-shots-rig"


def call(method, path, body=None, token=None):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode() if body is not None else None,
                                 {"Content-Type": "application/json"}, method=method)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def token_for(user):
    path = f"{RIG}/token-{user}.txt"
    if os.path.exists(path):
        tok = open(path, encoding="utf-8").read().strip()
        if call("GET", "/me", token=tok)[0] == 200:
            return tok
    pw = open(f"{RIG}/pw-current.txt", encoding="utf-8").read().strip()
    status, raw = call("POST", "/auth/login", {"username": user, "password": pw, "deviceName": "rig-walker", "deviceKind": "browser"})
    data = json.loads(raw or b"{}")
    tok = data.get("token") or data.get("deviceToken") or (data.get("data") or {}).get("token")
    if not tok:
        sys.exit(f"sign-in refused: {status} {sorted(data)}")
    open(path, "w", encoding="utf-8").write(tok)
    return tok


def main():
    args = [a for a in sys.argv[1:]]
    user = "riley"
    if "--user" in args:
        i = args.index("--user")
        user = args[i + 1]
        del args[i:i + 2]
    method, path = args[0], args[1]
    body = json.loads(args[2]) if len(args) > 2 else None
    status, raw = call(method, path, body, token_for(user))
    text = raw.decode("utf-8", "replace")
    print(status, text[:1500])


if __name__ == "__main__":
    main()
