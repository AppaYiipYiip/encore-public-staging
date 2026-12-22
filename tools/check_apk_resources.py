#!/usr/bin/env python3
"""Proves a release APK still contains the resources that code looks up by NAME.

Resource shrinking drops every drawable that nothing references by id. A
resource found only by name at run time is invisible to it, so the APK can
build green and still have a media notification without buttons.

What is looked up by name, and where:

  drawable/ic_stat_encore        the small icon of the app's notifications and
                                of the media notification
                                (app/lib/app/notifications.dart:50,136,207;
                                app/lib/app/media_service.dart:16)
  drawable/audio_service_skip_previous
  drawable/audio_service_pause   the media notification's Previous, Pause,
  drawable/audio_service_play_arrow  Play and Next buttons below Android 13
  drawable/audio_service_skip_next   (audio_service 0.18.19 resolves each
                                MediaControl icon with getIdentifier,
                                AudioService.java:415-425 and 452; the controls
                                are set in
                                app/lib/playback/encore_audio_handler.dart:254-258)

No raw resource is looked up by name: Encore passes no sound name to
flutter_local_notifications (which would resolve it as "raw",
FlutterLocalNotificationsPlugin.java:1796), and audio_service resolves only
drawables.

The keep rule for these lives in app/android/app/src/main/res/raw/keep.xml.

Usage:

    python3 tools/check_apk_resources.py path/to/app-release.apk
    python3 tools/check_apk_resources.py path/to/app-release.apk --aapt2 /path/to/aapt2

aapt2 is taken from --aapt2, then $AAPT2, the newest build-tools of
$ANDROID_HOME or $ANDROID_SDK_ROOT (or the GitHub runner's SDK), then PATH.
Standard library only.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys

# (resource type, resource name, why code looks it up by name)
NEEDED = [
    ('drawable', 'ic_stat_encore',
     'the notification icon (app/lib/app/notifications.dart:50,136,207; '
     'app/lib/app/media_service.dart:16)'),
    ('drawable', 'audio_service_skip_previous',
     'the Previous button (MediaControl.skipToPrevious, '
     'app/lib/playback/encore_audio_handler.dart:255)'),
    ('drawable', 'audio_service_pause',
     'the Pause button (MediaControl.pause, '
     'app/lib/playback/encore_audio_handler.dart:256)'),
    ('drawable', 'audio_service_play_arrow',
     'the Play button (MediaControl.play, '
     'app/lib/playback/encore_audio_handler.dart:256)'),
    ('drawable', 'audio_service_skip_next',
     'the Next button (MediaControl.skipToNext, '
     'app/lib/playback/encore_audio_handler.dart:257)'),
]

# One entry of `aapt2 dump resources`:
#     resource 0x7f070083 drawable/ic_stat_encore
# A resource's configuration variants are listed under its one entry line.
ENTRY = re.compile(r'^\s*resource\s+0x[0-9a-fA-F]+\s+([a-z0-9_]+)/(\S+)\s*$')


def version_key(name: str) -> list[tuple[int, int | str]]:
    """Sorts build-tools directory names like `sort -V`: 36.0.0 after 35.0.0."""
    key: list[tuple[int, int | str]] = []
    for piece in re.split(r'[.\-]', name):
        key.append((0, int(piece)) if piece.isdigit() else (1, piece))
    return key


def newest_build_tools(sdk: str) -> str | None:
    root = os.path.join(sdk, 'build-tools')
    if not os.path.isdir(root):
        return None
    versions = [name for name in os.listdir(root)
                if os.path.isdir(os.path.join(root, name))]
    for version in sorted(versions, key=version_key, reverse=True):
        aapt2 = os.path.join(root, version, 'aapt2')
        if os.path.isfile(aapt2) or os.path.isfile(aapt2 + '.exe'):
            return aapt2 if os.path.isfile(aapt2) else aapt2 + '.exe'
    return None


def find_aapt2(given: str | None) -> str | None:
    if given:
        return given
    from_env = os.environ.get('AAPT2')
    if from_env:
        return from_env
    for variable in ('ANDROID_HOME', 'ANDROID_SDK_ROOT'):
        sdk = os.environ.get(variable)
        if sdk:
            found = newest_build_tools(sdk)
            if found:
                return found
    # Where the GitHub ubuntu runner keeps the Android SDK.
    found = newest_build_tools('/usr/local/lib/android/sdk')
    if found:
        return found
    return shutil.which('aapt2')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('apk', help='the built APK to check')
    parser.add_argument('--aapt2', help='the aapt2 to run (default: find it)')
    args = parser.parse_args(argv)

    if not os.path.isfile(args.apk):
        print(f'error: no APK at {args.apk}', file=sys.stderr)
        return 2
    aapt2 = find_aapt2(args.aapt2)
    if not aapt2:
        print('error: no aapt2 found; pass --aapt2 or set ANDROID_HOME',
              file=sys.stderr)
        return 2

    dump = subprocess.run([aapt2, 'dump', 'resources', args.apk],
                          capture_output=True, text=True, errors='replace')
    if dump.returncode != 0:
        print(f'error: aapt2 could not read {args.apk}:', file=sys.stderr)
        print(dump.stderr.strip() or dump.stdout.strip(), file=sys.stderr)
        return 2

    present: set[tuple[str, str]] = set()
    for line in dump.stdout.splitlines():
        match = ENTRY.match(line)
        if match:
            present.add((match.group(1), match.group(2)))

    missing = []
    for resource_type, name, why in NEEDED:
        if (resource_type, name) in present:
            print(f'ok      {resource_type}/{name}')
        else:
            missing.append(f'{resource_type}/{name}')
            print(f'MISSING {resource_type}/{name} - {why}')

    if missing:
        print(f'\n{len(missing)} resource(s) looked up by name are missing from '
              f'{args.apk}:')
        for name in missing:
            print(f'  {name}')
        print('Add them to app/android/app/src/main/res/raw/keep.xml '
              '(tools:keep).')
        return 1

    print(f'\nAll {len(NEEDED)} resources looked up by name are in {args.apk}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
