#!/usr/bin/env bash
# An install that exists, brought to this version by ITS OWN `encore update`: the script and the compose file of the last version without the Soulseek program's
# service (CI fixes that commit). It does not work from a later one: the steps below are about that first update.
#
# The install is made by the old installer from the old image, with the Host's own slskd saved and switched on. Then, in order:
#   1. an update to a version whose Soulseek program cannot be downloaded: the old `encore` command stops and what runs keeps running;
#   2. the update to this change: everything runs, the Soulseek program waits and publishes nothing, the saved slskd is still there, and the new warning is asked for;
#   3. with the new `encore` command, an update leaves the program alone where the Host runs their own; where Encore's own is chosen and the program cannot be
#      downloaded, the update goes through without it.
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
PUBLISHED=0
# publish SERVER_FOLDER: its image becomes what the registry holds under the tag. The tag on THIS computer is not touched: on a Host's computer it keeps naming
# what was installed until `encore update` pulls, and the pull is what this test must be like.
publish() {
    PUBLISHED=$((PUBLISHED + 1))
    local next="next-$PUBLISHED" host="${IMAGE%%/*}" repository="${IMAGE#*/}" kind
    local accept="application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json"
    docker build -q -t "$IMAGE:$next" "$1" >/dev/null
    docker push -q "$IMAGE:$next" >/dev/null
    kind="$(curl -fsS -D - -o "$WORK/manifest.json" -H "Accept: $accept" "http://$host/v2/$repository/manifests/$next" | tr -d '\r' | sed -n 's/^[Cc]ontent-[Tt]ype: //p')"
    curl -fsS -X PUT -H "Content-Type: $kind" --data-binary "@$WORK/manifest.json" "http://$host/v2/$repository/manifests/$TAG" >/dev/null
    docker rmi "$IMAGE:$next" >/dev/null 2>&1 || true
}
broken() { # a copy of this change whose Soulseek program is an image that does not exist
    rm -rf "$WORK/broken"
    cp -a "$NEW" "$WORK/broken"
    sed -i "s#image: slskd/slskd:.*#image: ${IMAGE%/*}/no-such-program:1#" "$WORK/broken/deploy/compose.yaml"
    echo "# $1" >>"$WORK/broken/deploy/compose.yaml"
    publish "$WORK/broken"
}

# What the servers keep is for them and the administrator alone. "nobody" stands for any other account of the computer; the first line proves the question is a real one.
closed_to_others() {
    local file seen=0
    runuser -u nobody -- test -r "$DIR/compose.yaml" || fail "the check is wrong: nobody cannot even reach $DIR"
    while IFS= read -r file; do
        seen=$((seen + 1))
        if runuser -u nobody -- test -r "$file"; then fail "another account can read $file"; fi
    done < <(find "$DIR/data" "$DIR/navidrome" -type f \( -name '*.db' -o -name '*.db-wal' -o -name '*.db-shm' \))
    [ "$seen" -ge 2 ] || fail "the two databases were not found"
    ok "no other account of this computer can read the databases ($seen files)"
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
closed_to_others
encore backup --quiet >"$WORK/backup.out" 2>&1 || { cat "$WORK/backup.out"; fail "no backup can be made after the update"; }
for service in navidrome encore-server slskd encore-discovery; do [ -n "$(dc ps -q "$service")" ] || fail "$service is not there"; done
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

step "from now on the program is not even asked for where the Host runs their own"
broken second
encore update >"$WORK/update3a.out" 2>&1 || { cat "$WORK/update3a.out"; fail "the new update stopped over a program this Host does not use"; }
cat "$WORK/update3a.out"
if grep -q "Soulseek program" "$WORK/update3a.out"; then fail "the program was asked for although the Host runs their own"; fi
answers || fail "no answer after it"
ok "an update leaves the program alone"

step "and with Encore's own chosen, a program that cannot be downloaded stops nothing"
# Only the choice is stored, with no account: the server writes slskd no settings without one, so nothing here ever signs in to Soulseek. (`encore soulseek setup`
# would also need the program, which the compose file of the step above cannot download.)
dc exec -T encore-server python -c 'from encore_server.config import Settings; from encore_server.db import Database; from encore_server.host_settings import HostSettings, addon_key; HostSettings(Database(Settings.from_env().db_path)).put_many({addon_key("lossless"): "runs"}, "ci")'
# read whole before it is searched: "grep -q" on the pipe would close it at the first line, and pipefail then fails a right answer
said="$(dc exec -T encore-server python -m encore_server op soulseek mode)"
grep -qx "mode=runs" <<<"$said" || fail "Encore's own is not the choice: $said"
broken third
encore update >"$WORK/update3.out" 2>&1 || { cat "$WORK/update3.out"; fail "the new update stopped over the Soulseek program"; }
cat "$WORK/update3.out"
grep -q "Soulseek program could not be started" "$WORK/update3.out" || fail "the person is not told"
answers || fail "no answer after it"
signs_in || fail "nobody can sign in after it"
ok "everything else runs, and the person is told"

step "a version that does not start is undone by itself"
rm -rf "$WORK/dead"
cp -a "$NEW" "$WORK/dead"
printf '\nENTRYPOINT ["false"]\n' >>"$WORK/dead/Dockerfile"
publish "$WORK/dead"
before="$(docker inspect --format '{{.Image}}' "$(dc ps -q encore-server)")"
if ENCORE_UPDATE_WAIT_TRIES=30 encore update >"$WORK/update4.out" 2>&1; then cat "$WORK/update4.out"; fail "a server that cannot start counted as updated"; fi
cat "$WORK/update4.out"
grep -q "went back by itself" "$WORK/update4.out" || fail "the person is not told that it went back"
answers || fail "no answer after going back"
signs_in || fail "nobody can sign in after going back"
[ "$(docker inspect --format '{{.Image}}' "$(dc ps -q encore-server)")" = "$before" ] || fail "it is not the program from before"
ok "the version from before runs again, and signs people in"

step "ALL GOOD"
