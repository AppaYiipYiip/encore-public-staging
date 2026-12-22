import re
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
#   Paper Boats:    the mini player of design-captures/S-17/cannot-play-tapped-1s is rgb(101 34 22) = hsl(9 64% 24%).
#   Salt and Cedar: the mini player of design-captures/S-17/cannot-play-skipped-on-15s is rgb(97 71 25) = hsl(38 59% 24%).
# The walker's own album on the rig, Twinkle Twinkle Little Star (Super Simple Songs; rig/make_lyrics_song.py takes its names on the command
# line): its cover is make_music.py's first colour with its initials: design-captures/S-18/loaded-one-song.png reads rgb(41 120 99) at
# (100, 100), Slow Light's rgb(40 120 100) within the picture's rounding; its header starts rgb(38 113 91) = hsl(162 50% 30%), Slow Light's swatch.
dc.RIG["covers"].setdefault("Twinkle Twinkle Little Star", dc.RIG["covers"]["Slow Light"])
SWATCH = {"Twinkle Twinkle Little Star": (162.0, 0.50), "Slow Light": (162.0, 0.50), "Low Tide": (276.0, 0.41), "Paper Boats": (9.1, 0.64), "Salt and Cedar": (38.3, 0.59)}


def backdrop(album, max_lightness=0.30):
    """artwork_color.dart:12-17: the swatch's hue, saturation at most 0.65, lightness held between 0.10 and max_lightness."""
    h, s = SWATCH[album]
    r, g, b = colorsys.hls_to_rgb(h / 360, max_lightness, min(s, 0.65))
    return f"rgb({round(r * 255)} {round(g * 255)} {round(b * 255)})"


def gap(h=None, w=None):
    return f'<div style="flex:none;{f"height:{_px(h)};" if h is not None else ""}{f"width:{_px(w)};" if w is not None else ""}"></div>'


# ------------------------------------------------------------------ Now playing (S-31)
CB = "app/lib/features/common/connection_banner.dart"
OFFLINE_STRIP = "You're offline. Downloaded music still plays."


def connection_strip(words=OFFLINE_STRIP, src=f"{CB}:42-43"):
    """ConnectionBanner's strip (connection_banner.dart:64-91): surfaceHigh, 16 dp sides and 8 above and below, a cloud in the warning colour
    (18 dp), 12 dp, the words (bodySmall), and a compact Dismiss button (40 dp). It is a live region: the phone's tree reports its node over
    the whole window, so the replica's node does too (data-node on an element as large as the window, drawn transparent)."""
    return (f'<div class="row" style="background:{tok("surfaceHigh")};padding:{_px(SP["sm"])} {_px(SP["gutter"])}">'
            + icon("cloud_off_rounded", 18, "warning") + gap(w=SP["md"])
            + f'<div class="fx">{text(words, "bodySmall", src, node=False, one_line=False)}</div>'
            + icon_button("close_rounded", "Dismiss", f"{CB}:79-86", size=18, colour="onBgMuted", extra="width:40px;height:40px")
            + "</div>")


def lyrics_card(lines=None, synced=True, loading=False):
    """_LyricsPreview (now_playing_screen.dart:574-692): 188 dp, onBg at 0.10, card corners, 16 dp padding; a 28 dp title row (“Lyrics”, or
    “Lyrics (not synced)”; with lyrics, Share these lyrics and the open-in-full sign), 8 dp, then up to four lines (titleMedium w800, 4 dp
    apart; a synced song's current line in onBg, the rest at 0.65), or “Looking for lyrics...” / “No lyrics for this song” (onBgMuted)."""
    has = bool(lines)
    label = "Lyrics preview. Open full screen lyrics" if has else "Lyrics"
    title = "Lyrics (not synced)" if has and not synced else "Lyrics"
    head = (f'<div class="row" style="height:28px"><div class="fx">' + text(title, "titleSmall", f"{NP}:644-649", node=False) + "</div>"
            + ((f'<div data-node="Share these lyrics" data-src="{NP}:673-687" style="padding:4px;display:flex">'
                + icon("ios_share_rounded", 18, "onBgMuted") + "</div>" + gap(w=SP["xs"]) + icon("open_in_full_rounded", 18, "onBgMuted"))
               if has else "") + "</div>")
    if has:
        body = "".join(f'<div style="padding-bottom:4px">'
                       + text(ln, "titleMedium", "(the song's lyrics file)", weight=800, one_line=False,
                              colour="onBg" if (i == 0 and synced) else tok("onBg", 0.65)) + "</div>" for i, ln in enumerate(lines[:4]))
    else:
        body = text("Looking for lyrics..." if loading else "No lyrics for this song", "titleMedium", f"{NP}:638", colour="onBgMuted",
                    one_line=False)
    return (f'<div data-node="{label}" data-part="lyrics-card" data-src="{NP}:643-645" style="flex:none;height:188px;box-sizing:border-box;'
            f'border-radius:{_px(RAD["card"])};background:{tok("onBg", 0.10)};padding:{_px(SP["lg"])};overflow:hidden">'
            + head + gap(SP["sm"]) + body + "</div>")


def _fmt_pct(f):
    return f"{round(f * 100)}%"


def now_playing(fid, dev, song, artist, album, position, duration, fraction, playing, liked, has_next, clock, artist_tap_48=False, tap=None,
                source="Road trip", repeat="off", shuffle=False, lyrics=None, synced=True, lyrics_loading=False, strip=None, waiting=False,
                loading=False, scroll=0.0, snack=None, elsewhere=None, on_dots=False, overlay=""):
    """now_playing_screen.dart:78-215, upright (the phone is narrower than 560): SafeArea, the connection strip, then a scrolling column with
    24 dp sides. On the walker's phone the content is taller than the room (the cover is the column's width), so the page scrolls and the
    spacers are 0: the Lyrics card peeks under the bottom row. repeat: off, all, one. lyrics: the lines the card shows (None: none).
    strip: the connection strip's words. waiting: the scrubber dashed in the warning colour (scrubber.dart:42-48, the server away and
    nothing playing). loading: the spinner in place of Play. scroll: dp the page is swiped up. snack: (words, src).
    artist_tap_48: the target's change (the artist's tap target 48 dp tall)."""
    tap = tap or {}
    inner_w = dev["w"] - 2 * SP["xl"]
    top_bar = (f'<div class="row" style="height:{_px(MIN_TAP)}">'
               + icon_button("keyboard_arrow_down_rounded", "Close player", f"{NP}:252-256", size=32, tap=tap.get("close"))
               + '<div class="col fx" style="align-items:center">'
               + text("PLAYING FROM", "labelSmall", f"{NP}:260-262", colour="onBgMuted")
               + text(source, "titleSmall", f"{NP}:248-253 and the queue's source", extra="max-width:100%")
               + "</div>"
               + icon_button("more_horiz_rounded", "More options", f"{NP}:257-273", tap=tap.get("more"))
               + "</div>")
    cover = dc.rig_cover(album, inner_w, RAD["hero"], src=f"{NP}:295-307")
    if artist_tap_48:
        artist_el = (f'<div class="row" data-node="{artist}" data-src="(the change: a 48 dp tap target)" style="height:{_px(MIN_TAP)};align-self:stretch">'
                     + text(artist, "bodyLarge", f"{NP}:385-391", colour="onBgMuted", weight=400, node=False) + "</div>")
    else:
        # an InkWell round the text (now_playing_screen.dart:362-392): the tap target is the text's own 22 dp line
        artist_el = ('<div class="row" style="align-self:flex-start">'
                     + text(artist, "bodyLarge", f"{NP}:385-391", colour="onBgMuted", weight=400) + "</div>")
    title_row = ('<div class="row">'
                 + '<div class="col fx" style="min-width:0">' + '<div class="row" style="align-self:flex-start;max-width:100%">'
                 + text(song, "headlineSmall", f"{NP}:345-350") + "</div>" + artist_el + "</div>"
                 + icon_button("favorite_rounded" if liked else "favorite_border_rounded", "Remove from Liked Songs" if liked else "Add to Liked Songs",
                               f"{NP}:396-417", size=28, colour="accent" if liked else "onBg")
                 + "</div>")
    # Scrubber (scrubber.dart:33-72): the Slider is 32 dp tall, its track runs 16 dp in from each end, 4 dp thick; the thumb has radius 6
    # (waiting: a hollow ring of radius 7 in the warning colour and a dashed track, scrubber.dart:42-48 and 75-161). Semantics: “<at> of
    # <length>, Seek”, and the Slider's own value node, 48 dp square on the thumb (“17%”). Under it the two times, 16 dp in from the sides.
    track_w = inner_w - 32
    thumb_x = 16 + track_w * fraction
    played = tok("warning") if waiting else tok("onBg")
    rest = (f"repeating-linear-gradient(to right,{tok('warning', 0.9)} 0 6px,transparent 6px 11px)" if waiting else tok("onBgFaint", 0.35))
    thumb = (f'<div data-part="thumb" style="position:absolute;left:{_px(thumb_x - 7)};top:9px;width:14px;height:14px;border-radius:7px;'
             f'box-sizing:border-box;border:2.5px solid {played}"></div>' if waiting else
             f'<div data-part="thumb" style="position:absolute;left:{_px(thumb_x - 6)};top:10px;width:12px;height:12px;border-radius:6px;background:{played}"></div>')
    slider = (f'<div data-node="{position} of {duration}, Seek" data-src="{SC}:38-41" style="position:relative;height:32px">'
              f'<div data-part="track" style="position:absolute;left:{_px(thumb_x)};right:16px;top:14px;height:4px;border-radius:2px;background:{rest}"></div>'
              f'<div style="position:absolute;left:16px;width:{_px(thumb_x - 16)};top:14px;height:4px;border-radius:2px;background:{played}"></div>'
              + thumb
              + f'<div data-node="{_fmt_pct(fraction)}" data-src="{SC}:51-58 (the Slider\u2019s own value; its words are Flutter\u2019s)" '
                f'style="position:absolute;left:{_px(thumb_x - 24)};top:-8px;width:48px;height:48px"></div>'
              "</div>")
    times = (f'<div class="row" style="justify-content:space-between;padding:0 {_px(SP["lg"])}">'
             + text(position, "bodySmall", f"{SC}:67", one_line=False) + text(duration, "bodySmall", f"{SC}:68", one_line=False) + "</div>")
    if loading:
        play = (f'<div data-src="{NP}:452-459" style="width:72px;height:72px;box-sizing:border-box;padding:22px;flex:none">'
                f'<div style="width:28px;height:28px;border-radius:14px;box-sizing:border-box;border:3px solid {tok("accent")};border-right-color:transparent"></div></div>')
    else:
        play = (f'<div data-node="{"Pause" if playing else "Play"}" data-src="{NP}:460-489" style="width:72px;height:72px;border-radius:36px;background:{tok("onBg")};'
                f'display:flex;align-items:center;justify-content:center;flex:none">' + icon("pause_rounded" if playing else "play_arrow_rounded", 46, "bg") + "</div>")
    rep = {"off": ("Repeat off", "repeat_rounded", "onBg"), "all": ("Repeat all", "repeat_rounded", "accent"),
           "one": ("Repeat one", "repeat_one_rounded", "accent")}[repeat]
    def dot(on):   # the target's change (the walker's U-04): a 4 dp dot under Shuffle or Repeat when on
        return (f'<span data-part="on-dot" style="position:absolute;left:22px;bottom:6px;width:4px;height:4px;border-radius:2px;'
                f'background:{tok("accent")}"></span>' if on_dots and on else "")
    transport = ('<div class="row" style="justify-content:space-between">'
                 + icon_button("shuffle_rounded", "Shuffle on" if shuffle else "Shuffle off", f"{NP}:453-459", size=26,
                               colour="accent" if shuffle else "onBg", extra="position:relative", inner_extra=dot(shuffle))
                 + icon_button("skip_previous_rounded", "Previous", f"{NP}:460-466", size=44)
                 + play
                 + icon_button("skip_next_rounded", "Next", f"{NP}:505-510", size=44, disabled=not has_next)
                 + icon_button(rep[1], rep[0], f"{NP}:511-521", size=26, colour=rep[2], extra="position:relative",
                               inner_extra=dot(repeat != "off"))
                 + "</div>")
    chip = (f'<div class="row" data-node="Sound plays on This phone. Choose where to play" data-src="{OR}:28-58 and {AO}:19" '
            f'style="min-height:48px;padding:0 {_px(SP["xs"])};border-radius:{_px(RAD["card"])}">'
            + icon("speaker_phone_outlined", 20, "accent") + gap(w=SP["sm"])
            + text("This phone", "labelLarge", f"{OR}:46-52 and {AO}:19", colour="accent", node=False) + "</div>")
    bottom = ('<div class="row">' + f'<div class="fx row">{tappable(chip, tap.get("devices"))}</div>'
              + icon_button("ios_share_rounded", "Share", f"{NP}:526-530", tap=tap.get("share"))
              + icon_button("queue_music_rounded", "Queue", f"{NP}:546-550 and {QW}:20", tap=tap.get("queue")) + "</div>")
    column = (top_bar + gap(SP["xl"]) + cover + gap(SP["xl"]) + title_row + gap(SP["sm"]) + slider + times + gap(SP["xs"]) + transport
              + gap(SP["md"]) + bottom + (elsewhere or "") + gap(SP["lg"]) + lyrics_card(lyrics, synced, lyrics_loading) + gap(SP["xl"]))
    strip_html = connection_strip(strip) if strip else ""
    body = (f'<div style="position:absolute;left:0;right:0;top:{_px(dev["top"])};bottom:{_px(dev["bottom"])};display:flex;flex-direction:column">'
            + strip_html
            + f'<div data-scroll="the page\u2019s scroll view" style="position:relative;flex:1;overflow:hidden">'
              f'<div class="col" style="padding:0 {_px(SP["xl"])};transform:translateY(-{_px(scroll)})">{column}</div></div></div>')
    if strip:   # the live region's node, as large as the window (see connection_strip)
        body += (f'<div data-node="{strip}" data-src="{CB}:42-43 and {CB}:64-66" style="position:absolute;left:0;right:0;top:0;bottom:{_px(dev["bottom"])};'
                 f'pointer-events:none"></div>')
    if snack:
        body += f'<div style="position:absolute;left:0;right:0;bottom:{_px(dev["bottom"])};height:0">{snackbar(*snack)}</div>'
    if overlay:   # a sheet over the player: the page under its barrier leaves the phone's tree
        body = under_modal(body) + overlay
    bg = f"linear-gradient(to bottom, {backdrop(album)} 0%, {tok('bg')} 85%)"
    return dc.frame(fid, body, background=bg, clock=clock, device=dev)


# ------------------------------------------------------------------ the bottom of a tab: mini player and navigation bar (shell.dart)
def mini_player(song, artist, album, playing=False, fraction=0.0, tap=None, loading=False):
    """mini_player.dart:39-162: 8 dp in from the sides and 6 dp above the bar, 56 dp tall, then a 2 dp progress line; a dark tint of the cover
    (lightness at most 0.24) in every theme, with the dark theme's words."""
    row = (f'<div class="row" style="height:56px">' + gap(w=SP["sm"]) + dc.rig_cover(album, 40, src=f"{MP}:80-89") + gap(w=SP["md"])
           + '<div class="col fx" style="justify-content:center">'
           + text(song, "titleSmall", f"{MP}:93-99", node=False) + text(artist, "bodySmall", f"{MP}:100-107", node=False) + "</div>"
           + (f'<div data-part="mini-spinner" data-src="{MP}:113-121" style="padding:14px"><div style="width:20px;height:20px;border-radius:10px;'
              f'box-sizing:border-box;border:2px solid {tok("accent")};border-right-color:transparent;transform:rotate(45deg)"></div></div>' if loading else
              f'<div class="ib" data-node="{"Pause" if playing else "Play"}" data-src="{WG}:350-400" style="width:48px;height:48px">'
              + icon("pause_rounded" if playing else "play_arrow_rounded", 48 * 0.6, "onBg") + "</div>") + "</div>")
    pct = f' data-node="{round(fraction * 100)}"'
    line = (f'<div data-part="mini-progress"{pct} style="height:2px;background:rgb(255 255 255 / .15)">'
            f'<div style="height:2px;width:{fraction * 100:.1f}%;background:{tok("onBg")}"></div></div>')
    el = (f'<div data-node="Now playing: {song}, {artist}. Open player" data-src="{MP}:64-65" data-part="mini-player" '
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
NOT_DOWNLOADED = "Not downloaded"            # playability.dart:58
NOT_AVAILABLE = "Not available on your server"  # playability.dart:62
PB = "app/lib/features/common/playability.dart"


def track_row(song, artist, album, downloaded, tap=None, current=False, available=True, marked=False, failed=None):
    """TrackTile (widgets.dart:189-347) with showAlbum: at least 56 dp, 4 dp top and bottom, 16 dp sides; the 48 dp cover (Radii.art), 12 dp,
    the title (w500; the accent and w700 when it is the current song) and "artist • album" (a tick first when downloaded), the three dots.
    available=False (offline, not on the phone): the whole row at 0.45, "Not downloaded" and a cloud. marked (the server knows it cannot get
    it): the title muted, "Not available on your server", the cover at 0.6. The row is one node: "title, artist[, not downloaded][, …]"."""
    is_marked = available and marked
    label = f"{song}, {artist}" + ("" if available else ", not downloaded") + (f", {NOT_AVAILABLE}" if is_marked else "")
    words = NOT_DOWNLOADED if not available else (NOT_AVAILABLE if is_marked else (failed[0] if failed else f"{artist} • {album}"))
    wsrc = f"{PB}:58" if not available else (f"{PB}:62" if is_marked else (failed[1] if failed else f"{WG}:241-244"))
    sub = (icon("arrow_circle_down_rounded", 14, "accent") + gap(w=4) if downloaded else "")
    cov = dc.rig_cover(album, 48, RAD["art"], src=f"{WG}:246-257")
    if is_marked:
        cov = f'<div style="opacity:.6">{cov}</div>'
    colour = "accent" if current else ("onBgMuted" if is_marked else None)
    el = (f'<div class="row" data-row="1" data-node="{label}" data-src="{WG}:320-326{f" and {PB}:62" if is_marked else ""}" '
          f'style="min-height:56px;padding:{_px(SP["xs"])} {_px(SP["gutter"])};{"" if available else "opacity:.45;"}">'
          + cov + gap(w=SP["md"])
          + '<div class="col fx" style="justify-content:center">'
          + text(song, "bodyLarge", f"{WG}:281-289", node=False, colour=colour, weight=700 if current else None)
          + '<div class="row">' + sub + text(words, "bodyMedium", wsrc, node=False, colour="danger" if failed else None) + "</div></div>"
          + ("" if available else f'<div style="padding-right:{_px(SP["xs"])};display:flex">' + icon("cloud_off_rounded", 18, "onBgFaint") + "</div>")
          + icon_button("more_vert_rounded", None, f"{WG}:176-183", colour="onBgMuted") + "</div>")
    return tappable(el, tap)


def empty_state(icon_name, title, title_src, message=None, message_src=None, action=None, action_src=None, tap=None):
    """EmptyState (widgets.dart:526-567): 32 dp all round, the 48 dp icon in onBgFaint, 16, the title (titleLarge, centred), 8, the message
    (bodyMedium, centred), 24, a FilledButton (40 dp tall, 24 dp sides, padded to a 48 dp tap target: Material 3's defaults)."""
    out = (f'<div class="col" style="align-items:center;padding:{_px(SP["xxl"])}">'
           + icon(icon_name, 48, "onBgFaint", part="empty-icon") + gap(SP["lg"])
           + text(title, "titleLarge", title_src, align="center", one_line=False))
    if message:
        out += gap(SP["sm"]) + text(message, "bodyMedium", message_src, align="center", one_line=False)
    if action:
        out += gap(SP["xl"]) + tappable(
            f'<div data-node="{action}" data-src="{action_src}" style="height:48px;display:flex;align-items:center">'
            f'<div style="height:40px;padding:0 24px;border-radius:20px;background:{tok("accent")};display:flex;align-items:center">'
            + text(action, "labelLarge", action_src, colour="onAccent", node=False) + "</div></div>", tap)
    return out + "</div>"


ES = "app/lib/features/common/encore_sheet.dart"
TH = "app/lib/design/theme.dart"


def sheet(title, title_src, items, bottom, end_gap=None):
    """showEncoreSheet (encore_sheet.dart) on the theme's bottomSheetTheme (theme.dart:98-106): the surface colour, 20 dp top corners, Material 3's
    drag handle (32 x 4 in a 48 dp tap target, its words "Dismiss"), then the menu's title (titleLarge, 16 dp above, 8 below) and ListTiles
    (56 dp, the icon in onBgMuted, 16 dp to the words in bodyLarge), 12 dp under the last. The sheet opens in the shell's own navigator, so it
    ends where the mini player starts (bottom: dp from the frame's foot) and Material's scrim (black at 0.54) covers the rest above it.
    items: (icon, words, src) or (icon, words, src, second line, its src): a two-line ListTile is 72 dp. title None: no title (the Create
    sheet). end_gap: the space under the last tile (the menu's own: 12 dp by default)."""
    def tile(it):
        ic, w, src = it[:3]
        two = len(it) > 3
        words = (text(w, "bodyLarge", src, node=False, one_line=False)
                 + (text(it[3], "bodyMedium", it[4], node=False, colour="onBg", one_line=False) if two else ""))
        return (f'<div class="row" data-node="{w}" data-src="{src}" style="min-height:{72 if two else 56}px;padding:0 {_px(SP["gutter"])}">'
                + icon(ic, 24, "onBgMuted") + gap(w=16) + f'<div class="col fx">{words}</div>' + "</div>")
    rows = "".join(tile(it) for it in items)
    body = (f'<div data-part="sheet" style="background:{tok("surface")};border-radius:{_px(RAD["sheet"])} {_px(RAD["sheet"])} 0 0">'
            f'<div class="row" style="justify-content:center"><div data-node="Dismiss" data-src="{TH}:98-106 (the drag handle: its words are Flutter’s)" '
            f'style="width:48px;height:48px;display:flex;align-items:center;justify-content:center">'
            f'<div style="width:32px;height:4px;border-radius:2px;background:{tok("onBgFaint")}"></div></div></div>'
            + (f'<div class="row" style="padding:{_px(SP["lg"])} {_px(SP["gutter"])} {_px(SP["sm"])}">' + text(title, "titleLarge", title_src) + "</div>"
               if title else "")
            + rows + gap(SP["md"] if end_gap is None else end_gap) + "</div>")
    return (f'<div style="position:absolute;left:0;right:0;top:0;bottom:{_px(bottom)};display:flex;flex-direction:column;z-index:5">'
            f'<div class="fx" data-node="Scrim" data-src="{ES}:12-19 (the modal barrier: its words are Flutter’s)" style="background:rgb(0 0 0 / .54)"></div>'
            + body + "</div>")


def snackbar(words, src):
    """A floating SnackBar (theme.dart:114-119: surfaceHigh, 8 dp corners, bodyMedium in onBg): Material's floating margin (15 dp sides, 5 above,
    10 below), 16 dp in from the sides and 14 above and below the words. It stands at the foot of the page, over the list and above the mini
    player; the phone's tree gives it the width of the page."""
    return (f'<div data-node="{words}" data-src="{src}" style="position:absolute;left:0;right:0;bottom:0;padding:5px 15px 10px;z-index:6">'
            f'<div style="background:{tok("surfaceHigh")};border-radius:8px;padding:14px 16px">'
            + text(words, "bodyMedium", src, node=False, one_line=False) + "</div></div>")


def under_modal(html_):
    """What a modal sheet's barrier covers leaves the phone's accessibility tree (Flutter blocks the semantics under a ModalBarrier): its
    elements keep their look and lose their node."""
    return html_.replace(' data-node="', ' data-covered="')


def keyboard(dev, top):
    """The phone's own keyboard (Gboard on the walker's emulator): like the status bar, the phone's, never measured; a plain block from the
    height the dump gives (top: dp from the frame's top) to the navigation bar."""
    return (f'<div class="sys" style="top:{_px(top)};bottom:{_px(dev["bottom"] if dev.get("buttons") else 0)};'
            f'background:rgb(232 234 237)"></div>')


DL = "app/lib/domain/download_line.dart"
DS_ = "app/lib/features/downloads/download_status.dart"
DW = "app/lib/domain/download_stop_words.dart"


def download_button(name, phase="off", done=0, total=0, name_src=""):
    """DownloadButton (download_button.dart:110-210), 34 dp in a 48 dp tap target. off: the ring in onBgMuted (1.6), the arrow muted.
    downloading: the ring in outline, the arrow in the accent, and the accent's progress arc (stroke 2.4) over it. stopped: a solid accent
    ring (2.4) and a pause mark in the accent."""
    if phase == "off":
        label, src, ring, w, ic, col = f"Download {name}", f"{DB}:116", tok("onBgMuted"), 1.6, "arrow_downward_rounded", "onBgMuted"
    elif phase == "downloading":
        label, src, ring, w, ic, col = f"Downloading {name}. Downloading to this phone · {done} of {total}", f"{DB}:126 and {DL}:320", tok("outline"), 1.6, "arrow_downward_rounded", "accent"
    elif phase == "complete":
        label, src, ring, w, ic, col = f"Downloaded. Tap to remove {name} from this phone", f"{DB}:143-148", None, 0, "arrow_downward_rounded", "onAccent"
    else:
        label, src, ring, w, ic, col = f"Stopped, {done} of {total} on this phone. Tap for options", f"{DW}:32-33", tok("accent"), 2.4, "pause_rounded", "accent"
    arc = ""
    if phase == "downloading" and total:
        deg = 360 * done / total
        arc = (f'<div style="position:absolute;inset:0;border-radius:17px;background:conic-gradient({tok("accent")} {deg:.1f}deg,transparent 0);'
               f'-webkit-mask:radial-gradient(circle,transparent 14.6px,black 14.7px);mask:radial-gradient(circle,transparent 14.6px,black 14.7px)"></div>')
    return (f'<div class="ib" data-node="{label}" data-src="{src} and {DB}:161-216{" and " + name_src if name_src else ""}" style="width:48px;height:48px">'
            f'<div style="position:relative;width:34px;height:34px;border-radius:17px;box-sizing:border-box;'
            f'{f"border:{w}px solid {ring};" if ring else "background:" + tok("accent") + ";"}display:flex;'
            f'align-items:center;justify-content:center">' + icon(ic, 34 * 0.6, col) + arc + "</div></div>")


def stage_line(words, src, phone, server, stopped=False, button=None):
    """DownloadStatus (download_status.dart:137-230) under a page's lines: the line (bodyMedium), 4 dp, DownloadBar (3 dp, outline at 0.6, the
    server's share in the tone at 0.35, the phone's in the tone; the tone is onBgMuted when stopped), then Stop or Resume as a TextButton
    (Material 3: 40 dp tall in a 48 dp tap target, 12 dp sides, labelLarge in the accent). button: ("Stop", "Stop the download") or
    ("Resume", "Resume the download")."""
    tone = tok("onBgMuted") if stopped else tok("accent")
    toneA = tok("onBgMuted", 0.35) if stopped else tok("accent", 0.35)
    bar = (f'<div data-part="download-bar" style="position:relative;height:3px;border-radius:2px;overflow:hidden;background:{tok("outline", 0.6)}">'
           f'<div style="position:absolute;left:0;top:0;bottom:0;width:{server * 100:.1f}%;background:{toneA}"></div>'
           f'<div style="position:absolute;left:0;top:0;bottom:0;width:{phone * 100:.1f}%;background:{tone}"></div></div>')
    btn = ""
    if button:
        btn = (f'<div class="row"><div data-node="{button[1]}" data-src="{DS_}:196-222" style="height:48px;display:flex;align-items:center">'
               f'<div style="height:40px;padding:0 12px;display:flex;align-items:center">'
               + text(button[0], "labelLarge", f"{DS_}:196-222", colour="accent", node=False) + "</div></div></div>")
    return text(words, "bodyMedium", src, one_line=False, tag="div") + gap(SP["xs"]) + bar + btn


def collection_frame(fid, dev, title, art, top, lines, find, actions, body, clock, playing=None, tap=None, scroll=0.0, sheet_html=None,
                     mini_loading=False, title_src=None):
    """CollectionScaffold (hero_header.dart:18-111) and its pinned HeroHeaderDelegate (hero_header.dart:115-245), inside the shell (the mini
    player and the bar under the page). art: the cover, cover x cover; top: the header's colour (the swatch's backdrop, or surfaceHigh);
    lines: the subtitle lines' HTML; find: the field between them and the actions, or ""; actions: the action row; body: the page's slivers.
    scroll: how far the page is scrolled, in dp (the header shrinks to its bar, the art fades and the title fades in)."""
    tap = tap or {}
    W = dev["w"]
    cover = min(W * 0.62, 260.0)
    max_extent = dev["top"] + TOOLBAR + cover + SP["md"]
    mid = f"color-mix(in srgb, {top} 45%, {tok('bg')} 55%)"                  # Color.lerp(top, bg, 0.55), hero_header.dart:58
    min_extent = dev["top"] + TOOLBAR
    ext = max(min_extent, max_extent - scroll)                                   # the pinned header's height at this scroll
    t = min(1.0, max(0.0, scroll / (max_extent - min_extent)))                   # hero_header.dart:150-155
    art_op, title_op, scale = min(1.0, max(0.0, 1 - t * 1.5)), min(1.0, max(0.0, (t - 0.8) / 0.2)), 1 - 0.28 * t
    title_src = title_src or f"{HH}:92"
    bar_title = (text(title, "titleMedium", f"{HH}:216-228 and {title_src}", node=title if title_op > 0 else False, extra=f"opacity:{title_op:g}")
                 if title_op > 0 else "")
    header = (f'<div data-part="header" style="position:absolute;left:0;right:0;top:0;height:{_px(ext)};overflow:hidden;z-index:3;'
              f'background:linear-gradient(to bottom,{top},{mid})">'
              + (f'<div style="position:absolute;left:0;right:0;top:0;height:{_px(min_extent)};background:{top};opacity:{t:g}"></div>' if t > 0 else "")
              + (f'<div style="position:absolute;left:0;right:0;top:{_px(dev["top"] + TOOLBAR)};height:{_px(cover)};display:flex;justify-content:center;'
                 f'opacity:{art_op:g};transform:scale({scale:g});transform-origin:top center">'
                 f'<div style="border-radius:{_px(RAD["hero"])};box-shadow:0 8px 24px rgb(0 0 0 / .35)">' + art + "</div></div>" if art_op > 0 else "")
              + f'<div class="row" style="position:absolute;left:0;right:0;top:{_px(dev["top"])};height:{_px(TOOLBAR)}">'
              + icon_button("arrow_back", "Back", f"{HH}:212 (BackButton: its words are Flutter's)", tap=tap.get("back"))
              + f'<div class="fx" style="min-width:0">{bar_title}</div>' + gap(w=SP["gutter"]) + "</div></div>")
    title_block = (f'<div data-part="title-block" style="background:linear-gradient(to bottom,{mid},{tok("bg")});'
                   f'padding:{_px(SP["md"])} {_px(SP["gutter"])}">'
                   + text(title, "headlineMedium", title_src, one_line=False) + gap(SP["xs"])
                   + lines + gap(SP["md"]) + (find + gap(SP["sm"]) if find else "") + actions + "</div>")
    gesture = 0 if dev.get("buttons") else dev["bottom"]
    bar_h = (6 + 56 + 2 if playing else 0) + 64 + gesture
    # the list's own viewport starts under the pinned header (a row half under it is cut there, as the phone's tree says)
    inner = (f'<div data-scroll="the list under the pinned header" style="position:absolute;left:0;right:0;top:{_px(ext)};bottom:0;overflow:hidden">'
             f'<div style="position:absolute;left:0;right:0;top:{_px(max_extent - scroll - ext)}">{title_block}{body}</div></div>')
    modal = bool(sheet_html) and 'data-node="Scrim"' in sheet_html
    page = (f'<div data-scroll="the page’s scroll view, above the bottom bar" style="position:absolute;left:0;right:0;top:0;'
            f'bottom:{_px(bar_h + (dev["bottom"] if dev.get("buttons") else 0))};overflow:hidden">'
            f'{under_modal(header + inner) if modal else header + inner}' + (sheet_html or "") + "</div>")
    bar = (f'<div style="position:absolute;left:0;right:0;bottom:{_px(dev["bottom"] if dev.get("buttons") else 0)}">'
           + (mini_player(*playing, tap=tap.get("mini"), loading=mini_loading) if playing else "") + nav_bar(2, dev, tap.get("nav")) + "</div>")
    return dc.frame(fid, page + bar, background=tok("bg"), clock=clock, device=dev)


def action_row(name, has, dl=None, tap=None, more_enabled=True, name_src=""):
    """_ActionRow (detail_screens.dart:45-121): the download button, More options, then Shuffle and Play at the end (ShufflePlayButtons,
    widgets.dart:350-435): Play is a 56 dp accent disc; both are disabled (0.38) while there is nothing to play."""
    tap = tap or {}
    play = (f'<div data-node="Play" data-src="{WG}:350-400" data-enabled="{"true" if has else "false"}" style="width:56px;height:56px;border-radius:28px;'
            f'background:{tok("accent")};{"" if has else "opacity:.38;"}display:flex;align-items:center;justify-content:center;flex:none">'
            + icon("play_arrow_rounded", 56 * 0.6, "onAccent") + "</div>")
    return ('<div class="row">' + download_button(name, *(dl or ("off", 0, 0)), name_src=name_src)
            + icon_button("more_vert_rounded", "More options", f"{DS}:83-97", colour="onBgMuted", tap=tap.get("more"), disabled=not more_enabled)
            + '<div class="fx"></div>'
            + icon_button("shuffle_rounded", "Shuffle", f"{WG}:429-435", size=28, colour="onBgMuted", disabled=not has) + gap(w=SP["sm"])
            + tappable(play, tap.get("play") if has else None) + "</div>")


def find_field(words, tap=None):
    """PlaylistFindField (playlist_find.dart:29-80): a field that is a button, 48 dp, onBg at 0.10, Radii.card, the search icon and the words."""
    return tappable(f'<div class="row" data-node="{words}" data-src="{PF}:12-15 and {PF}:40-74" style="min-height:48px;padding:{_px(SP["xs"])} {_px(SP["md"])};'
                    f'border-radius:{_px(RAD["card"])};background:{tok("onBg", 0.10)}">' + icon("search_rounded", 24, "onBgMuted") + gap(w=SP["sm"])
                    + text(words, "bodyLarge", f"{PF}:12-15", colour="onBgMuted", weight=600, node=False) + "</div>", tap)


def playlist(fid, dev, name, owner, state, clock, songs=(), albums_for_mosaic=(), count=None, minutes=None, playing=None, tap=None,
             whole_covers=False, scroll=0.0, current=None, offline=False, marked=(), sheet_html=None, mini_loading=False, extra_lines="", dl=None,
             failed=None):
    """PlaylistScreen (detail_screens.dart:391-514) in collection_frame. state: 'empty' (no songs; the person may edit it), 'loaded'
    (songs: rows, the mosaic, the album colour, Find in playlist), 'loading' (songs not on the phone yet: today a spinner,
    detail_screens.dart:498-501) or 'skeleton' (the target of REQ-PLY-08). songs: (title, artist, album, downloaded) of the first rows.
    current: the title of the song that is the player's (the accent). offline: songs not downloaded cannot play. marked: titles the server
    knows it cannot get. failed: (title, words, src) of a song that failed just now (a target). sheet_html: a sheet or snackbar over the
    page. extra_lines: more subtitle lines (the download's stage line). dl: the download button's (phase, done, total)."""
    tap = tap or {}
    cover = min(dev["w"] * 0.62, 260.0)
    first_album = songs[0][2] if songs and state == "loaded" else None
    top = backdrop(first_album) if first_album else tok("surfaceHigh")      # hero_header.dart:57
    art = mosaic(albums_for_mosaic, cover, RAD["hero"], whole_covers) if albums_for_mosaic else dc.gradient_fallback(name, cover, RAD["hero"])
    n = count if count is not None else len(songs)
    meta = " • ".join(x for x in [owner, f"{n} song" + ("" if n == 1 else "s"), f"{minutes} min" if minutes else ""] if x)
    lines = text(meta, "bodyMedium", f"{DS}:444-451", one_line=False) + extra_lines
    find = find_field("Find in playlist", tap.get("find")) if state == "loaded" else ""
    actions = action_row(name, state == "loaded", dl, tap)
    if state == "empty":
        body = empty_state("queue_music_rounded", f'Add songs to "{name}"', f"{DS}:477-479",
                           'Use the three-dot menu on a song or an album and choose "Add to playlist".', f"{DS}:480-483",
                           "Find songs", f"{DS}:484-485", tap.get("search"))
    elif state == "loaded":
        body = "".join(track_row(*s, tap=tap.get("row"), current=s[0] == current, available=s[3] or not offline, marked=s[0] in marked,
                                 failed=failed[1:] if failed and failed[0] == s[0] else None) for s in songs)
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
    return collection_frame(fid, dev, name, art, top, lines, find, actions, body, clock, playing, tap, scroll, sheet_html, mini_loading)


def album_row(no, song, artist, downloaded, current=False, playing=False, available=True, marked=False, tap=None):
    """TrackTile numbered (widgets.dart:189-347, showArt false): a 32 dp column with the number (bodyMedium, centred), or for the current song
    an equaliser (playing) or a speaker (paused) in the accent; the subtitle is the artist alone."""
    is_marked = available and marked
    label = f"{song}, {artist}" + ("" if available else ", not downloaded") + (f", {NOT_AVAILABLE}" if is_marked else "")
    words = NOT_DOWNLOADED if not available else (NOT_AVAILABLE if is_marked else artist)
    wsrc = f"{PB}:58" if not available else (f"{PB}:62" if is_marked else f"{WG}:241-244")
    lead = (icon("graphic_eq_rounded" if playing else "volume_mute_rounded", 20, "accent") if current else
            text(str(no), "bodyMedium", f"{WG}:268-272", node=False, align="center", extra="display:block;width:32px"))
    sub = (icon("arrow_circle_down_rounded", 14, "accent") + gap(w=4) if downloaded else "")
    colour = "accent" if current else ("onBgMuted" if is_marked else None)
    el = (f'<div class="row" data-row="1" data-node="{label}" data-src="{WG}:320-326{f" and {PB}:62" if is_marked else ""}" '
          f'style="min-height:56px;padding:{_px(SP["xs"])} {_px(SP["gutter"])};{"" if available else "opacity:.45;"}">'
          + f'<div style="width:32px;display:flex;justify-content:center;flex:none">{lead}</div>' + gap(w=SP["md"])
          + '<div class="col fx" style="justify-content:center">'
          + text(song, "bodyLarge", f"{WG}:281-289", node=False, colour=colour, weight=700 if current else None)
          + '<div class="row">' + sub + text(words, "bodyMedium", wsrc, node=False) + "</div></div>"
          + ("" if available else f'<div style="padding-right:{_px(SP["xs"])};display:flex">' + icon("cloud_off_rounded", 18, "onBgFaint") + "</div>")
          + icon_button("more_vert_rounded", None, f"{WG}:176-183", colour="onBgMuted") + "</div>")
    return tappable(el, tap)


def album(fid, dev, name, artist, year, songs, minutes, clock, playing=None, tap=None, scroll=0.0, current=None, offline=False, dl=None,
          sheet_html=None, mini_loading=False, extra_lines="", gap_count=None, missing=()):
    """AlbumScreen (detail_screens.dart:241-322) in collection_frame: the album's own cover, the artist as a 48 dp tap target (titleMedium
    w700), the year, the songs and the time; numbered rows. songs: (title, artist, downloaded). gap_count: (owned, total) when the
    catalogue knows the album has more songs (album_gap.dart)."""
    tap = tap or {}
    cover = min(dev["w"] * 0.62, 260.0)
    top = backdrop(name)
    art = dc.rig_cover(name, cover, RAD["hero"], src=f"{DS}:266-271")
    n = len(songs)
    count = f"{gap_count[0]} of {gap_count[1]} songs" if gap_count else f"{n} song" + ("" if n == 1 else "s")
    meta = " • ".join(x for x in [str(year) if year else "", count, f"{minutes} min"] if x)
    artist_el = tappable(f'<div class="row" data-node="{artist}" data-src="{DS}:273-289" style="min-height:48px;align-self:flex-start">'
                         + text(artist, "titleMedium", f"{DS}:285-287", node=False, weight=700) + "</div>", tap.get("artist"))
    lines = f'<div class="row">{artist_el}</div>' + text(meta, "bodyMedium", f"{DS}:290-300", one_line=False) + extra_lines
    actions = action_row(name, bool(songs), dl, tap)
    body = "".join(album_row(i + 1, s, a, d, current=s == current, playing=False, available=d or not offline, tap=tap.get("row"))
                   for i, (s, a, d) in enumerate(songs))
    if missing:   # the songs the catalogue says the album lacks (detail_screens.dart:325-358), numbered by the catalogue (i + 1 when it gives none)
        body += section_header("Not in your library", f"{DS}:333") + "".join(
            catalogue_row(i + 1, m, artist, tap=tap.get("row")) for i, m in enumerate(missing))
    return collection_frame(fid, dev, name, art, top, lines, "", actions, body, clock, playing, tap, scroll, sheet_html, mini_loading)


def find_page(fid, dev, words, query, songs, clock, playing=None, current=None, no_results_in=None, keyboard_top=None, tap=None):
    """The finding page of a playlist or of Liked Songs (detail_screens.dart:558-626): under the status bar, PlaylistFindBar
    (playlist_find.dart:84-149: 4 dp left and top, 16 dp right; the Back arrow, then a TextField on surfaceHigh with Radii.card corners, the
    search icon, the words in bodyLarge, the hint in onBgMuted at 0.7 (theme.dart:46-48), and Clear once something is typed), 8 dp, then the
    rows the words match or, when none does, EmptyState centred in what is left. The shell's mini player and bar stay where they are; the
    phone's keyboard covers them (keyboard_top: where the dump says the page ends). words: "Find in playlist" or "Find in Liked Songs"."""
    tap = tap or {}
    W = dev["w"]
    field_h = 50.18    # bodyLarge's 22 dp line, 14 dp above and below (contentPadding), and the TextField's own 0.18
    clear = (icon_button("close_rounded", "Clear", f"{PF}:128-132", tap=tap.get("clear")) if query else "")
    value = (text(query, "bodyLarge", "(typed by the walker)", node=False) if query else
             text(words, "bodyLarge", f"{PF}:12-15", node=False, colour=tok("onBgMuted", 0.7)))
    field = (f'<div class="row fx" data-node="{query}" data-src="{PF}:110-140" style="height:{_px(field_h)};border-radius:{_px(RAD["card"])};'
             f'background:{tok("surfaceHigh")};min-width:0">'
             + f'<div style="width:48px;display:flex;justify-content:center">' + icon("search_rounded", 24, "onBgMuted") + "</div>"
             + f'<div class="fx" style="min-width:0">{value}</div>' + clear + "</div>")
    bar = (f'<div class="row" style="position:absolute;left:{_px(SP["xs"])};right:{_px(SP["gutter"])};top:{_px(dev["top"] + SP["xs"])}">'
           + icon_button("arrow_back_rounded", "Back", f"{PF}:106-110", tap=tap.get("back")) + field + "</div>")
    list_top = dev["top"] + SP["xs"] + field_h + SP["sm"]
    bottom = keyboard_top if keyboard_top else dev["h"] - (dev["bottom"] if dev.get("buttons") else 0) - (6 + 56 + 2 if playing else 0) - 64
    if no_results_in:
        body = (f'<div style="position:absolute;left:0;right:0;top:0;bottom:0;display:flex;align-items:center;justify-content:center">'
                + empty_state("search_off_rounded", f'No results for "{query}" in {no_results_in}', f"{PF}:23 and {PF}:12-15",
                              "Check the spelling, or try fewer words.", f"{DS}:618") + "</div>")
    else:
        body = "".join(track_row(*s, tap=tap.get("row"), current=s[0] == current) for s in songs)
    page = (bar + f'<div data-scroll="the finding page’s list" style="position:absolute;left:0;right:0;top:{_px(list_top)};height:{_px(bottom - list_top)};'
            f'overflow:hidden">{body}</div>')
    shell = (f'<div style="position:absolute;left:0;right:0;bottom:{_px(dev["bottom"] if dev.get("buttons") else 0)}">'
             + (mini_player(*playing, tap=tap.get("mini")) if playing else "") + nav_bar(2, dev, tap.get("nav")) + "</div>")
    kb = keyboard(dev, keyboard_top) if keyboard_top else ""
    return dc.frame(fid, shell + page + kb, background=tok("bg"), clock=clock, device=dev)


def placeholder_page(fid, dev, what, what_src, missing, clock, playing=None, tap=None):
    """DetailPlaceholder (widgets.dart:446-523): a page that is not on the phone yet. A transparent AppBar with its BackButton (Material 3:
    the leading slot is 56 dp wide, the 48 dp button centred in it), then a centred spinner (Material's 36 dp, stroke 4, the accent) while
    the phone looks, or, once it has looked and waited 4 s, EmptyState saying the page is not on this phone."""
    tap = tap or {}
    gesture = 0 if dev.get("buttons") else dev["bottom"]
    bar_h = (6 + 56 + 2 if playing else 0) + 64 + gesture + (dev["bottom"] if dev.get("buttons") else 0)
    top = dev["top"] + TOOLBAR
    body = (empty_state("search_off_rounded", f"This {what} is not on this phone", f"{WG}:515 and {what_src}",
                        "It may have been removed from your server, or the phone has not received it yet. Settings > Library & sync can look again.",
                        f"{WG}:517-518") if missing else
            f'<div data-part="spinner" data-src="{WG}:520" style="width:36px;height:36px;border-radius:18px;box-sizing:border-box;'
            f'border:4px solid {tok("accent")};border-right-color:transparent;transform:rotate(45deg)"></div>')
    page = (f'<div class="row" style="position:absolute;left:0;right:0;top:{_px(dev["top"])};height:{_px(TOOLBAR)}">'
            f'<div style="width:56px;display:flex;justify-content:center">'
            + icon_button("arrow_back", "Back", f"{WG}:510 (BackButton: its words are Flutter's)", tap=tap.get("back")) + "</div></div>"
            f'<div style="position:absolute;left:0;right:0;top:{_px(top)};bottom:{_px(bar_h)};display:flex;align-items:center;justify-content:center">'
            + body + "</div>")
    bar = (f'<div style="position:absolute;left:0;right:0;bottom:{_px(dev["bottom"] if dev.get("buttons") else 0)}">'
           + (mini_player(*playing, tap=tap.get("mini")) if playing else "") + nav_bar(2, dev, tap.get("nav")) + "</div>")
    return dc.frame(fid, page + bar, background=tok("bg"), clock=clock, device=dev)


PA = "app/lib/features/common/playlist_actions.dart"


def name_dialog(dev, title, value, hint, confirm, keyboard_top, srcs):
    """_NameDialog (playlist_actions.dart:42-100) as Material 3's AlertDialog on the theme's dialogTheme (theme.dart:107-113: surfaceHigh,
    Radii.sheet corners): 280 dp wide, 24 dp padding, the title (headlineSmall), 16, the TextField (the underline turns the accent when it has
    the focus; the hint in onBgMuted at 0.7), 24, then Cancel (TextButton) and the confirm FilledButton, 8 dp apart, 24 dp from the right
    and the foot. The dialog is centred between the status bar and the keyboard; Material's barrier (black at 0.54, “Dismiss”) covers the
    rest. srcs: the sources of title, hint, Cancel and confirm."""
    W = 280.0
    H = SP["xl"] + 28 + SP["lg"] + 48 + SP["xl"] + 48 + SP["xl"]
    top = dev["top"] + (keyboard_top - dev["top"] - H) / 2
    left = (dev["w"] - W) / 2
    val = (text(value, "bodyLarge", "(typed by the walker)", node=False) if value else
           text(hint, "bodyLarge", srcs[1], node=False, colour=tok("onBgMuted", 0.7)))
    field = (f'<div class="row" data-node="{value}" data-src="{PA}:84-91" style="height:48px;border-bottom:2px solid {tok("accent")};box-sizing:border-box">'
             + val + "</div>")
    btn_cancel = (f'<div data-node="Cancel" data-src="{srcs[2]}" style="height:48px;display:flex;align-items:center">'
                  f'<div style="height:40px;padding:0 12px;display:flex;align-items:center">'
                  + text("Cancel", "labelLarge", srcs[2], colour="accent", node=False) + "</div></div>")
    btn_ok = (f'<div data-node="{confirm}" data-src="{srcs[3]}" style="height:48px;display:flex;align-items:center">'
              f'<div style="height:40px;padding:0 24px;border-radius:20px;background:{tok("accent")};display:flex;align-items:center">'
              + text(confirm, "labelLarge", srcs[3], colour="onAccent", node=False) + "</div></div>")
    box = (f'<div data-part="dialog" style="position:absolute;left:{_px(left)};top:{_px(top)};width:{_px(W)};box-sizing:border-box;'
           f'padding:{_px(SP["xl"])};border-radius:{_px(RAD["sheet"])};background:{tok("surfaceHigh")}">'
           + text(title, "headlineSmall", srcs[0], tag="div") + gap(SP["lg"]) + field + gap(SP["xl"])
           + f'<div class="row" style="justify-content:flex-end">{btn_cancel}{gap(w=SP["sm"])}{btn_ok}</div></div>')
    bottom = dev["bottom"] if dev.get("buttons") else 0
    barrier = (f'<div data-node="Dismiss" data-src="{PA}:41-48 (the dialog’s barrier: its words are Flutter’s)" '
               f'style="position:absolute;left:0;right:0;top:0;bottom:{_px(bottom)};background:rgb(0 0 0 / .54)"></div>')
    return f'<div style="position:absolute;inset:0;z-index:8">{barrier}{box}</div>'


def shell_page(fid, dev, clock, inner="", playing=None, tap=None, overlay="", keyboard_top=None):
    """A page of the shell with nothing drawn on it but inner (the page under a sheet or a dialog when its own replica lives on another page),
    the mini player and the bar; overlay: a dialog over everything (it hides the page from the phone's tree)."""
    tap = tap or {}
    gesture = 0 if dev.get("buttons") else dev["bottom"]
    bar_h = (6 + 56 + 2 if playing else 0) + 64 + gesture + (dev["bottom"] if dev.get("buttons") else 0)
    page = f'<div style="position:absolute;left:0;right:0;top:0;bottom:{_px(bar_h)};overflow:hidden">{inner}</div>'
    bar = (f'<div style="position:absolute;left:0;right:0;bottom:{_px(dev["bottom"] if dev.get("buttons") else 0)}">'
           + (mini_player(*playing, tap=tap.get("mini")) if playing else "") + nav_bar(2, dev, tap.get("nav")) + "</div>")
    under = page + bar
    if overlay:
        under = under_modal(under)
    return dc.frame(fid, under + overlay + (keyboard(dev, keyboard_top) if keyboard_top else ""), background=tok("bg"), clock=clock, device=dev)


def liked(fid, dev, state, clock, songs=(), playing=None, tap=None, scroll=0.0, offline=False, marked=(), current=None, dl=None):
    """LikedScreen (detail_screens.dart:813-888) in collection_frame: the header in the accent at 0.55; the art a gradient from the accent to
    the accent at 0.4 with a 96 dp heart in onAccent; "N songs"; Find in Liked Songs while it has songs; the rows with their album; empty:
    EmptyState filling what is left. songs: (title, artist, album, downloaded)."""
    tap = tap or {}
    cover = min(dev["w"] * 0.62, 260.0)
    art = (f'<div data-part="cover" data-src="{DS}:848-858" style="width:{_px(cover)};height:{_px(cover)};border-radius:{_px(RAD["hero"])};'
           f'background:linear-gradient(to bottom right,{tok("accent")},{tok("accent", 0.4)});display:flex;align-items:center;justify-content:center">'
           + icon("favorite_rounded", 96, "onAccent") + "</div>")
    n = len(songs)
    lines = text(f"{n} song" + ("" if n == 1 else "s"), "bodyMedium", f"{DS}:858", one_line=False)
    find = find_field("Find in Liked Songs", tap.get("find")) if songs else ""
    actions = action_row("Liked Songs", bool(songs), dl, tap, name_src=f"{DS}:873")
    if not songs:
        body = empty_state("favorite_border_rounded", "Songs you like appear here", f"{DS}:884", "Tap the heart on any song to save it.", f"{DS}:885")
    else:
        body = "".join(track_row(*s, tap=tap.get("row"), current=s[0] == current, available=s[3] or not offline, marked=s[0] in marked)
                       for s in songs)
    return collection_frame(fid, dev, "Liked Songs", art, tok("accent", 0.55), lines, find, actions, body, clock, playing, tap, scroll,
                            title_src=f"{DS}:851")


CS = "app/lib/features/catalogue/catalogue_screens.dart"
CW = "app/lib/features/catalogue/catalogue_widgets.dart"
AM = "app/lib/features/catalogue/adding_music_help.dart"


def catalogue_row(no, song, artist, current=False, marked=False, tap=None):
    """CatalogueTrackTile numbered (catalogue_widgets.dart:105-262): the 32 dp number column, 12 dp, the title (w500; muted when the server
    knows it cannot get the song, the accent when current) and the artist (or "Not available on your server"); no ⋮. The song's length
    stands at the end when the catalogue gives it: the replicas leave it out (the rig's catalogue is off, so no length was ever seen).
    The row is one node: "title, artist, play[, Not available on your server]"."""
    label = f"{song}, {artist}, play" + (f", {NOT_AVAILABLE}" if marked else "")
    words, wsrc = (NOT_AVAILABLE, f"{PB}:62") if marked else (artist, f"{CW}:141-147 and {CW}:234")
    lead = (icon("volume_mute_rounded", 20, "accent") if current else
            text(str(no), "bodyMedium", f"{CW}:186", node=False, align="center", extra="display:block;width:32px"))
    colour = "onBgMuted" if marked else ("accent" if current else None)
    el = (f'<div class="row" data-row="1" data-node="{label}" data-src="{CW}:194-197{f" and {PB}:62" if marked else ""}" '
          f'style="min-height:56px;padding:{_px(SP["xs"])} {_px(SP["gutter"])}">'
          + f'<div style="width:32px;display:flex;justify-content:center;flex:none">{lead}</div>' + gap(w=SP["md"])
          + '<div class="col fx" style="justify-content:center">'
          + text(song, "bodyLarge", f"{CW}:220", node=False, colour=colour, weight=700 if current else None)
          + text(words, "bodyMedium", wsrc, node=False) + "</div></div>")
    return tappable(el, tap)


def explain_line(words, src):
    """_explain (catalogue_screens.dart:229-262): 16 dp sides, 8 above, 12 below; the sentence in bodyMedium, then “How does this work?” in the
    accent, w600, on the same line."""
    return (f'<div style="padding:{_px(SP["sm"])} {_px(SP["gutter"])} {_px(SP["md"])}">'
            f'<span class="ts-bodyMedium" data-node="{words} How does this work?" data-src="{src} and {CS}:251">{words} '
            f'<span class="ts-bodyMedium" data-src="{CS}:251" style="color:{tok("accent")};font-weight:600">How does this work?</span></span></div>')


def catalogue_album(fid, dev, title, artist, year, kind, songs, clock, playing=None, tap=None, marked=(), scroll=0.0, title_src="", sheet_html=None):
    """CatalogueAlbumScreen (catalogue_screens.dart:290-453) on an Encore server with the catalogue on, in collection_frame: the release's cover
    (the catalogue's picture; the replica draws the app's own fallback, see the note), the artist (titleMedium w700), "year • N songs • kind",
    then Add to library (an OutlinedButton with its icon), 4 dp, the download button, More options, and Play; the line that says what a tap
    does; the numbered rows. songs: titles; marked: titles the server knows it cannot get."""
    tap = tap or {}
    cover = min(dev["w"] * 0.62, 260.0)
    art = dc.gradient_fallback(title, cover, RAD["hero"], src=f"{CS}:347-351")
    n = len(songs)
    meta = " • ".join(x for x in [str(year) if year else "", f"{n} song" + ("" if n == 1 else "s"), kind] if x)
    lines = (f'<div class="row">' + tappable(text(artist, "titleMedium", "(the catalogue's data)", weight=700), tap.get("artist")) + "</div>"
             + text(meta, "bodyMedium", f"{CS}:338-343 and {CW}:24-30", one_line=False))
    add = (f'<div data-node="Add to library" data-src="{CS}:107-124" style="height:48px;display:flex;align-items:center">'
           f'<div class="row" style="height:40px;padding:0 24px 0 16px;border-radius:20px;border:1px solid {tok("outline")};box-sizing:border-box">'
           + icon("library_add_rounded", 18, "accent") + gap(w=SP["sm"])
           + text("Add to library", "labelLarge", f"{CS}:123", colour="accent", node=False) + "</div></div>")
    play = (f'<div data-node="Play" data-src="{WG}:350-400" style="width:56px;height:56px;border-radius:28px;background:{tok("accent")};'
            f'display:flex;align-items:center;justify-content:center;flex:none">' + icon("play_arrow_rounded", 56 * 0.6, "onAccent") + "</div>")
    actions = ('<div class="row">' + add + gap(w=SP["xs"]) + download_button(title, "off")
               + icon_button("more_vert_rounded", "More options", f"{AM}:126") + '<div class="fx"></div>' + tappable(play, tap.get("play"))
               + "</div>")
    body = (explain_line("Tap a song to play it. Like it or download it to keep it on your server.", f"{CS}:229")
            + "".join(catalogue_row(i + 1, s, artist, marked=s in marked, tap=tap.get("row")) for i, s in enumerate(songs)))
    return collection_frame(fid, dev, title, art, tok("surfaceHigh"), lines, "", actions, body, clock, playing, tap, scroll, sheet_html,
                            title_src=title_src or "(the catalogue's data)")


def section_header(words, src):
    """SectionHeader (widgets.dart:15-50): 16 dp sides, 24 above, 12 below, headlineSmall, a header for the screen reader."""
    return (f'<div style="padding:{_px(SP["xl"])} {_px(SP["gutter"])} {_px(SP["md"])}">' + text(words, "headlineSmall", src) + "</div>")


PEB = "app/lib/features/player/playing_elsewhere_bar.dart"


def elsewhere_bar(words, action):
    """PlayingElsewhereBar's line (playing_elsewhere_bar.dart:33-66) under the player's bottom row (8 dp above): surfaceHigh, card corners,
    12 dp left and 4 right, the speaker sign (20 dp, the accent), 8 dp, the words (bodyMedium in the accent), and a TextButton."""
    return (f'<div style="padding-top:{_px(SP["sm"])}"><div class="row" data-node="{words}" data-src="{PEB}:32 and {PEB}:41-45" '
            f'style="background:{tok("surfaceHigh")};border-radius:{_px(RAD["card"])};padding:0 {_px(SP["xs"])} 0 {_px(SP["md"])}">'
            + icon("speaker_group_outlined", 20, "accent") + gap(w=SP["sm"])
            + f'<div class="fx">{text(words, "bodyMedium", f"{PEB}:54-59 and {PEB}:32", node=False, colour="accent")}</div>'
            + f'<div data-node="{action}" data-src="{PEB}:32 and {PEB}:61" style="height:48px;display:flex;align-items:center;padding:0 12px">'
            + text(action, "labelLarge", f"{PEB}:61 and {PEB}:32", colour="accent", node=False) + "</div></div></div>")


QS = "app/lib/features/player/queue_sheet.dart"
QW = "app/lib/features/common/queue_words.dart"


def sheet_frame(inner, bottom, top, src):
    """A sheet of a set height (isScrollControlled, encore_sheet.dart:16-23): the scrim above `top`, the surface sheet with its drag handle
    from `top` to `bottom` (dp from the foot), `inner` under the handle, clipped."""
    return (f'<div style="position:absolute;left:0;right:0;top:0;bottom:{_px(bottom)};z-index:5">'
            f'<div data-node="Scrim" data-src="{ES}:16-23 (the modal barrier: its words are Flutter’s)" style="position:absolute;left:0;right:0;'
            f'top:0;height:{_px(top)};background:rgb(0 0 0 / .54)"></div>'
            f'<div data-part="sheet" data-src="{src}" style="position:absolute;left:0;right:0;top:{_px(top)};bottom:0;overflow:hidden;display:flex;'
            f'flex-direction:column;background:{tok("surface")};border-radius:{_px(RAD["sheet"])} {_px(RAD["sheet"])} 0 0">'
            f'<div class="row" style="justify-content:center;flex:none"><div data-node="Dismiss" data-src="{TH}:98-106 (the drag handle: its words are Flutter’s)" '
            f'style="width:48px;height:48px;display:flex;align-items:center;justify-content:center">'
            f'<div style="width:32px;height:4px;border-radius:2px;background:{tok("onBgFaint")}"></div></div></div>'
            + inner + "</div></div>")


def queue_row(song, artist, album, length="0:14", current=False, playing=False, handle=True, lifted=False):
    """_QueueRow (queue_sheet.dart:176-228): a two-line ListTile (72 dp): the 48 dp cover, the title (bodyLarge; the song playing in the
    accent, w700), "artist • length", and at the end the drag handle (12 dp round a 24 dp sign) or, for the song playing, the speaker."""
    trail = (icon("volume_up_rounded" if playing else "volume_mute_rounded", 24, "accent") if current else
             (f'<div style="padding:{_px(SP["md"])};display:flex">' + icon("drag_handle_rounded", 24, "onBg") + "</div>" if handle else ""))
    lift = (f"background:{tok('surface')};box-shadow:0 3px 6px rgb(0 0 0 / .54);position:relative;z-index:2;" if lifted else "")
    return (f'<div class="row" data-node="{song}" data-src="{QS}:198-228" style="height:72px;box-sizing:border-box;padding:0 {_px(SP["xs"] if handle and not current else SP["lg"])} 0 {_px(SP["lg"])};flex:none;{lift}">'
            + dc.rig_cover(album, 48, RAD["art"], src=f"{QS}:200-207") + gap(w=SP["lg"])
            + '<div class="col fx" style="min-width:0">'
            + text(song, "bodyLarge", f"{QS}:209-216", node=False, colour="accent" if current else None, weight=700 if current else None)
            + text(f"{artist} • {length}", "bodyMedium", f"{QS}:194-197", node=False, colour="onBgMuted") + "</div>"
            + trail + "</div>")


def queue_label(words, src):
    return (f'<div class="row" style="padding:{_px(SP["md"])} {_px(SP["gutter"])} {_px(SP["xs"])};flex:none">'
            + text(words, "titleSmall", src) + "</div>")


def queue_sheet(dev, current, upnext, playing=False, scroll=0.0, labels=None, lifted=None):
    """The queue (queue_sheet.dart:28-150) as a sheet 0.9 of the room under the drag handle: Queue (headlineSmall) with Save and Clear
    (TextButtons), “Now playing” and its row, “Next up” (or “Nothing queued” and a line) and the rows, which scroll, with 32 dp under the
    last. current: (song, artist, album); upnext: the same. labels: the target's own section labels [(words, index of the first row)]."""
    room = dev["h"] - dev["top"] - dev["bottom"] - 48
    top = dev["h"] - dev["bottom"] - room * 0.9 - 48
    btn = lambda w, src: (f'<div data-node="{w}" data-src="{src}" style="height:48px;padding:0 12px;min-width:64px;box-sizing:border-box;display:flex;'
                          f'align-items:center;justify-content:center">' + text(w, "labelLarge", src, colour="accent", node=False) + "</div>")
    head = (f'<div class="row" style="padding:0 {_px(SP["sm"])} {_px(SP["sm"])} {_px(SP["gutter"])};flex:none">'
            + f'<div class="fx row">{text("Queue", "headlineSmall", f"{QS}:66 and {QW}:20", extra="flex:1")}</div>'
            + btn("Save", f"{QS}:79") + (btn("Clear", f"{QS}:84") if upnext else "") + "</div>")
    now = queue_label("Now playing", f"{QS}:90") + queue_row(*current, current=True, playing=playing) if current else ""
    if not upnext:
        rest = (queue_label("Nothing queued", f"{QS}:97 and {QW}:21-22") + f'<div style="padding:{_px(SP["gutter"])}">'
                + text("Add songs with the three-dot menu or swipe a song to the right.", "bodyMedium", f"{QS}:102", colour="onBgMuted",
                       one_line=False) + "</div>")
    else:
        rows = ""
        for i, s in enumerate(upnext):
            for w, at in (labels or []):
                if at == i and i > 0:
                    rows += queue_label(w, "docs/requirements/gen/area_plr.py:163 (REQ-PLR-07)")
            rows += queue_row(*s, lifted=(s[0] == lifted))
        first = next((w for w, at in (labels or []) if at == 0), None)
        rest = ((queue_label(first, "docs/requirements/gen/area_plr.py:163 (REQ-PLR-07)") if first else queue_label("Next up", f"{QS}:97"))
                + f'<div data-scroll="the queue’s ReorderableListView" style="flex:1;overflow:hidden;position:relative"><div class="col" style="transform:translateY(-{_px(scroll)});padding-bottom:32px">'
                + rows + "</div></div>")
    return sheet_frame(head + now + rest, dev["bottom"], top, f"{QS}:28-35")


TM = "app/lib/features/common/track_menu.dart"
TM_ROWS = {   # the rows of the song menu: icon and source line (track_menu.dart)
    "Add to Liked Songs": ("favorite_border_rounded", f"{TM}:194"), "Remove from Liked Songs": ("favorite_rounded", f"{TM}:194"),
    "Add to playlist": ("playlist_add_rounded", f"{TM}:207"), "Download": ("arrow_circle_down_outlined", f"{TM}:246"),
    "Remove from this playlist": ("remove_circle_outline_rounded", f"{TM}:265"), "Play next": ("playlist_play_rounded", f"{TM}:279 and {QW}:16"),
    "Add to queue": ("queue_music_rounded", f"{TM}:293 and {QW}:15"), "Go to album": ("album_outlined", f"{TM}:308"),
    "Go to artist": ("person_outline_rounded", f"{TM}:326"),
    "Sleep timer": ("bedtime_outlined", f"{NP}:573"),
}


def menu_row(words, icon_name, src, subtitle=None):
    """_Action (track_menu.dart:340-376): a ListTile, 56 dp (72 with a second line): the icon (24 dp), 16 dp, the words in bodyLarge."""
    two = subtitle is not None
    return (f'<div class="row" data-node="{words}" data-src="{src}" style="height:{72 if two else 56}px;padding:0 {_px(SP["gutter"])};flex:none">'
            + icon(icon_name, 24, "onBg") + gap(w=16) + '<div class="col fx">' + text(words, "bodyLarge", src, node=False)
            + (text(subtitle, "bodyMedium", src, node=False, colour="onBgMuted") if two else "") + "</div></div>")


def track_menu(song, artist, album, quality, rows, bottom, marked=False):
    """The song menu (track_menu.dart:84-336) in showEncoreSheet: the drag handle, the header (16 dp sides, 8 above, 12 below: the 56 dp cover,
    12 dp, the title in titleMedium and “artist • quality” in bodyMedium, or “Not available on your server” when the server knows it cannot
    get the song), a 0.5 dp line in the outline colour taking no room (track_menu.dart:186 and theme.dart:43), the rows, 12 dp. It is as tall as it needs; its foot
    is `bottom` dp from the frame's foot (the mini player's top when opened from a tab, the phone's bar from Now playing)."""
    line = NOT_AVAILABLE if marked else " • ".join(x for x in (artist, quality) if x)
    lsrc = f"{TM}:169-171 and {PB}:62" if marked else f"{TM}:169-175 and app/lib/features/common/format.dart:47-53"
    head = (f'<div class="row" style="padding:{_px(SP["sm"])} {_px(SP["gutter"])} {_px(SP["md"])};flex:none">'
            + dc.rig_cover(album, 56, RAD["art"], src=f"{TM}:150-158") + gap(w=SP["md"])
            + '<div class="col fx"><div class="row" style="align-self:flex-start">' + text(song, "titleMedium", f"{TM}:165-168") + "</div>"
            + f'<div class="row" style="align-self:flex-start">{text(line, "bodyMedium", lsrc)}</div></div></div>'
            + f'<div style="height:0;border-top:0.5px solid {tok("outline")}"></div>')
    body = "".join(menu_row(w, TM_ROWS[w.split(" (")[0]][0], TM_ROWS[w.split(" (")[0]][1]) for w in rows)
    return _auto_sheet(head + body + gap(SP["md"]), bottom, f"{TM}:30-44")


def _auto_sheet(inner, bottom, src):
    """A sheet as tall as its content, its foot `bottom` dp from the frame's foot, the scrim above it, the drag handle on top."""
    return (f'<div style="position:absolute;left:0;right:0;top:0;bottom:{_px(bottom)};display:flex;flex-direction:column;z-index:5">'
            f'<div class="fx" data-node="Scrim" data-src="{ES}:16-23 (the modal barrier: its words are Flutter’s)" style="background:rgb(0 0 0 / .54)"></div>'
            f'<div data-part="sheet" data-src="{src}" style="flex:none;display:flex;flex-direction:column;background:{tok("surface")};'
            f'border-radius:{_px(RAD["sheet"])} {_px(RAD["sheet"])} 0 0">'
            f'<div class="row" style="justify-content:center;flex:none"><div data-node="Dismiss" data-src="{TH}:98-106 (the drag handle: its words are Flutter’s)" '
            f'style="width:48px;height:48px;display:flex;align-items:center;justify-content:center">'
            f'<div style="width:32px;height:4px;border-radius:2px;background:{tok("onBgFaint")}"></div></div></div>'
            + inner + "</div></div>")


def add_to_playlist_sheet(playlists, bottom):
    """_AddToPlaylistSheet (playlist_actions.dart:159-246): “Add to playlist” (titleLarge; 16 dp above, 8 below), New playlist (a 48 dp
    surfaceHigh tile with a plus; 56 dp), then each playlist the person may change (72 dp: its cover, its name, “N songs”), 12 dp.
    playlists: (name, songs)."""
    new = (f'<div class="row" data-node="New playlist" data-src="{PA}:226" style="height:56px;padding:0 {_px(SP["gutter"])};flex:none">'
           f'<div style="width:48px;height:48px;border-radius:{_px(RAD["art"])};background:{tok("surfaceHigh")};display:flex;align-items:center;'
           f'justify-content:center">' + icon("add_rounded", 24, "onBg") + "</div>" + gap(w=16)
           + text("New playlist", "bodyLarge", f"{PA}:226", node=False) + "</div>")
    def row(name, n):
        # The ListTile merges its words: the cover's monogram comes first (RT, then Road trip, then 0 songs), so the row's label is the monogram.
        cover = dc.gradient_fallback(name, 48, RAD["art"], src=f"{PA}:236-242")
        mono = re.search(r'data-node="([^"]*)"', cover)
        cover = cover.replace(' data-node="', ' data-covered="')
        return (f'<div class="row" data-node="{mono.group(1) if mono else name}" data-src="{PA}:235-248 and {CA}:362-371" '
                f'style="height:72px;padding:0 {_px(SP["gutter"])};flex:none">' + cover + gap(w=16) + '<div class="col fx">'
                + text(name, "bodyLarge", "(the playlist's name)", node=False)
                + text(f"{n} song" + ("" if n == 1 else "s"), "bodyMedium", f"{PA}:245", node=False, colour="onBgMuted") + "</div></div>")
    rows = "".join(row(name, n) for name, n in playlists)
    head = (f'<div class="row" style="padding:{_px(SP["lg"])} {_px(SP["gutter"])} {_px(SP["sm"])};flex:none">'
            + text("Add to playlist", "titleLarge", f"{PA}:214") + "</div>")
    return _auto_sheet(head + new + rows + gap(SP["md"]), bottom, f"{PA}:144-157")


# ------------------------------------------------------------------ settings pages (SettingsPage, settings_page.dart) and the sleep timer
SP_ = "app/lib/features/settings/settings_page.dart"
EQ = "app/lib/features/settings/equalizer_screen.dart"
ST = "app/lib/features/player/sleep_timer_sheet.dart"


def app_bar(title, title_src, back=True):
    """Material 3's AppBar on the theme's appBarTheme (theme.dart:49-56): 56 dp, the background, BackButton (48 dp, 4 dp in), the title in
    titleLarge 16 dp after the button's 56 dp slot (72 dp in), not centred."""
    return (f'<div class="row" style="height:{_px(TOOLBAR)};padding-left:4px;flex:none">'
            + (icon_button("arrow_back_rounded", "Back", "(Flutter's BackButton: its words are Flutter’s)") + gap(w=20) if back else gap(w=16))
            + f'<div class="row" style="align-self:center">{text(title, "titleLarge", title_src)}</div></div>')


def settings_page(fid, dev, title, title_src, description, description_src, children, clock, scroll=0.0):
    """SettingsPage (settings_page.dart:9-47): a page of its own (no tab bar): the AppBar, then a list: the description (bodyMedium; 16 dp
    sides, 8 above, 12 below; the phone's tree gives the node the padding's box), the page's own rows, 32 dp."""
    desc = (f'<div data-node="{description}" data-src="{description_src} and {SP_}:30-35" style="padding:{_px(SP["sm"])} {_px(SP["gutter"])} {_px(SP["md"])}">'
            + text(description, "bodyMedium", description_src, node=False, one_line=False) + "</div>") if description else ""
    body = (f'<div style="position:absolute;left:0;right:0;top:{_px(dev["top"])};bottom:{_px(dev["bottom"])};display:flex;flex-direction:column">'
            + app_bar(title, title_src)
            + f'<div data-scroll="the page\\u2019s ListView" style="flex:1;overflow:hidden;position:relative">'
              f'<div class="col" style="transform:translateY(-{_px(scroll)})">' + desc + children + gap(SP["xxl"]) + "</div></div></div>")
    return dc.frame(fid, body, background=tok("bg"), clock=clock, device=dev)


def settings_section(label, src):
    """SettingsSection (settings_page.dart:50-70): the words in capitals, labelMedium w700 in the accent, 1.1 letter spacing; 16 dp sides,
    24 above, 4 below. The phone's tree gives its node the padding's box, the whole width."""
    return (f'<div data-node="{label.upper()}" data-src="{src} and {SP_}:57-68" style="padding:{_px(SP["xl"])} {_px(SP["gutter"])} {_px(SP["xs"])}">'
            + text(label.upper(), "labelMedium", src, node=False, colour="accent", weight=700, extra="letter-spacing:1.1px") + "</div>")


def switch_tile(words, src, on, enabled=True):
    """SwitchListTile: 56 dp, 16 dp sides, the words in bodyLarge, Material 3's Switch (52 x 32 track; thumb 16 dp off, 24 on) on the theme's
    switchTheme (theme.dart:125-131: on, the accent track and an onAccent thumb; off, surfaceHigh and onBgMuted). One node, the whole row."""
    thumb = 24 if on else 16
    sw = (f'<div style="width:52px;height:32px;border-radius:16px;background:{tok("accent" if on else "surfaceHigh")};position:relative;flex:none">'
          f'<div style="position:absolute;top:{_px((32 - thumb) / 2)};left:{_px(52 - 4 - thumb if on else 8)};width:{_px(thumb)};height:{_px(thumb)};'
          f'border-radius:50%;background:{tok("onAccent" if on else "onBgMuted")}"></div></div>')
    return (f'<div class="row" data-node="{words}" data-src="{src}" data-enabled="{"true" if enabled else "false"}" '
            f'style="height:56px;padding:0 {_px(SP["gutter"])};flex:none">'
            + f'<div class="fx">{text(words, "bodyLarge", src, node=False)}</div>' + sw + "</div>")


def chip_row(chips, selected, src):
    """A sideways list of ChoiceChips, 52 dp tall, 16 dp sides, 8 dp apart, on the theme's chipTheme (theme.dart:78-88: surfaceHigh, the
    accent when selected, no border, a stadium, 6 dp padding and Material's 8 dp round the label in labelLarge; no check mark): 32 dp drawn,
    the tap target the row's height. It scrolls: a chip past the edge is cut there."""
    out = ""
    for i, c in enumerate(chips):
        sel = c == selected
        out += ((gap(w=SP["sm"]) if i else "")
                + f'<div data-node="{c}" data-src="{src}" style="height:52px;display:flex;align-items:center;flex:none">'
                f'<div style="height:32px;padding:0 14px;border-radius:16px;display:flex;align-items:center;background:{tok("accent" if sel else "surfaceHigh")}">'
                + text(c, "labelLarge", src, node=False, colour="onAccent" if sel else "onBg") + "</div></div>")
    return (f'<div data-scroll="the chips\\u2019 sideways ListView" style="height:52px;overflow:hidden;flex:none">'
            f'<div class="row" style="padding:0 {_px(SP["gutter"])};width:max-content">{out}</div></div>')


def eq_bands(gains, hz, on, lo=-15.0, hi=15.0):
    """The bands (equalizer_screen.dart:66-108): 16 dp sides, 300 dp, one column per band: the gain (labelSmall), a vertical Slider (the theme's,
    the track in the accent from the foot to the thumb), the centre (labelSmall); at 0.5 while the equalizer is off. The phone's tree merges
    the words into one node over the whole width, and each slider gives its value node, 48 dp square on the thumb."""
    words = "\n".join(f"{'+' if g >= 0 else ''}{g:.0f}\n{h}" for g, h in zip(gains, hz))
    cols = ""
    for g, h in zip(gains, hz):
        f = (g - lo) / (hi - lo)
        cols += ('<div class="col fx" style="align-items:center;position:relative">'
                 + text(f"{'+' if g >= 0 else ''}{g:.0f}", "labelSmall", f"{EQ}:76-78", node=False)
                 + f'<div style="flex:1;position:relative;width:32px">'
                   f'<div style="position:absolute;left:14px;width:4px;top:16px;bottom:16px;border-radius:2px;background:{tok("onBgFaint", 0.35)}"></div>'
                   f'<div style="position:absolute;left:14px;width:4px;bottom:16px;height:calc((100% - 32px) * {f:.4f});border-radius:2px;background:{tok("accent")}"></div>'
                   f'<div style="position:absolute;left:10px;bottom:calc(16px + (100% - 32px) * {f:.4f} - 6px);width:12px;height:12px;border-radius:6px;background:{tok("onBg")}"></div>'
                   f'<div data-node="{round(f * 100)}%" data-src="{EQ}:82-96 (the Slider\\u2019s own value; its words are Flutter\\u2019s)" '
                   f'style="position:absolute;left:-8px;bottom:calc(16px + (100% - 32px) * {f:.4f} - 24px);width:48px;height:48px"></div></div>'
                 + text(h, "labelSmall", f"{EQ}:99-101", node=False) + "</div>")
    return (f'<div data-node="{words}" data-src="{EQ}:66-108" style="padding:0 {_px(SP["gutter"])};height:300px;display:flex;opacity:{1 if on else 0.5}">'
            + cols + "</div>")


def text_button_icon(words, icon_name, src):
    """TextButton.icon: 48 dp tall (40 drawn), 12 dp before the 18 dp icon, 8 dp, the words in labelLarge, 16 dp after; the accent."""
    return (f'<div data-node="{words}" data-src="{src}" style="height:48px;display:flex;align-items:center;align-self:flex-start">'
            f'<div class="row" style="height:40px;padding:0 16px 0 12px">' + icon(icon_name, 18, "accent") + gap(w=SP["sm"])
            + text(words, "labelLarge", src, node=False, colour="accent") + "</div></div>")


def equalizer(fid, dev, on, preset, gains, clock):
    hz = ["60 Hz", "230 Hz", "910 Hz", "3.6 kHz", "14 kHz"]
    rows = (switch_tile("Equalizer", f"{EQ}:40", on)
            + settings_section("Presets", f"{EQ}:44")
            + chip_row(["Flat", "Bass boost", "Bass reducer", "Treble boost"], preset, "app/lib/domain/eq_presets.dart:19-24")
            + settings_section("Bands", f"{EQ}:62")
            + eq_bands(gains, hz, on)
            + f'<div class="col" style="padding:{_px(SP["gutter"])}">' + text_button_icon("Reset to flat", "restart_alt_rounded", f"{EQ}:114-119") + "</div>")
    return settings_page(fid, dev, "Equalizer", f"{EQ}:36", "Shape the sound. Changes apply to everything you play.", f"{EQ}:37", rows, clock)


def sleep_sheet(bottom, remaining=None, end_of_song=False):
    """_SleepSheet (sleep_timer_sheet.dart:41-100): “Sleep timer” (titleLarge; 16 dp above, 8 below), while a timer runs “Music stops in …”
    (bodyMedium), then 5 to 60 minutes and End of this song (56 dp ListTiles, words only; the chosen end of song with a check in the
    accent), Turn off while a timer runs, 12 dp."""
    def opt(w, src, sel=False):
        return (f'<div class="row" data-node="{w}" data-src="{src}" style="height:56px;padding:0 {_px(SP["gutter"])} 0 {_px(SP["gutter"])};flex:none">'
                + f'<div class="fx">{text(w, "bodyLarge", src, node=False)}</div>' + (icon("check_rounded", 24, "accent") if sel else "") + "</div>")
    on = remaining is not None or end_of_song
    inner = (f'<div class="row" style="padding:{_px(SP["lg"])} {_px(SP["gutter"])} {_px(SP["sm"])};flex:none">' + text("Sleep timer", "titleLarge", f"{ST}:70") + "</div>"
             + (f'<div class="row" style="padding:0 {_px(SP["gutter"])};flex:none">'
                + text(f"Music stops in {'End of song' if end_of_song else remaining}.", "bodyMedium", f"{ST}:76 and {ST}:20-31") + "</div>" if on else "")
             + "".join(opt(f"{m} minutes", f"{ST}:82") for m in (5, 10, 15, 30, 45, 60))
             + opt("End of this song", f"{ST}:87", end_of_song)
             + (opt("Turn off", f"{ST}:92") if on else "") + gap(SP["md"]))
    return _auto_sheet(inner, bottom, f"{ST}:34-39")


# ------------------------------------------------------------------ Lyrics (S-32)
LS = "app/lib/features/player/lyrics_screen.dart"
LYRIC_SIZE = 28.0   # _LyricsBody's size (lyrics_screen.dart:409), before settings.lyricsTextScale


def _white(op):
    return f"color-mix(in srgb, rgb(255 255 255) {op * 100:g}%, transparent)"


def lyric_line(words, i, active):
    """One item of _LyricsBody's list (lyrics_screen.dart:428-487): Figtree w800 at 28 dp, height 1.18, 10 dp above and below; a synced song's
    active line in white, a past one at 0.42, a future one at 0.62; a blank line is a 1.1 x 28 dp box holding “• • •” (19.6 dp, 4 dp apart, 0.4).
    The node is the whole item, as the phone's tree gives it (the words are the line's)."""
    if not words:
        return (f'<div data-node="• • •" data-src="{LS}:449-465" style="height:{_px(LYRIC_SIZE * 1.1)};display:flex;align-items:center">'
                f'<span style="font:400 {_px(LYRIC_SIZE * 0.7)}/1 Figtree;letter-spacing:4px;{_white(0.4)}">• • •</span></div>')
    op = 1.0 if i == active else (0.42 if i < active else 0.62)
    w = dc._html.escape(words)
    return (f'<div data-node="{w}" data-src="{LS}:466-486" style="padding:{_px(SP["sm"] + 2)} 0">'
            f'<span style="display:block;font-family:Figtree;font-weight:800;font-size:{_px(LYRIC_SIZE)};line-height:1.18;letter-spacing:0;'
            f'{_white(op)}">{w}</span></div>')


def lyrics(fid, dev, song, artist, album, lines, active, position, duration, fraction, playing, clock, scroll):
    """LyricsScreen (lyrics_screen.dart:180-271): the backdrop of the song's cover, the 72 dp header (Close lyrics, the title and artist), the
    list of lines (24 dp sides, the first line 20% of the screen down, 55% under the last, clipped, 48 dp fade at its top), and the controls
    (the Scrubber, then Previous, the 64 dp Play, Next; 12 dp sides, 8 above, 16 below). scroll: dp the list is scrolled, read from the dump."""
    W, H = dev["w"], dev["h"]
    tint = backdrop(album)
    header = (f'<div class="row" style="padding:{_px(SP["sm"])} {_px(SP["lg"])} {_px(SP["lg"])} {_px(SP["sm"])};flex:none;'
              f'background:linear-gradient(to bottom,rgb(0 0 0 / .35),transparent)">'
              + icon_button("keyboard_arrow_down_rounded", "Close lyrics", f"{LS}:302-306", size=32)
              + '<div class="col fx" style="min-width:0">'
              + text(song, "titleMedium", f"{LS}:311-314", node=False)
              + text(artist, "bodyMedium", f"{LS}:315-318", node=False) + "</div></div>")
    lines_html = "".join(lyric_line(w, i, active) for i, w in enumerate(lines))
    inner = (f'<div class="col" style="padding:{_px(H * 0.20)} {_px(SP["xl"])} {_px(H * 0.55)};transform:translateY(-{_px(scroll)})">'
             + lines_html + "</div>")
    viewport = (f'<div data-scroll="the lyrics list" style="position:relative;flex:1;overflow:hidden">{inner}</div>')
    fade = (f'<div style="position:absolute;left:0;right:0;top:0;height:48px;pointer-events:none;'
            f'background:linear-gradient(to bottom,{tint},transparent)"></div>')
    # Scrubber (scrubber.dart:37-73): the Slider is 32 dp tall, its track 16 dp in from each end, 4 dp thick; the thumb 12 dp; the value node
    # is the Slider's own 48 dp box on the thumb, 8 dp above the slider's top. Under it the two times (bodySmall), 16 dp in from the sides.
    slider_w = W - 2 * SP["md"]
    thumb_x = 16 + (slider_w - 32) * fraction
    slider = (f'<div style="position:relative;height:32px;flex:none">'
              f'<div style="position:absolute;left:{_px(thumb_x)};right:16px;top:14px;height:4px;border-radius:2px;background:{tok("onBgFaint", 0.35)}"></div>'
              f'<div style="position:absolute;left:16px;width:{_px(thumb_x - 16)};top:14px;height:4px;border-radius:2px;background:{tok("onBg")}"></div>'
              f'<div data-part="thumb" style="position:absolute;left:{_px(thumb_x - 6)};top:10px;width:12px;height:12px;border-radius:6px;background:{tok("onBg")}"></div>'
              f'<div data-node="{round(fraction * 100)}%" data-src="{SC}:51-58 (the Slider\'s own value; its words are Flutter\'s)" '
              f'style="position:absolute;left:{_px(thumb_x - 24)};top:-8px;width:48px;height:48px"></div></div>')
    times = (f'<div class="row" style="justify-content:space-between;padding:0 {_px(SP["lg"])};flex:none">'
             + text(position, "bodySmall", f"{SC}:67", node=False) + text(duration, "bodySmall", f"{SC}:68", node=False) + "</div>")
    play = (f'<div data-src="{LS}:360-364" style="width:64px;height:64px;border-radius:32px;background:{tok("accent")};display:flex;'
            f'align-items:center;justify-content:center;flex:none">' + icon("pause_rounded" if playing else "play_arrow_rounded", 64 * 0.6, "onAccent") + "</div>")
    transport = ('<div class="row" style="justify-content:center;height:64px;flex:none">'
                 + icon_button("skip_previous_rounded", "Previous", f"{LS}:353-358", size=40) + gap(w=SP["lg"]) + play + gap(w=SP["lg"])
                 + icon_button("skip_next_rounded", "Next", f"{LS}:366-371", size=40) + "</div>")
    controls = (f'<div style="padding:{_px(SP["sm"])} {_px(SP["md"])} {_px(SP["lg"])};flex:none">' + slider + times + transport + "</div>")
    body = (f'<div style="position:absolute;left:0;right:0;top:{_px(dev["top"])};bottom:{_px(dev["bottom"])};display:flex;flex-direction:column">'
            + header + f'<div style="position:relative;flex:1;display:flex;flex-direction:column;min-height:0">{viewport}{fade}</div>' + controls + "</div>")
    # The phone's tree gives one merged button over the whole window (the slider's words, the song, the times and Play are its own):
    # drawn as large as the window, transparent, so the node check meets it.
    merged = (f'<div data-node="{position} of {duration}, {song}" data-src="{SC}:39-41 and {LS}:200-334" '
              f'style="position:absolute;left:0;right:0;top:0;bottom:{_px(dev["bottom"])};pointer-events:none"></div>')
    # the app's gradient: tint at the top to Color.lerp(tint, bg, 0.65) at the foot (lyrics_screen.dart:190-194); the stop past the frame's
    # foot is that 0.65 (100 / 153.85), written as a stop so the two colours stay the app's own
    bg = f"linear-gradient(to bottom,{tint} 0%,{tok('bg')} 153.85%)"
    return dc.frame(fid, body + merged, background=bg, clock=clock, device=dev)


# ------------------------------------------------------------------ Devices sheet (S-36)
def devices_sheet(dev):
    """DevicesSheet (output_row.dart:69-140) in showEncoreSheet: “Play on” (titleLarge, 16 dp sides, 16 above, 8 below), THIS PHONE and the
    tile of where the sound goes now (a check in the accent), the tile that opens Android's list, the line, YOUR OTHER DEVICES and the tile
    that says playing elsewhere is not built, 12 dp. A ListTile: 16 dp sides, the 24 dp leading icon, 16 dp, the words; 8 dp above and below,
    at least 72 dp tall (the dump's heights)."""
    def tile(icon_name, title, subtitle, src, trailing="", title_colour=None, icon_colour="onBg", enabled=True):
        return (f'<div class="row" data-node="{title}" data-src="{src}" style="min-height:72px;padding:{_px(SP["sm"])} {_px(SP["gutter"])};'
                f'flex:none;box-sizing:border-box{"" if enabled else ";opacity:.38"}">'
                + icon(icon_name, 24, icon_colour) + gap(w=SP["lg"])
                + '<div class="col fx" style="min-width:0">' + text(title, "bodyLarge", src, node=False, colour=title_colour)
                + text(subtitle, "bodyMedium", src, node=False, one_line=False, colour="onBgMuted") + "</div>" + trailing + "</div>")
    section = lambda w, src, top: (f'<div style="padding:{_px(top)} {_px(SP["gutter"])} {_px(SP["xs"])};line-height:0">'
                                   + text(w, "labelSmall", src, colour="onBgMuted", one_line=False) + "</div>")
    inner = (f'<div style="padding:{_px(SP["lg"])} {_px(SP["gutter"])} {_px(SP["sm"])};line-height:0">'
             + text("Play on", "titleLarge", f"{OR}:86", one_line=False) + "</div>"
             + section("THIS PHONE", f"{OR}:91-92", SP["sm"])
             + tile("speaker_phone_outlined", "This phone", "The sound is playing here", f"{OR}:94-103 and {AO}:18-19",
                    trailing=icon("check_rounded", 24, "accent"), title_colour="accent", icon_colour="accent")
             + tile("swap_horiz_rounded", "Choose another sound output",
                    "Opens Android's own list (speaker, headphones, Bluetooth). It changes the sound of the whole phone, not only Encore.",
                    f"{OR}:104-119")
             + f'<div style="height:{_px(SP["xl"])};display:flex;align-items:center"><div style="height:1px;width:100%;background:{tok("outline")}"></div></div>'
             + section("YOUR OTHER DEVICES", f"{OR}:121-125", 0)
             + tile("devices_other_outlined", "Another phone or a browser", "Playing on your other devices from here is not built yet.",
                    f"{OR}:127-134", icon_colour="onBgMuted", enabled=False)
             + gap(SP["md"]))
    return _auto_sheet(inner, dev["bottom"], f"{ES}:16-23 and {OR}:62-65")
