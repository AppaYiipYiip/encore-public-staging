#!/bin/bash
# Starts the Encore server natively (no Docker for it) against the throwaway Navidrome of the screenshot rig.
# Rig layout (everything under C:/dev/encore-shots-rig, none of it in the repository): music/, nd-data2/ (Navidrome), encore-data2/, raw/.
# The Navidrome admin below is a test login on a throwaway server on this PC: it opens nothing real.
# Runs the server of the checkout this script sits in (so a worktree runs its own copy); ENCORE_SERVER_DIR overrides.
cd "${ENCORE_SERVER_DIR:-$(dirname "$0")/../../../../server/encore_server}" || exit 1
export ENCORE_DATA_DIR="C:/dev/encore-shots-rig/encore-data2" ENCORE_MUSIC_DIR="C:/dev/encore-shots-rig/music"
export ENCORE_NAVIDROME_URL="http://localhost:4534" ENCORE_PORT=4533 ENCORE_HOST=0.0.0.0 ENCORE_SERVER_NAME="Maple Street"
export ENCORE_SETUP_CODE="K7M-4PX" ENCORE_YOUTUBE=0 ENCORE_CATALOGUE=0 ENCORE_ALBUM_PASS=0 ENCORE_AUTO_TOOLS=0
export ENCORE_NAVIDROME_ADMIN_USER="encore-admin" ENCORE_NAVIDROME_ADMIN_PASSWORD="rig-admin-0000-test"
export ENCORE_HOME_URL="http://10.0.2.2:4533"
exec "C:/dev/venv-encore-server-312/Scripts/python.exe" -m encore_server
