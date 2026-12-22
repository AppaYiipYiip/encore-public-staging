#!/usr/bin/env bash
# The stranger's install, end to end (the advisor's job 9): docs/guides/install-test.md followed as written, then the first
# account through the setup routes, a made-up song played through the server's API, a backup with the documented command,
# the data destroyed, the backup restored, and the same song played again.
#
#   sudo bash install_walk.sh INSTALL_SH [OPTIONS FOR install.sh]
#
# INSTALL_SH is the install.sh the guide downloads (gh api ... > install.sh). The options after it are the installer's own
# (--image, --tag, --port, --dir, --music-dir): a local walk needs them for a throwaway registry or a port already taken, and
# CI passes none, so CI runs the guide's command exactly.
#
# The machine is a throwaway: the setup code, the backup key and the owner's password made here are worth nothing. This is
# engineering proof of the sequence, NOT a walked row (a walk is a person on the release-candidate pair).
set -Eeuo pipefail

INSTALL_SH="${1:?the install.sh the guide downloaded}"
shift || true
INSTALL_ARGS=()
DIR=/opt/encore
PORT=4533
while [ $# -gt 0 ]; do
    case "$1" in
        --image | --tag | --music-dir) INSTALL_ARGS+=("$1" "${2:?$1 needs a value}"); shift ;;
        --port) PORT="$2"; INSTALL_ARGS+=("$1" "$2"); shift ;;
        --dir) DIR="$2"; INSTALL_ARGS+=("$1" "$2"); shift ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; exit 2 ;;
    esac
    shift
done

BASE="http://127.0.0.1:${PORT}"
API="$BASE/encore/api/v1"
OWNER=ci-owner
SHOWN="CI owner"
WORK="$(mktemp -d)"
PASSWORD="$(head -c 32 /dev/urandom | base64 | tr -d '/+=\n' | cut -c1-24)"
SECRETS=("$PASSWORD")
# This run's own mark: the install it makes is the only thing it may ever destroy.
RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)-$$"
PROJECT="${COMPOSE_PROJECT_NAME:-encore}"

step() { printf '\n=== %s\n' "$*"; }
ok() { printf '  ok: %s\n' "$*"; }
mask() { # the text on stdin, with every secret this run made hidden
    local text secret
    text="$(cat)"
    for secret in "${SECRETS[@]}"; do
        if [ -n "$secret" ]; then text="${text//$secret/[secret]}"; fi
    done
    # The backup key has a shape of its own, masked even when the install died before the line that saved it.
    printf '%s\n' "$text" | sed -E 's/AGE-SECRET-KEY-1[0-9A-Z]+/[secret]/g'
}
dump() {
    printf -- '----- the last of the install output\n'
    if [ -f "$WORK/install.out" ]; then tail -n 40 "$WORK/install.out" | mask; fi
    printf -- '----- the containers\n'
    docker ps -a --filter "label=com.docker.compose.project=$PROJECT" --format '{{.Names}} {{.Status}}' 2>/dev/null || true
    if [ -f "$DIR/compose.yaml" ]; then docker compose --project-directory "$DIR" logs --tail 40 2>/dev/null | mask || true; fi
    printf -- '----- the names (never the values) in .env\n'
    sed 's/=.*/=.../' "$DIR/.env" 2>/dev/null || true
}
fail() { printf '::error::INSTALL WALK FAILED: %s\n' "$*"; dump; exit 1; }
trap 'fail "the script stopped at line $LINENO"' ERR

status_of() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
expect() { [ "$2" = "$3" ] || fail "$1: expected [$3], got [$2]"; ok "$1"; }
env_get() { sed -n "s/^$1=//p" "$DIR/.env" | head -1 | sed 's/^"\(.*\)"$/\1/'; }
login_token() {
    curl -sS -X POST "$API/auth/login" -H 'Content-Type: application/json' \
        -d "$(jq -nc --arg u "$OWNER" --arg p "$PASSWORD" '{username:$u,password:$p,deviceName:"install walk",deviceKind:"web"}')" \
        | jq -r '.deviceToken // empty'
}
song_ref() { # the ref of the made-up song, once the library has its file
    curl -sS "$API/library/files?since=0" -H "Authorization: Bearer $1" \
        | jq -r '.refs[] | select(.title == "Made-up Song") | select(.file.navidromeSongId != null) | .id' | head -1 || true
}
stream_song() { # stream_song TOKEN REF HEADERS OUT -> the sha256 of the audio
    local url
    url="$(curl -sS "$API/refs/$2/stream-url" -H "Authorization: Bearer $1" | jq -r '.url // empty')"
    [ -n "$url" ] || fail "the server gave no stream address for $2"
    curl -sS -D "$3" -o "$4" "$BASE$url"
    grep -qi '^content-type: audio/' "$3" || fail "the stream is not audio: $(grep -i '^content-type:' "$3" || true)"
    [ "$(stat -c %s "$4")" -gt 10000 ] || fail "the stream is too short: $(stat -c %s "$4") bytes"
    [ "$(od -An -tx1 -N4 "$4" | tr -d ' \n')" = 664c6143 ] || fail "the streamed bytes are not the FLAC file"
    sha256sum "$4" | cut -d' ' -f1
}

[ "$(id -u)" = 0 ] || fail "run this as root (sudo bash ...)"
command -v jq >/dev/null || fail "jq is needed"

# This walk installs Encore itself and then destroys it, so it must never run on an install it did not make: on a
# real server it would back the person's data up and then wipe it. $DIR and this compose project are the two signs.
if [ -e "$DIR" ]; then
    fail "$DIR already exists: this walk never touches an install it did not make."
fi
existing="$(docker ps -a --filter "label=com.docker.compose.project=$PROJECT" --format '{{.Names}}' 2>/dev/null || true)"
if [ -n "$existing" ]; then
    fail "Encore containers of the compose project '$PROJECT' are already here ($(printf '%s' "$existing" | head -3 | tr '\n' ' ')): this walk never touches an install it did not make."
fi

step "the guide's install: bash $INSTALL_SH ${INSTALL_ARGS[*]:-}"
bash "$INSTALL_SH" "${INSTALL_ARGS[@]}" >"$WORK/install.out" 2>&1 || { mask <"$WORK/install.out"; fail "install.sh did not finish"; }
KEY="$(grep -Eo 'AGE-SECRET-KEY-1[0-9A-Z]+' "$WORK/install.out" | head -1 || true)"
[ -n "$KEY" ] || fail "the installer showed no backup key"
printf '%s\n' "$KEY" >"$WORK/backup-key"
chmod 600 "$WORK/backup-key"
SECRETS+=("$KEY")
CODE="$(sed -n 's#.*/setup?code=\([2-9A-HJ-KM-NP-Z]\{3\}-[2-9A-HJ-KM-NP-Z]\{3\}\).*#\1#p' "$WORK/install.out" | head -1)"
[ -n "$CODE" ] || fail "the installer showed no setup link"
SECRETS+=("$CODE")
printf '%s\n' "$RUN_ID" >"$DIR/.install-walk"
mask <"$WORK/install.out"
ok "install.sh finished, and its backup key is saved for the restore"

step "the first account, through the setup routes (the guide's step 3)"
expect "the setup state without the code is refused" "$(status_of "$API/setup/state")" 403
expect "the setup state with the code" "$(status_of "$API/setup/state" -H "X-Setup-Code: $CODE")" 200
ANSWER="$(curl -sS -X POST "$API/setup/owner" -H "X-Setup-Code: $CODE" -H 'Content-Type: application/json' \
    -d "$(jq -nc --arg u "$OWNER" --arg p "$PASSWORD" --arg n "$SHOWN" '{username:$u,password:$p,name:$n}')")" || fail "the owner could not be made"
TOKEN="$(jq -r '.deviceToken // empty' <<<"$ANSWER")"
[ -n "$TOKEN" ] || fail "the owner answer held no device token"
KEY1="$(jq -r '.recoveryKey // empty' <<<"$ANSWER")"
[ -n "$KEY1" ] || fail "the owner answer held no recovery key"
SECRETS+=("$KEY1")
expect "the session the setup page gives works" "$(status_of "$API/me" -H "Authorization: Bearer $TOKEN")" 200
expect "the first run is closed for ever" "$(status_of "$API/setup/state" -H "X-Setup-Code: $CODE")" 404
ok "the owner was made: $OWNER"

step "a made-up song in the music folder"
MUSIC="$(env_get ENCORE_MUSIC_DIR)"
[ -n "$MUSIC" ] || fail "no music folder in $DIR/.env"
IMAGE="$(env_get ENCORE_IMAGE)"
TAG="$(env_get ENCORE_TAG)"
docker run --rm -v "$MUSIC:/music" --entrypoint ffmpeg "$IMAGE:$TAG" -hide_banner -loglevel error \
    -f lavfi -i "sine=frequency=440:duration=3" \
    -metadata title="Made-up Song" -metadata artist="Made-up Artist" -metadata album="Made-up Album" \
    -c:a flac /music/made-up-song.flac
[ -f "$MUSIC/made-up-song.flac" ] || fail "the song was not written"
ok "wrote $MUSIC/made-up-song.flac"

step "encore restart: the music server scans it and Encore links it"
encore restart >"$WORK/restart.out" 2>&1 || { mask <"$WORK/restart.out"; fail "encore restart failed"; }
mask <"$WORK/restart.out"
REF=""
for _ in $(seq 1 90); do
    REF="$(song_ref "$TOKEN")"
    [ -n "$REF" ] && break
    sleep 4
done
[ -n "$REF" ] || fail "the song never reached the library (6 minutes)"
ok "the song is in the library: $REF"

step "play it through the server's API (the stream returns audio bytes)"
SUM1="$(stream_song "$TOKEN" "$REF" "$WORK/first.headers" "$WORK/first.audio")"
ok "streamed $(stat -c %s "$WORK/first.audio") bytes of audio (sha256 $SUM1)"

step "a like, a playlist and a setting, so the restore has something to lose"
curl -sS -X PUT "$API/likes/$REF" -H "Authorization: Bearer $TOKEN" >"$WORK/like.json"
jq -e '.changed == true' "$WORK/like.json" >/dev/null || fail "the like was not made"
PLAYLIST="$(curl -sS -X POST "$API/playlists" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
    -d '{"name":"Install walk"}' | jq -r '.id // empty')"
[ -n "$PLAYLIST" ] || fail "the playlist was not made"
curl -sS -X POST "$API/playlists/$PLAYLIST/entries" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
    -d "$(jq -nc --arg r "$REF" '{songs:[{ref:$r}]}')" >/dev/null
curl -sS -X PATCH "$API/me" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"name":"Walk Owner"}' >/dev/null
expect "the setting is changed" "$(curl -sS "$API/me" -H "Authorization: Bearer $TOKEN" | jq -r .name)" "Walk Owner"
ok "the song is liked and in playlist $PLAYLIST"

step "a backup with the documented command"
encore backup >"$WORK/backup.out" 2>&1 || { mask <"$WORK/backup.out"; fail "encore backup failed"; }
mask <"$WORK/backup.out"
BACKUP="$(grep -Eo "$DIR/backups/encore-backup-[0-9]{8}-[0-9]{6}\.tar\.gz\.age" "$WORK/backup.out" | head -1 || true)"
if [ -z "$BACKUP" ]; then
    BACKUP="$(find "$DIR/backups" -maxdepth 1 -name 'encore-backup-*.age' -printf '%T@ %p\n' | sort -rn | head -1 | cut -d' ' -f2- || true)"
fi
[ -f "$BACKUP" ] || fail "no backup file was found"
cp -- "$BACKUP" "$WORK/saved-backup.age"
chmod 600 "$WORK/saved-backup.age"
ok "backup taken and copied out of $DIR: $(basename "$BACKUP") ($(stat -c %s "$WORK/saved-backup.age") bytes)"

step "destroy the data: encore uninstall --everything (the guide's 'start over completely')"
[ "$(cat "$DIR/.install-walk" 2>/dev/null || true)" = "$RUN_ID" ] \
    || fail "the install in $DIR does not carry this run's mark: refusing to destroy an install this walk did not make"
encore uninstall --everything --yes >"$WORK/uninstall.out" 2>&1 || { mask <"$WORK/uninstall.out"; fail "encore uninstall failed"; }
mask <"$WORK/uninstall.out"
[ ! -e "$DIR" ] || fail "the install folder is still there: $DIR"
[ -f "$MUSIC/made-up-song.flac" ] || fail "the music folder was touched"
ok "Encore and its data are gone; the music is still there"

step "the guide's install again, on the empty computer"
bash "$INSTALL_SH" "${INSTALL_ARGS[@]}" >"$WORK/install2.out" 2>&1 || { mask <"$WORK/install2.out"; fail "the second install.sh did not finish"; }
KEY2="$(grep -Eo 'AGE-SECRET-KEY-1[0-9A-Z]+' "$WORK/install2.out" | head -1 || true)"
if [ -n "$KEY2" ]; then SECRETS+=("$KEY2"); fi
mask <"$WORK/install2.out"
ok "installed again"

step "restore the backup with the documented command"
encore restore "$WORK/saved-backup.age" --yes --key-file "$WORK/backup-key" >"$WORK/restore.out" 2>&1 \
    || { mask <"$WORK/restore.out"; fail "encore restore failed"; }
mask <"$WORK/restore.out"
grep -q 'Restored from the backup' "$WORK/restore.out" || fail "the restore did not say it worked"

step "the same account and the same song after the restore"
TOKEN=""
for _ in $(seq 1 30); do
    TOKEN="$(login_token)"
    [ -n "$TOKEN" ] && break
    sleep 2
done
[ -n "$TOKEN" ] || fail "the owner cannot sign in after the restore"
expect "the owner signs in" "$(status_of "$API/me" -H "Authorization: Bearer $TOKEN")" 200
REF2=""
for _ in $(seq 1 30); do
    REF2="$(song_ref "$TOKEN")"
    [ -n "$REF2" ] && break
    sleep 2
done
expect "the same song is back" "$REF2" "$REF"
SUM2="$(stream_song "$TOKEN" "$REF2" "$WORK/second.headers" "$WORK/second.audio")"
expect "the same audio bytes" "$SUM2" "$SUM1"
expect "the setting is back" "$(curl -sS "$API/me" -H "Authorization: Bearer $TOKEN" | jq -r .name)" "Walk Owner"
expect "the like is back" \
    "$(curl -sS "$API/library/changes?since=0" -H "Authorization: Bearer $TOKEN" | jq -r --arg r "$REF" '[.likes[] | select(.ref == $r and .removed == false)] | length')" "1"
expect "the playlist holds the song" \
    "$(curl -sS "$API/playlists/$PLAYLIST" -H "Authorization: Bearer $TOKEN" | jq -r '[.entries[].ref] | join(",")')" "$REF"

step "ALL GOOD: installed by the guide, played, backed up, wiped, restored, played again"
