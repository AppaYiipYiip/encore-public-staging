"""The files the design replicas need (D-87): the app's own font and the icons it uses. Run by hand when the app's icons change:

    python kit_assets.py        (from gen/; needs fontTools, which the build does not)

Writes docs/requirements/design-assets/:
  fonts/Figtree-*.ttf and OFL.txt       copied from app/assets/fonts (the app's bundled font, SIL Open Font License)
  fonts/MaterialIcons-subset.otf        Flutter's Material icon font cut down to the icons app/lib uses (Apache-2.0, LICENSE-MaterialIcons.txt)
  kit.json                              {"icons": {"name": codepoint}} for every Icons.<name> in app/lib and the hash of that list, and the
                                        Flutter values the app leaves at their default (Material 3 letter spacing of each text style,
                                        kToolbarHeight, kMinInteractiveDimension), with the SDK file each was read from

The build (design_common.py) reads kit.json only, and fails when an icon of app/lib is missing from it: run this again then.
Not named design_*.py on purpose, so build.py's glob does not run it.
"""
import hashlib
import json
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
APP_LIB = os.path.join(ROOT, "app", "lib")
APP_FONTS = os.path.join(ROOT, "app", "assets", "fonts")
OUT = os.path.join(os.path.dirname(HERE), "design-assets")
MATERIAL = r"C:\dev\flutter\bin\cache\artifacts\material_fonts"
SDK_SRC = r"C:\dev\flutter\packages\flutter\lib\src"
ICONS_DART = os.path.join(SDK_SRC, "material", "icons.dart")
FLUTTER_VERSION = r"C:\dev\flutter\bin\cache\flutter.version.json"
# icons the replicas draw that the app gets from Android or from Flutter's own widgets, not from an Icons.<name> in app/lib
EXTRA = ["signal_cellular_4_bar", "wifi", "battery_full", "arrow_back", "more_vert", "check", "close", "drag_handle"]


def icons_in_app():
    names = set()
    for dirpath, _, files in os.walk(APP_LIB):
        for f in files:
            if f.endswith(".dart"):
                s = open(os.path.join(dirpath, f), encoding="utf-8", errors="replace").read()
                names.update(re.findall(r"\bIcons\.([a-z_0-9]+)\b", s))
    return sorted(names)


def main():
    from fontTools import subset  # only here: the build never needs it
    os.makedirs(os.path.join(OUT, "fonts"), exist_ok=True)
    for f in os.listdir(APP_FONTS):
        if f.endswith(".ttf") or f == "OFL.txt":
            shutil.copyfile(os.path.join(APP_FONTS, f), os.path.join(OUT, "fonts", f))
    # the codepoint of each Icons.<name> as Flutter itself defines it (the codepoints file lacks the plain names)
    src = open(ICONS_DART, encoding="utf-8").read()
    cps = {n: int(cp, 16) for n, cp in re.findall(r"static const IconData (\w+) = IconData\(\s*0x([0-9a-fA-F]+)", src)}
    used = icons_in_app()
    want = sorted(set(used) | set(EXTRA))
    missing = [n for n in want if n not in cps]
    table = {n: f"{cps[n]:x}" for n in want if n in cps}
    opts = subset.Options()
    opts.layout_features = []
    opts.notdef_outline = True
    font = subset.load_font(os.path.join(MATERIAL, "materialicons-regular.otf"), opts)
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=[cps[n] for n in table])
    sub.subset(font)
    subset.save_font(font, os.path.join(OUT, "fonts", "MaterialIcons-subset.otf"), opts)
    shutil.copyfile(os.path.join(MATERIAL, "materialicons_license.txt"), os.path.join(OUT, "fonts", "LICENSE-MaterialIcons.txt"))
    digest = hashlib.sha1("\n".join(used).encode()).hexdigest()[:12]
    # the Flutter values the app leaves at their default, read from the SDK the app is built with
    typo = open(os.path.join(SDK_SRC, "material", "typography.dart"), encoding="utf-8").read()
    eng = typo[typo.index("class _M3Typography"):]
    eng = eng[eng.index("static const TextTheme englishLike"):eng.index("static const TextTheme dense")]
    spacing = {n: float(v) for n, v in re.findall(r"(\w+): TextStyle\(debugLabel: 'englishLike \w+ 2021'[^)]*?letterSpacing: ([-0-9.]+)", eng)}
    consts = open(os.path.join(SDK_SRC, "material", "constants.dart"), encoding="utf-8").read()
    const = {n: float(v) for n, v in re.findall(r"const double (kToolbarHeight|kMinInteractiveDimension) = ([0-9.]+);", consts)}
    version = json.load(open(FLUTTER_VERSION, encoding="utf-8"))["frameworkVersion"]
    assert len(spacing) == 15 and len(const) == 2, (spacing, const)
    with open(os.path.join(OUT, "kit.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"made_from_app_icons": digest, "missing_in_flutter_font": missing, "icons": table, "flutter": version,
                   "m3_letter_spacing": {"from": "packages/flutter/lib/src/material/typography.dart, _M3Typography.englishLike", "values": spacing},
                   "constants": {"from": "packages/flutter/lib/src/material/constants.dart", "values": const}},
                  f, indent=1, sort_keys=True)
        f.write("\n")
    size = sum(os.path.getsize(os.path.join(OUT, "fonts", x)) for x in os.listdir(os.path.join(OUT, "fonts")))
    print(f"{len(table)} icons ({len(missing)} not in the font: {missing}); fonts {size // 1024} KB")


if __name__ == "__main__":
    main()
