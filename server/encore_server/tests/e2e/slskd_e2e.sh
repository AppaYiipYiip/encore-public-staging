#!/usr/bin/env bash
# The single-quoted commands below are expanded by the shell inside the container, on purpose.
# shellcheck disable=SC2016
# Encore's own slskd against the REAL slskd image (docs/35 "Runs"), with NO route to Soulseek or anywhere else.
#
# The install's own compose file, unchanged, plus a file for this run alone: the network is `internal` (no way out), the Soulseek server is `fake_soulseek.py`
# beside them, and the real name of Soulseek's server is pointed at nothing as well. It proves what a stub cannot: that slskd reads the settings Encore writes,
# that the key works and the shipped sign-in does not, that the download folder is shared, that nothing is shared by default, and that "off" stops the program.
#
#   bash slskd_e2e.sh          builds the image from this folder; needs Docker (CI)
set -Eeuo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVER="$HERE/../.."
IMAGE=encore-slskd-e2e
D="$(mktemp -d)"
PASSWORD="correct horse battery"

dc() { docker compose --project-directory "$D" -f "$D/compose.yaml" -f "$D/compose.e2e.yaml" "$@"; }
dump() {
    dc ps -a || true
    dc logs --tail 60 || true
}
fail() {
    echo "::error::slskd E2E FAILED: $*"
    dump
    exit 1
}
trap 'fail "the script stopped at line $LINENO"' ERR
clean() { dc down -v >/dev/null 2>&1 || true; }
trap clean EXIT

step() { printf '\n=== %s\n' "$*"; }
ok() { printf '  ok: %s\n' "$*"; }
probe() { dc exec -T encore-server python - "$1" <"$HERE/slskd_probe.py"; }
in_slskd() { dc exec -T slskd bash -c "$1"; }
running_slskd() { in_slskd 'n=0; for f in /proc/[0-9]*/comm; do [ "$(cat "$f" 2>/dev/null)" = slskd ] && n=$((n+1)); done; echo "$n"'; }
wait_for() { # wait_for "what" SECONDS COMMAND...
    local what=$1 seconds=$2 end
    shift 2
    end=$((SECONDS + seconds))
    until "$@" >/dev/null 2>&1; do
        [ "$SECONDS" -lt "$end" ] || fail "it did not happen in ${seconds} s: $what"
        sleep 2
    done
    ok "$what"
}
no_program() { [ "$(running_slskd)" = 0 ]; }

step "the image of this change"
docker build -q -t "$IMAGE:ci" "$SERVER" >/dev/null

step "the install's compose file, on a network with no way out"
mkdir -p "$D/music/Library/Album" "$D/music/Own" "$D/music/Encore/Kept"
# Three kinds of file, to see what a share of each kind counts: music, a picture and a text file
head -c 4096 /dev/urandom >"$D/music/Library/Album/one.flac"
head -c 4096 /dev/urandom >"$D/music/Library/Album/two.mp3"
head -c 4096 /dev/urandom >"$D/music/Library/Album/cover.jpg"
head -c 4096 /dev/urandom >"$D/music/Library/Album/notes.txt"
head -c 4096 /dev/urandom >"$D/music/Own/mine.flac"
# a song Encore kept from elsewhere: "only the songs from Soulseek" must not offer it
head -c 4096 /dev/urandom >"$D/music/Encore/Kept/kept.flac"
# What must never be offered, whatever its ending or without one, beside folders whose names only look as if they had one
for name in bank.csv passwords.kdbx server.key README contacts.sqlite; do echo private >"$D/music/Library/Album/$name"; done
mkdir -p "$D/music/Library/Vol. 2" "$D/music/Library/Mr.Smith" "$D/music/Library/U.S.A"
head -c 4096 /dev/urandom >"$D/music/Library/Vol. 2/three.flac"
head -c 4096 /dev/urandom >"$D/music/Library/Mr.Smith/four.m4a"
echo private >"$D/music/Library/U.S.A/diary"
# an old library's folder name that is not UTF-8 (Latin-1): it cannot be named to slskd, so it is left out and nothing else stops
latin="$D/music/Library/Caf$(printf '\351')"
mkdir -p "$latin"
head -c 4096 /dev/urandom >"$latin/old.flac"
# a large library: every one of its folders is named to slskd
for i in $(seq 1 2000); do
    mkdir -p "$D/music/Library/Many/Artist $i"
    echo sound >"$D/music/Library/Many/Artist $i/track.ogg"
done
chmod -R a+rX "$D"
cp "$SERVER/deploy/compose.yaml" "$D/compose.yaml"
cat >"$D/.env" <<EOF
ENCORE_IMAGE=$IMAGE
ENCORE_TAG=ci
ENCORE_MUSIC_DIR=$D/music
ENCORE_NAVIDROME_ADMIN_USER=encore-admin
ENCORE_NAVIDROME_ADMIN_PASSWORD=$(head -c 24 /dev/urandom | base64 | tr -d '/+=\n')
ENCORE_PASSWORD_KEY=$(head -c 96 /dev/urandom | base64 -w0 | tr -d '/+=\n' | cut -c1-48)
ENCORE_YOUTUBE=0
ENCORE_LYRICS=0
ENCORE_AUTO_TOOLS=0
EOF
cat >"$D/compose.e2e.yaml" <<EOF
services:
  navidrome:
    extra_hosts: ["vps.slsknet.org:127.0.0.1"]
  encore-server:
    environment:
      ENCORE_SLSKD_SERVER: soulseek:2271
      ENCORE_TEST_NO_CATALOGUE: "1"
    extra_hosts: ["vps.slsknet.org:127.0.0.1"]
  slskd:
    extra_hosts: ["vps.slsknet.org:127.0.0.1"]
  soulseek:
    image: $IMAGE:ci
    entrypoint: ["python", "-u", "/fake/fake_soulseek.py"]
    volumes:
      - $HERE:/fake:ro
networks:
  default:
    internal: true
EOF
dc up -d
wait_for "the server answers" 120 dc exec -T encore-server python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:4533/encore/api/v1/info', timeout=3)"

step "there is no way out"
if in_slskd 'timeout 5 bash -c "exec 3<>/dev/tcp/1.1.1.1/443"' 2>/dev/null; then fail "slskd can reach the internet"; fi
if in_slskd 'timeout 5 bash -c "exec 3<>/dev/tcp/vps.slsknet.org/2271"' 2>/dev/null; then fail "slskd can reach Soulseek"; fi
ok "nothing outside this network answers"

step "before anybody says yes, the program does not run"
wait_for "it says it is waiting" 30 in_slskd '[ "$(cat /app/encore-alive)" = idle ]'
[ "$(running_slskd)" = 0 ] || fail "slskd runs before it was set up"
ok "no slskd process"
PORTS="$(docker inspect "$(dc ps -q slskd)" --format '{{range $p, $b := .NetworkSettings.Ports}}{{if $b}}{{$p}} {{end}}{{end}}')"
[ -z "$PORTS" ] || fail "slskd publishes a port: $PORTS"
ok "no published port"
[ "$(in_slskd 'id -u')" = 1000 ] || fail "slskd runs as another user"
ok "it runs as user 1000, not root"

step "the owner"
dc exec -T encore-server python -m encore_server setup --administrator-only >/dev/null
printf '{"username":"riley","password":"%s","name":"Riley"}' "$PASSWORD" | dc exec -T encore-server python -m encore_server setup >/dev/null

step "tap, accept, connected"
probe connect
[ "$(running_slskd)" = 1 ] || fail "slskd does not run"
ok "one slskd"
probe keys
[ "$(in_slskd 'stat -c %u:%a /app/encore-slskd.yml')" = "1000:600" ] || fail "the settings are not private to the user"
ok "the settings are the user's alone"
in_slskd 'echo shared >/app/downloads/probe.txt'
[ "$(dc exec -T encore-server cat /slskd/downloads/probe.txt)" = shared ] || fail "the download folder is not shared with Encore"
ok "Encore reads what slskd downloads"
if in_slskd 'touch /music/x' 2>/dev/null; then fail "slskd can write the music folder"; fi
ok "the music folder is read-only for slskd"

step "each of the four sharing answers, and the true count of files"
probe shares

step "a name that is refused, and an account signed in elsewhere"
probe refused
probe kicked
signed_in_before="$(dc logs soulseek 2>/dev/null | grep -c 'sign-in: kick-me')"
dc restart encore-server slskd >/dev/null
wait_for "the server answers again" 120 dc exec -T encore-server python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:4533/encore/api/v1/info', timeout=3)"
sleep 25
no_program || fail "a restart started the program again, which would throw the other one off"
[ "$(dc logs soulseek 2>/dev/null | grep -c 'sign-in: kick-me')" = "$signed_in_before" ] || fail "it signed in again after a restart"
ok "signed in elsewhere is remembered over a restart"
probe reconnect

step "one switch stops it"
probe off
wait_for "the program stops" 30 no_program
dc restart slskd >/dev/null
sleep 8
no_program || fail "a restart started it again"
ok "it stays off after a restart"

step "ALL GOOD"
