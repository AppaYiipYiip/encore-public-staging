#!/usr/bin/env bash
# Builds the app for the browser (P6-02) into the folder the server image carries (server/encore_server/web_app, Dockerfile).
# Needs `flutter` and `dart` on the path. CI runs it through .github/actions/build-web; a person building their own image runs:
#
#   bash tools/build_web.sh && docker build server/encore_server
#
# Everything the page loads is in the build (--no-web-resources-cdn): a browser takes nothing from Google.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
dest="$root/server/encore_server/web_app"
cd "$root/app"

flutter pub get
dart run build_runner build --delete-conflicting-outputs
# The database's worker is compiled from the drift version the lock file names, never committed.
trap 'rm -f web/drift_worker.js web/drift_worker.js.deps' EXIT
dart compile js -O4 --no-source-maps -o web/drift_worker.js web/drift_worker.dart
flutter build web --release --no-wasm-dry-run --no-web-resources-cdn --base-href /encore/play/

# A build without one of these is a browser app that does not start: no image is better than that one.
for needed in index.html flutter_bootstrap.js main.dart.js drift_worker.js sqlite3.wasm \
    canvaskit/canvaskit.wasm canvaskit/chromium/canvaskit.wasm; do
    [ -s "build/web/$needed" ] || { echo "the web build has no $needed" >&2; exit 1; }
done

find "$dest" -mindepth 1 ! -name .gitkeep -delete
cp -a build/web/. "$dest/"
du -sh "$dest"
