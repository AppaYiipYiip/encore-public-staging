#!/usr/bin/env bash
# An install that exists, brought to this change by ITS OWN `encore update` (the script and the compose file of the branch it was installed from).
#
# The install is made by the old installer from the old image, with the Host's own slskd saved and switched on. Then, in order:
#   1. an update to a version whose Soulseek program cannot be downloaded: the old `encore` command stops and what runs keeps running;
#   2. the update to this change: everything runs, the Soulseek program waits and publishes nothing, the saved slskd is still there, and the new warning is asked for;
#   3. with the new `encore` command, an update whose Soulseek program cannot be downloaded goes through without it.
#
#   sudo bash update_e2e.sh OLD_SERVER_FOLDER IMAGE TAG        (CI: the image is in a local registry, pulled the way a stranger's is)
set -Eeuo pipefail

OLD="${1:?the server folder of the version to update from}"
IMAGE="${2:?the image, without its tag}"
TAG="${3:?the tag}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NEW="$HERE/../.."
DIR=/opt/encore
BASE="http://127.0.0.1:4533"
API="$BASE/encore/api/v1"
WORK="$(mktemp -d)"
PASSWORD="correct horse battery"

dump() {
    docker version --format 'docker {{.Server.Version}}' 2>/dev/null || true
    docker info --format 'storage {{.Driver}}' 2>/dev/null || true
    echo "can the running program be kept under another name (the way back):"
    docker tag "$(docker inspect --format '{{.Image}}' "$(docker compose --project-directory "$DIR" ps -q encore-server)" 2>/dev/null)" "$IMAGE:diagnosis" 2>&1 && echo yes || true
    tail -n 40 /var/log/encore-install.log 2>/dev/null || true
    docker ps -a 2>/dev/null || true
    [ ! -f "$DIR/compose.yaml" ] || docker compose --project-directory "$DIR" logs --tail 40 2>/dev/null || true
}
fail() {
    echo "::error::UPDATE E2E FAILED: $*"
    dump
    exit 1
}
trap 'fail "the script stopped at line $LINENO"' ERR
step() { printf '\n=== %s\n' "$*"; }
ok() { printf '  ok: %s\n' "$*"; }
answers() { [ "$(curl -s -o /dev/null -w '%{http_code}' "$API/info")" = 200 ]; }
signs_in() {
    curl -s -X POST "$API/auth/login" -H 'Content-Type: application/json' \
        -d "$(jq -nc --arg p "$PASSWORD" '{username:"riley",password:$p,deviceName:"ci",deviceKind:"phone"}')" | jq -e '.person.role == "owner"' >/dev/null
}
dc() { docker compose --project-directory "$DIR" "$@"; }
publish() { # publish SERVER_FOLDER: its image is what the registry holds under the tag
    local before
    before="$(docker image inspect --format '{{.Id}}' "$IMAGE:$TAG" 2>/dev/null || true)"
    docker build -q -t "$IMAGE:$TAG" "$1" >/dev/null
    docker push -q "$IMAGE:$TAG" >/dev/null
    # as on a Host's computer: the new version is out there, and here the tag still names what was installed, until the update pulls it
    [ -z "$before" ] || docker tag "$before" "$IMAGE:$TAG"
}
broken() { # a copy of this change whose Soulseek program is an image that does not exist
    rm -rf "$WORK/broken"
    cp -a "$NEW" "$WORK/broken"
    sed -i "s#image: slskd/slskd:.*#image: ${IMAGE%/*}/no-such-program:1#" "$WORK/broken/deploy/compose.yaml"
    echo "# $1" >>"$WORK/broken/deploy/compose.yaml"
    publish "$WORK/broken"
}

[ "$(id -u)" = 0 ] || fail "run this as root (sudo)"

step "an install of the version before, with the Host's own slskd saved and on"
publish "$OLD"
printf '%s\n' "$PASSWORD" >"$WORK/pw"
chmod 600 "$WORK/pw"
mkdir -p /srv/music
bash "$OLD/deploy/install.sh" --yes --image "$IMAGE" --tag "$TAG" --name CI --music-dir /srv/music --owner riley --owner-password-file "$WORK/pw" >"$WORK/install.out" 2>&1 \
    || { cat "$WORK/install.out"; fail "the old install did not finish"; }
answers || fail "the old install does not answer"
printf 'ci-key-of-a-slskd-000000000000\n' | encore soulseek connect http://slskd.invalid:5030 >"$WORK/connect.out" 2>&1 || { cat "$WORK/connect.out"; fail "connect on the old version"; }
printf 'yes\n' | encore soulseek on >"$WORK/on.out" 2>&1 || { cat "$WORK/on.out"; fail "switching it on, on the old version"; }
ok "installed, connected and on"
running_before="$(dc ps -q encore-server)"

step "an update that cannot download the Soulseek program: the old command stops, what runs keeps running"
broken first
if encore update >"$WORK/update1.out" 2>&1; then cat "$WORK/update1.out"; fail "the old update went through without the program's image"; fi
cat "$WORK/update1.out"
answers || fail "the server stopped answering after a failed update"
[ "$(dc ps -q encore-server)" = "$running_before" ] || fail "the running server was replaced by a failed update"
signs_in || fail "nobody can sign in after a failed update"
ok "the old server still runs and signs people in"

step "the update to this change, by the old command"
publish "$NEW"
encore update >"$WORK/update2.out" 2>&1 || { cat "$WORK/update2.out"; fail "encore update failed"; }
cat "$WORK/update2.out"
answers || fail "no answer after the update"
signs_in || fail "the owner cannot sign in after the update"
for service in navidrome encore-server slskd; do [ -n "$(dc ps -q "$service")" ] || fail "$service is not there"; done
ok "all three services are there"
for _ in $(seq 1 30); do [ "$(dc exec -T slskd cat /app/encore-alive 2>/dev/null)" = idle ] && break; sleep 2; done
[ "$(dc exec -T slskd cat /app/encore-alive)" = idle ] || fail "the Soulseek program does not wait"
ports="$(docker inspect "$(dc ps -q slskd)" --format '{{range $p, $b := .NetworkSettings.Ports}}{{if $b}}{{$p}} {{end}}{{end}}')"
[ -z "$ports" ] || fail "the Soulseek program publishes $ports"
ok "it waits, and publishes nothing"
status="$(encore soulseek status 2>&1)" || fail "soulseek status"
echo "$status"
grep -q "http://slskd.invalid:5030" <<<"$status" || fail "the saved slskd is gone"
grep -q "Higher-quality songs: off" <<<"$status" || fail "it is used before the new warning is accepted"
grep -q "warning has changed" <<<"$status" || fail "the new warning is not asked for"
if printf 'yes\n' | encore soulseek on >"$WORK/on2.out" 2>&1; then fail "it was switched on without the typed sentence or the flag"; fi
encore soulseek on --accept-responsibility >"$WORK/on3.out" 2>&1 || { cat "$WORK/on3.out"; fail "the accept flag did not switch it on"; }
encore soulseek status | grep -q "Higher-quality songs: on" || fail "not on after accepting"
ok "the saved slskd is kept; it is used again only after the new warning is accepted"

step "from now on a program that cannot be downloaded stops nothing"
broken second
encore update >"$WORK/update3.out" 2>&1 || { cat "$WORK/update3.out"; fail "the new update stopped over the Soulseek program"; }
cat "$WORK/update3.out"
grep -q "Soulseek program could not be started" "$WORK/update3.out" || fail "the person is not told"
answers || fail "no answer after it"
signs_in || fail "nobody can sign in after it"
ok "everything else runs, and the person is told"

step "ALL GOOD"
