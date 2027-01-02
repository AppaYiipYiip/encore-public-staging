#!/bin/sh
# Starts as root only to make the data folder writable, then runs the server as an ordinary user (uid 1000).
# A folder the person made (or Docker made for them) is often owned by root; a server that then cannot open its database and
# restarts forever is the worst first minute, so the fix is here and not in the install guide.
set -e

# What the data folder holds (accounts, sign-ins, the keys of add-ons) is for this server alone: no other account of the computer may open the folder. Done at every start,
# so an install that is already there is covered by the update itself, whichever `encore` command ran it. Only a folder that is Encore's own (empty, or holding its
# database), and never when that would shut out the user the database belongs to (the backup runs as that user). A disk that cannot do it does not stop the server.
close_data_folder() {
    data="${ENCORE_DATA_DIR:-/data}"
    [ -d "$data" ] || return 0
    if [ -e "$data/encore.db" ]; then
        owner="$(stat -c %u "$data/encore.db")"
        [ "$owner" = 0 ] || [ "$owner" = "$(stat -c %u "$data")" ] || return 0
    elif [ -n "$(ls -A "$data")" ]; then
        return 0
    fi
    chmod 700 "$data" || echo "entrypoint: the data folder could not be closed to the computer's other accounts" >&2
}

if [ "$(id -u)" = "0" ]; then
    if [ "$(stat -c %u /data)" != "1000" ]; then
        chown -R 1000:1000 /data
    fi
    close_data_folder
    # The Soulseek program's folder (deploy/compose.yaml): Docker makes it as root; the program and this server both run as user 1000.
    if [ -d /slskd ] && [ "$(stat -c %u /slskd)" != "1000" ]; then
        chown -R 1000:1000 /slskd 2>/dev/null || true
    fi
    # The folder the server keeps songs in, inside the music folder (never the whole library: that is the person's).
    if [ -d /music ] && [ ! -e /music/Encore ]; then
        mkdir -p /music/Encore 2>/dev/null || true
    fi
    if [ -d /music/Encore ] && [ "$(stat -c %u /music/Encore)" != "1000" ]; then
        chown 1000:1000 /music/Encore 2>/dev/null || true
    fi
    # The server keeps ONE supplementary group, the helper's (docs/36 section 3: the socket is root:encore-helper, mode 660), when the install has a helper; none otherwise. `--init-groups` would
    # drop the group the compose file gave this container, and `--keep-groups` would keep root's own group 0 as well: the id is named, and it must be a number.
    case "${ENCORE_HELPER_GID:-}" in
        "") exec setpriv --reuid=1000 --regid=1000 --clear-groups "$@" ;;
        # not a number, or 0 / a number that starts with 0: root's group is never the helper's (a wrong .env must not hand the server group 0)
        *[!0-9]* | 0*) echo "entrypoint: ENCORE_HELPER_GID is not a usable group number: the helper's group is not used" >&2; exec setpriv --reuid=1000 --regid=1000 --clear-groups "$@" ;;
        *) exec setpriv --reuid=1000 --regid=1000 --groups="$ENCORE_HELPER_GID" "$@" ;;
    esac
fi
exec "$@"
