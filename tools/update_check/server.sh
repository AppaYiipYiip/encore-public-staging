#!/usr/bin/env bash
# N-55: a throwaway Encore server with synthetic music, built from a source tree and installed the way a stranger's is (install.sh, the headless door).
#
# ONLY for a machine that is thrown away afterwards: a build runner, or a spare virtual machine with a snapshot to roll back to. It installs into /opt/encore.
# It asks nothing of a catalogue or of YouTube: those are switched off BEFORE the first song is made, so no lookup about them ever happens.
#
#   sudo bash server.sh install SOURCE_DIR TAG PASSWORD_FILE    # SOURCE_DIR holds server/encore_server of the version to install
set -Eeuo pipefail

OWNER="${UC_OWNER:-riley}"
MUSIC="${UC_MUSIC:-/srv/music-uc}"
PORT="${UC_PORT:-4533}"
IMAGE=localhost:5000/encore-server
DIR=/opt/encore
ALBUMS=2
SONGS=6
SECONDS_A_SONG=70 # long enough that half of it (35 s) is a play, short enough to wait for

step() { printf '\n=== %s\n' "$*"; }
die() { printf 'update check, server: %s\n' "$*" >&2; exit 1; }

[ "${1:-}" = install ] || die "usage: sudo bash server.sh install SOURCE_DIR TAG PASSWORD_FILE"
SRC="${2:?the source tree}"
TAG="${3:?a tag}"
PWFILE="${4:?the owner password file}"
[ "$(id -u)" = 0 ] || die "run as root (sudo)"
[ -f "$SRC/server/encore_server/deploy/install.sh" ] || die "no install.sh under $SRC"
[ -r "$PWFILE" ] || die "the password file cannot be read"
[ ! -e "$DIR/compose.yaml" ] || die "an install is already in $DIR: this script is only for a machine that is thrown away"

step "the image of this version, in a registry of this machine"
docker inspect encore-uc-registry >/dev/null 2>&1 || docker run -d --name encore-uc-registry -p 127.0.0.1:5000:5000 registry:2 >/dev/null
docker start encore-uc-registry >/dev/null
for _ in $(seq 1 30); do curl -fsS -o /dev/null http://localhost:5000/v2/ && break; sleep 1; done
docker build -q -t "$IMAGE:$TAG" "$SRC/server/encore_server" >/dev/null
docker push -q "$IMAGE:$TAG" >/dev/null

step "the install, with an empty music folder"
mkdir -p "$MUSIC"
bash "$SRC/server/encore_server/deploy/install.sh" --yes --image "$IMAGE" --tag "$TAG" --name "Update check" --music-dir "$MUSIC" --port "$PORT" \
    --owner "$OWNER" --owner-password-file "$PWFILE" >/tmp/encore-uc-install.log 2>&1 || { tail -40 /tmp/encore-uc-install.log; die "install.sh did not finish"; }

step "no outside lookups on this server"
for name in ENCORE_YOUTUBE ENCORE_CATALOGUE ENCORE_ALBUM_PASS ENCORE_AUTO_TOOLS; do
    sed -i "/^${name}=/d" "$DIR/.env"
    printf '%s=0\n' "$name" >>"$DIR/.env"
done
docker compose --project-directory "$DIR" up -d >/dev/null 2>&1

step "synthetic music: $ALBUMS albums of $SONGS songs, ${SECONDS_A_SONG} s each"
for a in $(seq 1 "$ALBUMS"); do
    for t in $(seq 1 "$SONGS"); do
        docker run --rm --user 0 -v "$MUSIC:/out" --entrypoint ffmpeg "$IMAGE:$TAG" -loglevel error -y \
            -f lavfi -i "sine=frequency=$((180 + a * 120 + t * 41)):duration=${SECONDS_A_SONG}" -c:a libmp3lame -b:a 96k \
            -metadata title="Check Song $a-$t" -metadata artist="Update Check Band" -metadata album="Check Album $a" -metadata track="$t" "/out/check-$a-$t.mp3"
    done
done
chmod -R a+rX "$MUSIC"
docker compose --project-directory "$DIR" restart >/dev/null 2>&1

step "waiting until the server lists every song"
want=$((ALBUMS * SONGS))
BASE="http://127.0.0.1:${PORT}/encore/api/v1"
got=0
for _ in $(seq 1 90); do
    token="$(curl -s -X POST "$BASE/auth/login" -H 'Content-Type: application/json' \
        -d "$(python3 -c 'import json,sys; print(json.dumps({"username": sys.argv[1], "password": open(sys.argv[2]).readline().rstrip("\n"), "deviceName": "update check setup", "deviceKind": "phone"}))' "$OWNER" "$PWFILE")" |
        python3 -c 'import json,sys; print(json.load(sys.stdin).get("deviceToken", ""))' 2>/dev/null || true)"
    if [ -n "$token" ]; then
        got="$(curl -s "$BASE/library/files?since=0&limit=500" -H "Authorization: Bearer $token" |
            python3 -c 'import json,sys; print(sum(1 for r in json.load(sys.stdin).get("refs", []) if r.get("file")))' 2>/dev/null || echo 0)"
        curl -s -o /dev/null -X POST "$BASE/auth/logout" -H "Authorization: Bearer $token" -H 'Content-Type: application/json' -d '{}'
        [ "$got" -ge "$want" ] && break
    fi
    sleep 5
done
[ "$got" -ge "$want" ] || die "only $got of $want songs are listed after the wait"
printf 'ready: %s songs, tag %s, port %s, owner %s\n' "$got" "$TAG" "$PORT" "$OWNER"
