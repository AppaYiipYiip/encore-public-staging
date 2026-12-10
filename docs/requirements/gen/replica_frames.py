"""The replica frames of the pilot (D-87): the playlist page (S-17) and Now playing (S-31) of build 183, rebuilt from their Dart code.

Each function returns one frame's HTML for one phone (dev: design_common.device_of / DEVICE_API36). Every size is the one the widget code
writes (cited in data-src as file:line, read on 10 Dec 2026), or Flutter's own default where the code leaves it out (design-assets/kit.json
records those, read from the SDK the app builds with). Nothing is placed at a capture's coordinates: gen/replica_check.py measures the frames
and compares them with the captures and their dumps.

Not named design_*.py: build.py runs every design_*.py as a page; this is a library of design_pilot.py.
"""
import colorsys

import design_common as dc
from design_common import SP, RAD, icon, icon_button, text, tok, tappable, _px

NP = "app/lib/features/player/now_playing_screen.dart"
DS = "app/lib/features/detail/detail_screens.dart"
HH = "app/lib/features/detail/hero_header.dart"
WG = "app/lib/features/common/widgets.dart"
MP = "app/lib/features/player/mini_player.dart"
SH = "app/lib/app/shell.dart"
SC = "app/lib/features/player/scrubber.dart"
OR = "app/lib/features/player/output_row.dart"
DB = "app/lib/features/common/download_button.dart"
CA = "app/lib/features/common/cover_art.dart"
PF = "app/lib/features/detail/playlist_find.dart"
ML = "app/lib/domain/mosaic_layout.dart"
AO = "app/lib/app/audio_output.dart"
MIN_TAP = dc.KIT["constants"]["values"]["kMinInteractiveDimension"]
TOOLBAR = dc.KIT["constants"]["values"]["kToolbarHeight"]

# The colour the app takes from a cover at run time (artwork_color.dart: the palette's swatch, then backdropFor) depends on the picture, so the
# swatch's hue and saturation are read off a capture, once per cover, and the app's own rule (backdropFor) is applied to them here.
#   Slow Light: the Now playing backdrop at the top of S-31--emu-now-playing is rgb(38 114 92) = hsl(162 50% 30%); the mini player of
#               S-17--emu-playlist-empty rgb(31 92 73) = hsl(161 50% 24%): the same swatch at the two caps.
#   Low Tide:   the header of design-captures/S-17/long-top starts rgb(83 45 108) = hsl(276 41% 30%).
SWATCH = {"Slow Light": (162.0, 0.50), "Low Tide": (276.0, 0.41)}


def backdrop(album, max_lightness=0.30):
    """artwork_color.dart:12-17: the swatch's hue, saturation at most 0.65, lightness held between 0.10 and max_lightness."""
    h, s = SWATCH[album]
    r, g, b = colorsys.hls_to_rgb(h / 360, max_lightness, min(s, 0.65))
    return f"rgb({round(r * 255)} {round(g * 255)} {round(b * 255)})"


def gap(h=None, w=None):
    return f'<div style="flex:none;{f"height:{_px(h)};" if h is not None else ""}{f"width:{_px(w)};" if w is not None else ""}"></div>'


# ------------------------------------------------------------------ Now playing (S-31)
def now_playing(fid, dev, song, artist, album, position, duration, fraction, playing, liked, has_next, clock, artist_tap_48=False, tap=None):
    """now_playing_screen.dart:78-215, upright (the phone is narrower than 560): a column with 24 dp sides; on this phone the content is
    taller than the room (cover 363 dp + controls), so the page scrolls and the spacers are 0: the lyrics card peeks under the bottom row.
    artist_tap_48: the target's change (the artist's tap target 48 dp tall)."""
    tap = tap or {}
    inner_w = dev["w"] - 2 * SP["xl"]
    top_bar = (f'<div class="row" style="height:{_px(MIN_TAP)}">'
               + icon_button("keyboard_arrow_down_rounded", "Close player", f"{NP}:237-241", size=32, tap=tap.get("close"))
               + '<div class="col fx" style="align-items:center">'
               + text("PLAYING FROM", "labelSmall", f"{NP}:245-247", colour="onBgMuted")
               + text(album, "titleSmall", f"{NP}:248-253", extra="max-width:100%")
               + "</div>"
               + icon_button("more_horiz_rounded", "More options", f"{NP}:257-270", tap=tap.get("more"))
               + "</div>")
    cover = dc.rig_cover(album, inner_w, RAD["hero"], src=f"{NP}:296-306")
    if artist_tap_48:
        artist_el = (f'<div class="row" data-node="{artist}" data-src="(the change: a 48 dp tap target)" style="height:{_px(MIN_TAP)};align-self:stretch">'
                     + text(artist, "bodyLarge", f"{NP}:385-391", colour="onBgMuted", weight=400, node=False) + "</div>")
    else:
        # an InkWell round the text (now_playing_screen.dart:360-391): the tap target is the text's own 22 dp line
        artist_el = ('<div class="row" style="align-self:flex-start">'
                     + text(artist, "bodyLarge", f"{NP}:385-391", colour="onBgMuted", weight=400) + "</div>")
    title_row = ('<div class="row">'
                 + '<div class="col fx">' + text(song, "headlineSmall", f"{NP}:345-350") + artist_el + "</div>"
                 + icon_button("favorite_rounded" if liked else "favorite_border_rounded", "Remove from Liked Songs" if liked else "Add to Liked Songs",
                               f"{NP}:396-417", size=28, colour="accent" if liked else "onBg")
                 + "</div>")
    # Scrubber (scrubber.dart): the Slider is 32 dp tall (its overlay, radius 16, is the tallest part, theme.dart:96), the track runs 16 dp in
    # from each end (half the overlay), 4 dp thick; the thumb has radius 6. Under it the two times, 16 dp in from the sides.
    track_w = inner_w - 32
    thumb_x = 16 + track_w * fraction
    slider = (f'<div data-node="Seek" data-src="{SC}:38-60" style="position:relative;height:32px">'
              f'<div data-part="track" style="position:absolute;left:16px;right:16px;top:14px;height:4px;border-radius:2px;background:{tok("onBgFaint", 0.35)}"></div>'
              f'<div style="position:absolute;left:16px;width:{_px(thumb_x - 16)};top:14px;height:4px;border-radius:2px;background:{tok("onBg")}"></div>'
              f'<div data-part="thumb" style="position:absolute;left:{_px(thumb_x - 6)};top:10px;width:12px;height:12px;border-radius:6px;background:{tok("onBg")}"></div>'
              "</div>")
    times = (f'<div class="row" style="justify-content:space-between;padding:0 {_px(SP["lg"])}">'
             + text(position, "bodySmall", f"{SC}:66-68", one_line=False) + text(duration, "bodySmall", f"{SC}:66-68", one_line=False) + "</div>")
    play = (f'<div data-node="{"Pause" if playing else "Play"}" data-src="{NP}:460-489" style="width:72px;height:72px;border-radius:36px;background:{tok("onBg")};'
            f'display:flex;align-items:center;justify-content:center;flex:none">' + icon("pause_rounded" if playing else "play_arrow_rounded", 46, "bg") + "</div>")
    transport = ('<div class="row" style="justify-content:space-between">'
                 + icon_button("shuffle_rounded", "Shuffle off", f"{NP}:438-444", size=26)
                 + icon_button("skip_previous_rounded", "Previous", f"{NP}:445-451", size=44)
                 + play
                 + icon_button("skip_next_rounded", "Next", f"{NP}:490-495", size=44, disabled=not has_next)
                 + icon_button("repeat_rounded", "Repeat off", f"{NP}:496-506", size=26)
                 + "</div>")
    chip = (f'<div class="row" data-node="Sound plays on This phone. Choose where to play" data-src="{OR}:28-58 and {AO}:19" '
            f'style="min-height:48px;padding:0 {_px(SP["xs"])};border-radius:{_px(RAD["card"])}">'
            + icon("speaker_phone_outlined", 20, "accent") + gap(w=SP["sm"])
            + text("This phone", "labelLarge", f"{OR}:46-52 and {AO}:19", colour="accent", node=False) + "</div>")
    bottom = ('<div class="row">' + f'<div class="fx row">{tappable(chip, tap.get("devices"))}</div>'
              + icon_button("ios_share_rounded", "Share", f"{NP}:526-530", tap=tap.get("share"))
              + icon_button("queue_music_rounded", "Queue", f"{NP}:531-535", tap=tap.get("queue")) + "</div>")
    lyrics = (f'<div data-node="Lyrics" data-part="lyrics-card" data-src="{NP}:622-690" style="flex:none;height:188px;border-radius:{_px(RAD["card"])};'
              f'background:{tok("onBg", 0.10)};padding:{_px(SP["lg"])};overflow:hidden">'
              f'<div class="row" style="height:28px">' + text("Lyrics", "titleSmall", f"{NP}:644-649", node=False) + "</div>" + gap(SP["sm"])
              + text("No lyrics for this song", "titleMedium", f"{NP}:616-619", colour="onBgMuted", one_line=False, node=False) + "</div>")
    column = (top_bar + gap(SP["xl"]) + cover + gap(SP["xl"]) + title_row + gap(SP["sm"]) + slider + times + gap(SP["xs"]) + transport
              + gap(SP["md"]) + bottom + gap(SP["lg"]) + lyrics + gap(SP["xl"]))
    body = (f'<div data-scroll="SafeArea and the page’s scroll view" style="position:absolute;left:0;right:0;top:{_px(dev["top"])};bottom:{_px(dev["bottom"])};overflow:hidden">'
            f'<div class="col" style="padding:0 {_px(SP["xl"])}">{column}</div></div>')
    bg = f"linear-gradient(to bottom, {backdrop(album)} 0%, {tok('bg')} 85%)"
    return dc.frame(fid, body, background=bg, clock=clock, device=dev)


# ------------------------------------------------------------------ the bottom of a tab: mini player and navigation bar (shell.dart)
def mini_player(song, artist, album, playing=False, fraction=0.0, tap=None):
    """mini_player.dart:39-162: 8 dp in from the sides and 6 dp above the bar, 56 dp tall, then a 2 dp progress line; a dark tint of the cover
    (lightness at most 0.24) in every theme, with the dark theme's words."""
    row = (f'<div class="row" style="height:56px">' + gap(w=SP["sm"]) + dc.rig_cover(album, 40, src=f"{MP}:80-89") + gap(w=SP["md"])
           + '<div class="col fx" style="justify-content:center">'
           + text(song, "titleSmall", f"{MP}:93-99", node=False) + text(artist, "bodySmall", f"{MP}:100-107", node=False) + "</div>"
           + f'<div class="ib" data-node="{"Pause" if playing else "Play"}" data-src="{WG}:350-400" style="width:48px;height:48px">'
           + icon("pause_rounded" if playing else "play_arrow_rounded", 48 * 0.6, "onBg") + "</div></div>")
    pct = f' data-node="{round(fraction * 100)}"' if fraction > 0 else ""
    line = (f'<div data-part="mini-progress"{pct} style="height:2px;background:rgb(255 255 255 / .15)">'
            f'<div style="height:2px;width:{fraction * 100:.1f}%;background:{tok("onBg")}"></div></div>')
    el = (f'<div data-node="Now playing: {song}, {artist}. Open player" data-src="{MP}:57-62" data-part="mini-player" '
          f'style="margin:0 8px 6px;border-radius:{_px(RAD["card"])};overflow:hidden;background:{backdrop(album, 0.24)}">{row}{line}</div>')
    return tappable(el, tap)


def nav_bar(selected, dev, taps=None):
    """shell.dart:18-34 and theme.dart:57-77: Material 3's NavigationBar, 64 dp, the theme's colours and no pill. Each destination: the icon in
    a 64 x 32 box, the label 4 dp under it, the two centred together (navigation_bar.dart's layout)."""
    taps = taps or {}
    dests = [("Home", "home_outlined", "home_rounded"), ("Search", "search_rounded", "search_rounded"),
             ("Your Library", "library_music_outlined", "library_music_rounded")]
    cells = []
    for i, (label, off, on) in enumerate(dests):
        sel = i == selected
        colour = "onBg" if sel else "onBgFaint"
        cell = (f'<div class="col fx" data-node="{label}" data-src="{SH}:18-34" style="align-items:center;justify-content:center;height:64px">'
                f'<div class="row" style="width:64px;height:32px;justify-content:center">{icon(on if sel else off, 26, colour)}</div>'
                + text(label, "labelSmall", f"{SH}:18-34", colour=colour, weight=700 if sel else 500, node=False, extra="margin-top:4px")
                + "</div>")
        cells.append(tappable(cell, taps.get(label)))
    gesture = 0 if dev.get("buttons") else dev["bottom"]   # under gesture navigation the bar pads itself above the handle
    return (f'<div class="row" data-part="navigation-bar" style="height:{_px(64 + gesture)};align-items:flex-start;'
            f'background:{tok("bg", 0.96)}">' + "".join(cells) + "</div>")


# ------------------------------------------------------------------ covers
def mosaic(albums, side, radius, whole_covers=False):
    """CoverMosaic (cover_art.dart:282-322) on MosaicLayout.compute (mosaic_layout.dart:20-75): the tiles of the unit square, hero first; each tile
    is the album's own cover, cropped to the tile (BoxFit.cover). whole_covers is the S-17 target (a change, not the app): four square tiles
    when there are four covers or more, else the first cover whole, so no cover is cropped to a strip."""
    if whole_covers:
        albums = list(albums[:4]) if len(albums) >= 4 else list(albums[:1])
        tiles = [(0, 0, .5, .5), (.5, 0, .5, .5), (0, .5, .5, .5), (.5, .5, .5, .5)] if len(albums) == 4 else [(0, 0, 1, 1)]
    else:
        tiles = layout(len(albums))
    out = []
    for (l, t, w, h), album in zip(tiles, albums):
        s = max(w, h) * side
        out.append(f'<div style="position:absolute;left:{_px(l * side)};top:{_px(t * side)};width:{_px(w * side)};height:{_px(h * side)};overflow:hidden;'
                   f'display:flex;align-items:center;justify-content:center">{dc.rig_cover(album, s, part=None)}</div>')
    return (f'<div data-part="cover" data-src="{CA}:282-322" style="position:relative;width:{_px(side)};height:{_px(side)};border-radius:{_px(radius)};'
            f'overflow:hidden;background:{tok("surfaceHigh")}">' + "".join(out) + "</div>")


def layout(count):
    """MosaicLayout.compute, line for line (mosaic_layout.dart:20-75)."""
    phi = 1.6180339887498949
    major = 1 / phi
    n = max(1, min(count, 9))
    if n == 1:
        return [(0, 0, 1, 1)]
    if n == 2:
        return [(0, 0, .5, 1), (.5, 0, .5, 1)]
    if n == 3:
        return [(0, 0, major, 1), (major, 0, 1 - major, .5), (major, .5, 1 - major, .5)]
    if n == 4:
        return [(0, 0, .5, .5), (.5, 0, .5, .5), (0, .5, .5, .5), (.5, .5, .5, .5)]
    tiles = [(0, 0, 1, 1)]
    while len(tiles) < n:
        index = 0
        for i in range(1, len(tiles)):
            if tiles[i][2] * tiles[i][3] > tiles[index][2] * tiles[index][3] + 1e-12:
                index = i
        l, t, w, h = tiles.pop(index)
        if w >= h:
            cut = w * major
            tiles[index:index] = [(l, t, cut, h), (l + cut, t, w - cut, h)]
        else:
            cut = h * major
            tiles[index:index] = [(l, t, w, cut), (l, t + cut, w, h - cut)]
    order = sorted(range(len(tiles)), key=lambda i: (-tiles[i][2] * tiles[i][3], i))
    return [tiles[i] for i in order]


# ------------------------------------------------------------------ the playlist page (S-17)
def track_row(song, artist, album, downloaded, tap=None):
    """TrackTile (widgets.dart:225-347) with showAlbum: at least 56 dp, 4 dp top and bottom, 16 dp sides; the 48 dp cover (Radii.art), 12 dp,
    the title and "artist • album" (a tick first when downloaded), the three dots. The row is one node: "title, artist"."""
    sub = (icon("arrow_circle_down_rounded", 14, "accent") + gap(w=4) if downloaded else "")
    el = (f'<div class="row" data-row="1" data-node="{song}, {artist}" data-src="{WG}:320-326" style="min-height:56px;padding:{_px(SP["xs"])} {_px(SP["gutter"])}">'
          + dc.rig_cover(album, 48, RAD["art"], src=f"{WG}:246-257") + gap(w=SP["md"])
          + '<div class="col fx" style="justify-content:center">'
          + text(song, "bodyLarge", f"{WG}:281-289", node=False)
          + '<div class="row">' + sub + text(f"{artist} • {album}", "bodyMedium", f"{WG}:241-244", node=False) + "</div></div>"
          + icon_button("more_vert_rounded", None, f"{WG}:176-183", colour="onBgMuted") + "</div>")
    return tappable(el, tap)


def playlist(fid, dev, name, owner, state, clock, songs=(), albums_for_mosaic=(), count=None, minutes=None, playing=None, tap=None,
             whole_covers=False):
    """detail_screens.dart:391-514 in CollectionScaffold (hero_header.dart). state: 'empty' (no songs; the person may edit it), 'loaded'
    (songs: rows, the mosaic, the album colour, Find in playlist), 'loading' (songs not on the phone yet: today a spinner,
    detail_screens.dart:498-501) or 'skeleton' (the target of REQ-PLY-08). songs: (title, artist, album, downloaded) of the first rows."""
    tap = tap or {}
    W = dev["w"]
    cover = min(W * 0.62, 260.0)
    max_extent = dev["top"] + TOOLBAR + cover + SP["md"]
    first_album = songs[0][2] if songs and state == "loaded" else None
    top = backdrop(first_album) if first_album else tok("surfaceHigh")      # hero_header.dart:57
    mid = f"color-mix(in srgb, {top} 45%, {tok('bg')} 55%)"                  # Color.lerp(top, bg, 0.55), hero_header.dart:58
    art = mosaic(albums_for_mosaic, cover, RAD["hero"], whole_covers) if albums_for_mosaic else dc.gradient_fallback(name, cover, RAD["hero"])
    header = (f'<div data-part="header" style="position:relative;height:{_px(max_extent)};background:linear-gradient(to bottom,{top},{mid})">'
              f'<div class="row" style="position:absolute;left:0;right:0;top:{_px(dev["top"])};height:{_px(TOOLBAR)}">'
              + icon_button("arrow_back", "Back", f"{HH}:212 (BackButton: its words are Flutter's)", tap=tap.get("back")) + "</div>"
              f'<div style="position:absolute;left:0;right:0;top:{_px(dev["top"] + TOOLBAR)};height:{_px(cover)};display:flex;justify-content:center">'
              f'<div style="border-radius:{_px(RAD["hero"])};box-shadow:0 8px 24px rgb(0 0 0 / .35)">' + art + "</div></div></div>")
    n = count if count is not None else len(songs)
    meta = " • ".join(x for x in [owner, f"{n} song" + ("" if n == 1 else "s"), f"{minutes} min" if minutes else ""] if x)
    find = ""
    if state == "loaded":
        find = (tappable(f'<div class="row" data-node="Find in playlist" data-src="{PF}:12 and {PF}:40-74" style="min-height:48px;padding:{_px(SP["xs"])} {_px(SP["md"])};'
                         f'border-radius:{_px(RAD["card"])};background:{tok("onBg", 0.10)}">' + icon("search_rounded", 24, "onBgMuted") + gap(w=SP["sm"])
                         + text("Find in playlist", "bodyLarge", f"{PF}:12", colour="onBgMuted", weight=600, node=False) + "</div>", tap.get("find"))
                + gap(SP["sm"]))
    has = state == "loaded"
    download = (f'<div class="ib" data-node="Download {name}" data-src="{DB}:116 and {DB}:163-195" style="width:48px;height:48px">'
                f'<div style="width:34px;height:34px;border-radius:17px;border:1.6px solid {tok("onBgMuted")};display:flex;align-items:center;justify-content:center">'
                + icon("arrow_downward_rounded", 34 * 0.6, "onBgMuted") + "</div></div>")
    play = (f'<div data-node="Play" data-src="{WG}:350-400" data-enabled="{"true" if has else "false"}" style="width:56px;height:56px;border-radius:28px;'
            f'background:{tok("accent")};{"" if has else "opacity:.38;"}display:flex;align-items:center;justify-content:center;flex:none">'
            + icon("play_arrow_rounded", 56 * 0.6, "onAccent") + "</div>")
    actions = ('<div class="row">' + download
               + icon_button("more_vert_rounded", "More options", f"{DS}:83-97", colour="onBgMuted", tap=tap.get("more"))
               + '<div class="fx"></div>'
               + icon_button("shuffle_rounded", "Shuffle", f"{WG}:429-435", size=28, colour="onBgMuted", disabled=not has) + gap(w=SP["sm"])
               + tappable(play, tap.get("play") if has else None) + "</div>")
    title_block = (f'<div data-part="title-block" style="background:linear-gradient(to bottom,{mid},{tok("bg")});'
                   f'padding:{_px(SP["md"])} {_px(SP["gutter"])}">'
                   + text(name, "headlineMedium", f"{HH}:92", one_line=False) + gap(SP["xs"])
                   + text(meta, "bodyMedium", f"{DS}:444-451", one_line=False) + gap(SP["md"]) + find + actions + "</div>")
    if state == "empty":
        body = (f'<div class="col" style="align-items:center;padding:{_px(SP["xxl"])}">'
                + icon("queue_music_rounded", 48, "onBgFaint", part="empty-icon") + gap(SP["lg"])
                + text(f'Add songs to "{name}"', "titleLarge", f"{DS}:470-472", align="center", one_line=False) + gap(SP["sm"])
                + text('Use the three-dot menu on a song or an album and choose "Add to playlist".', "bodyMedium", f"{DS}:473-476",
                       align="center", one_line=False) + gap(SP["xl"])
                # FilledButton: 40 dp tall, 24 dp sides, the accent, padded to a 48 dp tap target (Material 3's defaults)
                + tappable(f'<div data-node="Find songs" data-src="{DS}:477-478" style="height:48px;display:flex;align-items:center">'
                           f'<div style="height:40px;padding:0 24px;border-radius:20px;background:{tok("accent")};display:flex;align-items:center">'
                           + text("Find songs", "labelLarge", f"{DS}:477", colour="onAccent", node=False) + "</div></div>", tap.get("search"))
                + "</div>")
    elif state == "loaded":
        body = "".join(track_row(*s, tap=tap.get("row")) for s in songs)
    elif state == "loading":
        # Padding(Space.xl) round a centred CircularProgressIndicator: 36 dp, the accent (progressIndicatorTheme), stroke 4
        body = (f'<div style="padding:{_px(SP["xl"])};display:flex;justify-content:center">'
                f'<div data-part="spinner" data-src="{DS}:498-501" style="width:36px;height:36px;border-radius:18px;'
                f'border:4px solid {tok("accent")};border-right-color:transparent;transform:rotate(45deg)"></div></div>')
    else:
        # REQ-PLY-08: rows of the real row height (TrackTile: 56 dp, 48 dp cover, 4 dp top and bottom, 16 dp sides), no words, no buttons
        body = '<div data-part="placeholder-rows">' + "".join(
            f'<div class="row" style="height:56px;padding:{_px(SP["xs"])} {_px(SP["gutter"])}">'
            f'<div style="width:48px;height:48px;border-radius:{_px(RAD["art"])};background:{tok("surfaceHigh")}"></div>' + gap(w=SP["md"])
            + f'<div class="col fx" style="gap:8px"><div style="height:12px;width:{58 - 7 * (i % 3)}%;border-radius:6px;background:{tok("surfaceHigh")}"></div>'
            f'<div style="height:10px;width:{36 + 5 * (i % 2)}%;border-radius:5px;background:{tok("surface")}"></div></div></div>'
            for i in range(min(n, 8))) + "</div>"
    gesture = 0 if dev.get("buttons") else dev["bottom"]
    bar_h = (6 + 56 + 2 if playing else 0) + 64 + gesture
    page = (f'<div data-scroll="the page’s scroll view, above the bottom bar" style="position:absolute;left:0;right:0;top:0;bottom:{_px(bar_h + (dev["bottom"] if dev.get("buttons") else 0))};overflow:hidden">'
            f'{header}{title_block}{body}</div>')
    bar = (f'<div style="position:absolute;left:0;right:0;bottom:{_px(dev["bottom"] if dev.get("buttons") else 0)}">'
           + (mini_player(*playing, tap=tap.get("mini")) if playing else "") + nav_bar(2, dev, tap.get("nav")) + "</div>")
    return dc.frame(fid, page + bar, background=tok("bg"), clock=clock, device=dev)
