"""design-plr.html: the player (PLR) in the design set of D-86, the pilot area.

    python design_plr.py      (from gen/): writes the page and lints it; exit 1 on any hole

Screens (the coverage page gives them to PLR): S-30 mini player, S-31 Now playing, S-32 Lyrics, S-33 Queue, S-34 song menu and Add to playlist,
S-35 Sleep timer and Equalizer, S-36 Devices, S-37 Share, S-94 lock screen, notification and car; and the home-screen widget of REQ-PLR-17,
which has no inventory row. The built code named here was read on 10 Dec 2026 (path:line); nothing was run: no emulator, no server.
"""
import design_common as dc
from design_common import Area, K, own, old, reqdr, na, dphone, dshort, cov, trow, head, top, mini, strip, line, snack, dsheet, chip, browser, pbar
from gen import pin as P

NP = "a-cover-led.html"                          # old frames of Now playing and the queue
PT = "screens-player-together-and-more.html"     # old frames of lyrics, the song menu, the tools, devices, share
FR = "screens-first-run-and-settings.html"       # old frames of the lock screen and the notification
SP_Q1 = '<a href="https://support.spotify.com/sa-en/article/play-queue/">support.spotify.com, “Play queue”</a>'
SP_Q2 = '<a href="https://community.spotify.com/forum/en/kb/articles/807-how-does-the-play-queue-work">community.spotify.com FAQ 807, “How does the play queue work”</a>'

A = Area("PLR", "the player",
         "Every screen of the player rated against the fixed list, every state of the inventory given a target at the phone’s size (C, 360 dp) and, "
         "where the screen has one, the browser’s (X, 880 dp), and what the built app must change to match. Drawn from the code (read 10 Dec 2026), "
         "the pictures of the atlas and the cards of req-plr.html; nothing was run.")

_n = [0]


def nid():
    _n[0] += 1
    return f"DPLR-{_n[0]}"


def D(html_, caption, pins, sid, wide=False):
    return A.drawing(nid(), html_, caption, pins, sid, wide)


# ------------------------------------------------------------------ cards this design needs (proposed; no id)
N_RING = "Play/pause stays while a song loads"
N_LYR = "Lyrics say offline; none is not a button"
N_CLEAR = "Clear queue clears only what the person added"
N_SHARE_OFF = "Share while offline"
N_SHARE_WHAT = "What Share sends"
N_DEVICES = "Other devices in Play on"
N_WIDGET = "The widget’s words"

A.need(N_RING, "While a song loads or buffers, the play/pause button of the mini player and of Now playing shall stay in its place and work "
       "(a press pauses, or cancels the start), with a ring around it that shows the wait.",
       "Today a spinner takes the button’s place (mini_player.dart:113-121, now_playing_screen.dart:452-459), so nothing can be pressed while a song "
       "starts; REQ-PLR-04 names the buffering state but not what the button does in it.", ["S-30", "S-31"])
A.need(N_LYR, "When the phone is offline and a song’s lyrics are not on the phone, the Lyrics card and the Lyrics page shall say “You’re offline. Lyrics "
       "come back when you reconnect.”; when a song has no lyrics, the card shall read as a note (no share icon, no open icon) and a press on it shall do nothing.",
       "Today an error, offline included, shows “No lyrics for this song” and “We looked on your server and online.” (lyrics_screen.dart:214, :500-501), "
       "which is not true offline; the card already ignores a press when there are none (now_playing_screen.dart:630) but keeps the look of a button: "
       "the fault the lead named.", ["S-31", "S-32"])
A.need(N_CLEAR, "The queue shall keep the songs the person added (Next in queue) apart from the list’s own songs (Next from &lt;list&gt;); Clear queue, at the "
       "head of Next in queue, shall remove only the songs the person added.",
       "REQ-PLR-07 names the sections, not what Clear removes; the built queue has no mark for a song the person added (queue_model.dart:319 puts it "
       "after the song playing) and Clear empties all of Next up (queue_sheet.dart:77-81).", ["S-33"])
A.need(N_SHARE_OFF, "When the phone is offline, Share shall send the title and the artist without a link and say once: “You’re offline, so the song "
       "is shared without its link.”", "The link of REQ-SOC-24 is made by the server; nothing says what Share does without it.", ["S-37"])
A.need(N_SHARE_WHAT, "Share shall send “&lt;title&gt; by &lt;artist&gt;” and the Encore link of REQ-SOC-24, and no address of another company’s service.",
       "Today it sends a music.youtube.com address when the song has one (share_text.dart:9-16); REQ-SOC-24 asks for a link that opens in Encore; "
       "whether that link replaces the other address is a product choice that no card makes.", ["S-37", "S-34"])
A.need(N_DEVICES, "Once other devices are built (P4-07), Play on shall list the person’s other signed-in devices under Your other devices, each Ready "
       "or with one sentence when it does not answer (“Open Encore on the tablet to play there.”, “Last seen 2:10 pm”), a tap moving the music there at "
       "the same second, and Play here on this phone while another one plays.",
       "REQ-PLR-10 keeps today’s words and says the other devices are not built; the old frames of S-36 draw them, and only docs/13 section 2 "
       "describes them, in prose.", ["S-36"])
A.need(N_WIDGET, "The widget shall say “Nothing playing. Tap to choose music.” when nothing plays, “You’re offline. Downloaded music still plays.” "
       "when the phone is offline, and “Open Encore once to use this widget.” before the app was ever opened.",
       "REQ-PLR-17 asks for words in these three cases and gives none.", ["home-screen widget"])

# ------------------------------------------------------------------ shared pieces of the drawings
LIB_ROWS = [("Liked Songs", "Playlist · 312 songs", 1, "♥"), ("Road trip", "Playlist · 42 songs", 2, "RT"), ("Slow Light", "Album · Marlow Park", 0, "SL"),
            ("Late night", "Playlist · 31 songs", 3, "LN"), ("Ferris Lane", "Artist", 4, "FL"), ("Gym", "Playlist · 20 songs", 5, "GY")]


def library(n=6, pins=None):
    pins = pins or {}
    rows = "".join(trow(a, b, t, lab, end="", pinhtml=pins.get(i, "")) for i, (a, b, t, lab) in enumerate(LIB_ROWS[:n]))
    chips = '<div style="display:flex;gap:8px;padding:4px 16px 8px">' + chip("Playlists") + chip("Albums") + chip("Artists") + "</div>"
    return top("Your Library", left=cov("Y", 6, 32), right="＋") + chips + rows


def np_top(source="Slow Light", pinhtml=""):
    return top(center=f'<span class="c"><span class="ov">PLAYING FROM</span><br><b>{source}</b></span>', left="⌄", right="⋮", pinhtml=pinhtml)


def np_title(title="Dawn Signal", artist="Marlow Park", pinhtml="", heart="♡"):
    return (f'<div style="display:flex;align-items:center;gap:8px;margin-top:6px;position:relative">{pinhtml}<div style="flex:1">'
            f'<div style="font-size:20px;font-weight:800">{title}</div><div style="color:var(--t-on-muted);font-size:14px">{artist}</div></div>'
            f'<span class="dz-ib">{heart}</span></div>')


def np_scrub(at="1:12", end="3:41", frac=32, wait=False, pinhtml=""):
    cls = "dz-scrub wait" if wait else "dz-scrub"
    return (f'<div class="{cls}">{pinhtml}<i style="width:{frac}%"></i><b style="left:calc({frac}% - 7px)"></b></div>'
            f'<div class="dz-times"><span>{at}</span><span>{end}</span></div>')


def np_transport(state="playing", ring=False, next_off=False, shuffle="", pinhtml="", play_pin=""):
    icon = "⏸" if state == "playing" else "▶"
    nxt = "dz-ib off" if next_off else "dz-ib"
    sh = f'<span class="dz-ib sm {shuffle}">⤮</span>'
    return (f'<div class="dz-tr" style="margin-top:8px">{pinhtml}{sh}<span class="dz-ib" style="font-size:22px">⏮</span>'
            f'<span class="dz-play{" ring" if ring else ""}">{play_pin}{icon}</span><span class="{nxt}" style="font-size:22px">⏭</span>'
            f'<span class="dz-ib sm">⟲</span></div>')


def np_bottom(chip_text="▭ This phone", pinhtml=""):
    return (f'<div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px;position:relative">{pinhtml}'
            f'{chip(chip_text, "on")}<span style="display:flex"><span class="dz-ib sm">⇧</span><span class="dz-ib sm">☰</span></span></div>')


LYR_LINES = ["We left the lights on low", "and the morning found us", "still counting passing cars", "on the long road home"]


def lyr_card(kind="lines", pins=None, mt=16):
    pins = pins or {}
    p_ = pins.get
    if kind == "lines":
        hd = (f'<div class="hd"><span>Lyrics</span><span style="display:flex;align-items:center">'
              f'<span class="dz-ib sm" style="position:relative">{p_("share", "")}⇧</span><span class="dz-ib sm">⤢</span></span></div>')
        body = f'<div class="ln">{LYR_LINES[0]}</div>' + "".join(f'<div class="ln soft">{t}</div>' for t in LYR_LINES[1:])
    elif kind == "looking":
        hd = '<div class="hd"><span>Lyrics</span></div>'
        body = '<div class="note">Looking for lyrics…</div><div class="dz-skel" style="width:80%;background:var(--t-outline)"></div><div class="dz-skel" style="width:60%;background:var(--t-outline)"></div>'
    elif kind == "none":
        hd = '<div class="hd" style="color:var(--t-on-muted)"><span>Lyrics</span></div>'
        body = '<div class="note">No lyrics for this song</div>'
    else:
        hd = '<div class="hd" style="color:var(--t-on-muted)"><span>Lyrics</span></div>'
        body = '<div class="note">You’re offline. Lyrics come back when you reconnect.</div>'
    return f'<div class="dz-lyr" style="margin-top:{mt}px">{p_("card", "")}{hd}{body}</div>'


def bottom_stack(*above_mini, mini_html=None, tabs_at=2):
    return "".join(above_mini) + (mini_html or "")


def mini_frame(mini_html, above="", snack_html="", rows=3, pins_rows=None, h=372, caption_rows=None):
    """The foot of a tab page at C: two or three rows of the library, then what sits above the mini player, the mini player, the tab bar, the three-button bar."""
    body = library(rows, pins_rows)[0:0] + "".join(trow(a, b, t, lab, end="") for a, b, t, lab in LIB_ROWS[:rows]) + snack_html
    return dphone(body, bottom=above + mini_html, tabs_at=2, h=h)


R_TODAY = "read 10 Dec 2026"

# ================================================================== S-30 the mini player
S = "S-30"
A.rate(S, "REDESIGN", "Drawn on this page, every state: no frame of the old design files is labelled S-30, and the built mini player shows only a spinner or play/pause.",
       reasons=[
           ("NEVER", "No frame of the old design files is labelled S-30 (the five files of atlas.FILES); the only picture is the built one, "
                     "<code>S-30--emu-mini-player-on-album</code>, playing. The state table of req-plr.html calls the states of S-30 linked: they are not."),
           ("STATES", "The built mini player reads only isLoading and isPlaying (mini_player.dart:113-131): buffering and waiting for the server both show a "
                      "20 dp spinner in the button’s place; waiting and cannot play are said only in a snackbar that goes (app/lib/app/app.dart:82-88)."),
           ("WRONG", "REQ-PLR-01 is WRONG: a player that did not start says “Playback is not available right now. Close the app and open it again.” "
                     "(deferred_playback_facade.dart:55), a dead end in the mini player’s place."),
           ("RULE", "The line’s track is <code>Colors.white</code> at 15 % (mini_player.dart:164), not a colour token."),
       ],
       checked="the text scale is clamped to 1.2 in the mini player (mini_player.dart:74-75), which keeps its 56 dp height; whether the 0.85 to 2.0 rule "
               "allows a clamp is a question for the lead, so it is not used as a reason (listed under Existing drawings and cards this page contradicts).")
for cite, words in [
    ("app/lib/features/player/mini_player.dart:113-121", "Keep the play/pause button while a song loads, with a ring around it (@d3@); the spinner goes. See the proposed card “" + N_RING + "”."),
    ("app/lib/features/player/mini_player.dart:164", "The track of the line takes the theme’s onBg at 15 %, not <code>Colors.white</code>."),
    ("app/lib/features/player/mini_player.dart:95-104", "While the engine waits (“Waiting for your server.”, playback_engine.dart:1499) the second line says it in the warning colour and the line is dashed (@d4@), as the scrubber already does (scrubber.dart:42-49); it stays until the song plays again."),
    ("app/lib/features/player/mini_player.dart:41-52", "Give the swipe that skips a TalkBack and Switch Access action “Next song” (REQ-NFR-27); nothing is added on the screen."),
    ("app/lib/features/player/deferred_playback_facade.dart:55", "Replace the sentence with the line of @d9@: “The player did not start”, “Your music is still here.”, Try again (REQ-PLR-01, 02)."),
]:
    A.change(S, cite, words)

d1 = D(dphone(library(6, {5: P(3, "left:6px;bottom:-6px")}) + '<div style="height:8px"></div>',
              bottom=mini("Dawn Signal", "Marlow Park", "playing", 0, pinhtml=P(1, "left:-6px;top:-6px")) .replace('<span class="dz-ib">⏸</span>', f'<span class="dz-ib">{P(2, "right:-4px;top:-6px")}⏸</span>'),
              tabs_at=2).replace('<div class="dz-nav3">', f'<div class="dz-nav3">{P(4, "left:8px;top:-8px")}'),
       "Mini player, playing, over Your Library (C)",
       [(1, "The mini player: cover, title, artist and play/pause on the colour of the cover; a press opens Now playing, a swipe up too, a swipe sideways skips. REQ-PLR-04"),
        (2, "Play/pause, a 48 dp target, the same button in every state: it is never replaced by a spinner. REQ-NFR-24, REQ-PLR-04"),
        (3, "The list ends with room for the mini player and the tab bar, so its last row can be scrolled clear. REQ-VIS-07"),
        (4, "The mini player and the tab bar sit above the phone’s three-button bar, the bar’s space given from one place in the app; for TalkBack the skip is an action, “Next song”. REQ-NFR-22, REQ-NFR-26, REQ-NFR-27")], S)
d2 = D(mini_frame(mini("Dawn Signal", "Marlow Park", "paused", 0, pinhtml=P(1, "right:52px;top:-6px")), rows=2, h=330),
       "Mini player, paused (C, the foot of the page)",
       [(1, "Paused: the button shows Play, the line keeps the place. REQ-PLR-04")], S)
d3 = D(mini_frame(mini("Dawn Signal", "Marlow Park", "buffer", 0, pinhtml=P(1, "right:52px;top:-6px")), rows=2, h=330),
       "Mini player, buffering (C)",
       [(1, "Buffering: the button stays where it is and can be pressed; a ring around it shows the wait. No spinner takes its place. REQ-PLR-04, REQ-NFR-18 (proposed card: " + N_RING + ")")], S)
d4 = D(mini_frame(mini("Dawn Signal", "Waiting for your server.", "waiting", 0, sub_cls="warn", pinhtml=P(1, "left:200px;top:-8px")).replace('<div class="ln wait">', f'<div class="ln wait" style="position:relative">{P(2, "right:6px;top:-10px")}'), rows=2, h=330),
       "Mini player, waiting for the server (C)",
       [(1, "The engine’s sentence, “Waiting for your server.” (playback_engine.dart:1499), in the warning colour on the second line, for as long as the wait lasts; the song carries on from its place by itself. REQ-PLR-04, REQ-NFR-14"),
        (2, "The line is dashed in the warning colour, as the scrubber of Now playing is when it waits. REQ-PLR-04")], S)
d5 = D(mini_frame(mini("Quiet Harbor", "Marlow Park", "playing", 2), snack_html=snack("Couldn’t play Low Tide", pinhtml=P(1, "right:-6px;top:-8px")), rows=3, h=372),
       "Mini player, a song that cannot play (C)",
       [(1, "One sentence, the engine’s words (“Couldn’t play &lt;title&gt;”, with the reason when there is one: playback_engine.dart:2071-2075), in a snackbar above the mini player; the next song plays. When several fail in a row: “Playback stopped: several tracks in a row failed. Check your connection.” and the mini player stays paused on the song, Play trying again. REQ-PLR-04, REQ-NFR-14")], S)
d6 = D(mini_frame(mini("Dawn Signal", "Marlow Park", "paused", 0), above=line("Playing on Living room TV", "Play here", icon="▭", pinhtml=P(1, "right:-4px;top:-8px")), rows=2, h=380),
       "Mini player, another device plays (C)",
       [(1, "The built line above the mini player, “Playing on &lt;device&gt;” and Play here (playing_elsewhere_bar.dart:32; in a Jam, “Your Jam is on &lt;device&gt;” and Open Jam, :27). REQ-PLR-04, REQ-PLR-10")], S)
d7 = D(mini_frame(mini("Dawn Signal", "Marlow Park", "playing", 0), above=strip("You’re offline. Downloaded music still plays.", pinhtml=P(1, "right:44px;top:-8px")), rows=2, h=372),
       "Mini player with the connection strip, offline (C)",
       [(1, "The connection strip in the place the shell gives it today, above the mini player (app/lib/app/shell.dart:46): offline “You’re offline. Downloaded music still plays.” or “… Nothing can play until you reconnect.” (connection_banner.dart:42-44); when the server does not answer, “Can’t reach your server.” (:53); a cross, gone after 5 s, no Try again. REQ-ONB-06, REQ-PLR-04")], S)
d8 = D(mini_frame(mini("Dawn Signal", "Marlow Park", "playing", 0), above=line("Nearby speaker · 4 phones", "Open", icon="◎", pinhtml=P(1, "right:-4px;top:-8px")), rows=2, h=380),
       "Mini player while a nearby speaker runs (C)",
       [(1, "One line naming the group and its number of phones; Open goes to S-55. Nothing about it on Home. REQ-GRP-01")], S)
fail_line = ('<div class="dz-card" style="margin:0 8px 6px;display:flex;align-items:center;gap:10px;padding:10px 6px 10px 14px">'
             f'{P(1, "left:-6px;top:-8px")}<div style="flex:1"><div style="font-weight:700">The player did not start</div>'
             '<div style="color:var(--t-on-muted);font-size:12px">Your music is still here.</div></div>'
             f'<span class="dz-chip on" style="min-height:40px;position:relative">{P(2, "right:-6px;top:-10px")}Try again</span></div>')
d9 = D(dphone(library(6), bottom=fail_line, tabs_at=2),
       "The player did not start, in the mini player’s place (C; the words of PL-1, redrawn in the tokens)",
       [(1, "One calm sentence where the mini player stands; the songs and the playlists stay. REQ-PLR-01, REQ-PLR-03"),
        (2, "Try again restarts the player without closing the app, after three tries of its own one second apart. REQ-PLR-02")], S)

# X: the bar across the bottom of a window, and its states
x_lib = ('<div style="font-size:22px;font-weight:800;margin-bottom:12px">Your Library</div>'
         + "".join(f'<div class="dz-row" style="padding:4px 0;min-height:52px">{cov(lab, t, 40)}<div class="tx"><div class="a">{a}</div><div class="b">{b}</div></div></div>'
                   for a, b, t, lab in LIB_ROWS[:5]))
x1 = D(browser("encore · Your Library", x_lib, side_on="Your Library", bar=pbar(pinhtml=P(1, "left:-6px;top:-8px")).replace('<span>🔈︎ ▬▬</span>', f'<span style="position:relative">{P(3, "right:-6px;top:-12px")}🔈︎ ▬▬</span>'))
       .replace('<div class="side">', f'<div class="side" style="position:relative">{P(2, "right:-6px;top:4px")}'),
       "The mini player at X: the player bar of a window, playing (X, 880 dp)",
       [(1, "The mini player and the transport become one bar across the bottom: the song, its heart, shuffle, previous, play, next, repeat and the place. REQ-CLT-09"),
        (2, "The tab bar becomes the side list. REQ-CLT-09"),
        (3, "Lyrics, queue and the volume at the right of the bar. REQ-CLT-09, REQ-CLT-02")], S, wide=True)


def xrow(tag, inner):
    return f'<div class="dz-tag" style="padding:10px 16px 4px">{tag}</div>{inner}'


x2 = D('<div class="dzb"><div class="bar"><i></i><i></i><i></i><span class="url">encore · the player bar, state by state</span></div>'
       + xrow("paused", pbar(state="paused", pinhtml=P(1, "left:-6px;top:-8px")))
       + xrow("buffering", pbar().replace('<span class="pp">⏸</span>', '<span class="pp" style="box-shadow:0 0 0 3px var(--t-surface),0 0 0 5px var(--t-on-muted)">⏸</span>').replace('<div class="pbar">', f'<div class="pbar">{P(2, "left:-6px;top:-8px")}', 1))
       + xrow("waiting for the server", pbar(artist='<span style="color:var(--t-warning)">Waiting for your server.</span>', wait=True, pinhtml=P(3, "left:-6px;top:-8px")))
       + xrow("a song that cannot play", f'<div style="position:relative;height:58px"><div class="dz-snack" style="left:16px;right:auto;width:300px">{P(4, "right:-6px;top:-8px")}<span>Couldn’t play Low Tide</span></div></div>' + pbar("Quiet Harbor", tint=2))
       + xrow("another device plays", f'<div class="elsewhere" style="position:relative">{P(5, "left:4px;top:-8px")}Playing on Living room TV · Play here</div>' + pbar(state="paused"))
       + xrow("the connection strip", f'<div class="strip" style="position:relative">{P(6, "right:6px;top:-8px")}<span class="ic">☁</span>You’re offline. Downloaded music still plays.<span style="margin-left:auto">✕</span></div>' + pbar())
       + xrow("ended", pbar("Last Light", state="paused", tint=3).replace("<span>0:04</span>", "<span>0:00</span>").replace("<span>⏭</span>", f'<span style="color:var(--t-on-faint);position:relative">{P(7, "right:-14px;top:-12px")}⏭</span>'))
       + "</div>",
       "The player bar at X, state by state (X; the transport of Now playing at X changes the same way)",
       [(1, "Paused: Play, the place kept. REQ-PLR-04, REQ-CLT-09"),
        (2, "Buffering: the button stays and can be pressed, a ring shows the wait. REQ-PLR-04 (proposed card: " + N_RING + ")"),
        (3, "Waiting for the server: the sentence in the artist’s place, the line dashed in the warning colour. REQ-PLR-04, REQ-NFR-14"),
        (4, "Cannot play: the toast at the bottom left, above the bar; the next song plays. REQ-CLT-09, REQ-NFR-14"),
        (5, "Another device plays: one line above the bar, with Play here. REQ-PLR-04"),
        (6, "The connection strip, over the page, with its cross. REQ-ONB-06"),
        (7, "Ended: the list’s last song at 0:00, paused, Next grey; Play starts the list over (playback_engine.dart:1052-1057); with autoplay on the list goes on instead. REQ-SET-03")], S, wide=True)

for st, c, x, note in [
    ("playing", d1, x1, ""),
    ("paused", d2, x2, ""),
    ("B", d3, x2, ""),
    ("waiting for the server", d4, x2, ""),
    ("cannot play", d5, x2, ""),
    ("another device plays", d6, x2, ""),
    ("the connection strip O/U", d7, x2, "U: the same strip, “Can’t reach your server.”"),
]:
    A.state(S, st, C=own(c), X=own(x), note=note)
A.state(S, "a nearby speaker runs", C=own(d8), X=na("a browser cannot join a nearby speaker: the group runs between phones over a nearby link (REQ-GRP-01, S-55 is C only)"), card="REQ-GRP-01")
A.state(S, "the player did not start", C=own(d9), X=na("the browser client plays through the browser’s own audio and has no player service that can fail to start; a song that fails there is the toast of @x2@"), card="REQ-PLR-01")
A.state(S, "the player is starting", C=reqdr("req-plr.html", "PL-3"), X=na("as for the player that did not start: the browser has no separate player to start, so the bar appears with the first song"), card="REQ-PLR-03",
        note="PL-3 is kept: the lists are there from the phone; nothing is shown in the mini player’s place until there is something to play, and nothing spins.")

# ================================================================== S-31 Now playing
S = "S-31"
A.rate(S, "KEEP+", "The old frame <code>np/playing</code> (a-cover-led.html) is the target for playing, at C and at X: it is the built arrangement and REQ-PLR-05’s. "
       "The other states are drawn here: the old frames for them are missing, say Try again in the strip, or contradict what the app does.",
       reasons=[
           ("STATES", "paused, B, ended and a Jam song have no frame (the old frames are playing, cannot, lyrics, other, shuffle, smart, two, waiting); "
                      "the old <code>np/waiting</code> puts Try again in the strip, which REQ-ONB-06 forbids; <code>np/cannot</code> keeps the failed song with a "
                      "retry, while the app says it and plays the next one (playback_engine.dart:2071-2088), and <code>np/other</code> draws a chip where the app "
                      "has a line with Play here (now_playing_screen.dart:137)."),
           ("WRONG", "REQ-PLR-01 (the dead-end sentence, also on Now playing: PL-2) and REQ-PLR-14 (a song with its own synced lyrics file shows “No lyrics "
                     "for this song”, seen 10 Dec 2026 on build 183) are WRONG."),
           ("RULE", "Share lyrics in the card is about 26 dp (InkResponse radius 20, padding 4, icon 18: now_playing_screen.dart:652-666), under the 48 dp rule."),
       ],
       checked="OWNER (D-83, a button under the three-button bar) was looked at: the atlas picture NB-06 (Android 10, three-button bar, Now playing scrolled "
               "to the end) and NB-02 (Android 16) show every control clear of the bar, so it is not a reason for this screen; @d_lyr@ draws the bar all the same.")
for cite, words in [
    ("app/lib/features/player/now_playing_screen.dart:452-459", "Keep the 72 dp play/pause button while a song loads, with a ring (@d_buf@); proposed card “" + N_RING + "”."),
    ("app/lib/features/player/now_playing_screen.dart:132", "Under the dashed scrubber, the engine’s sentence “Waiting for your server.” stays while it waits (@d_wait@) instead of a snackbar only."),
    ("app/lib/features/player/now_playing_screen.dart:652-666", "Share lyrics gets a 48 dp target (@d_lyr@)."),
    ("app/lib/features/player/now_playing_screen.dart:617", "The card’s states of @d_lyrs@: looking, none (a note: no share icon, no open icon), offline (its own sentence); proposed card “" + N_LYR + "”."),
    ("app/lib/features/player/deferred_playback_facade.dart:55", "On Now playing, the failure card of @d_fail@ in place of the sentence (REQ-PLR-01, 02)."),
    ("", "The lyrics request asks the music server with its own song id, not the Encore id (REQ-PLR-14), and the phone asks only its Encore server (REQ-PLR-15); no change to the screen’s arrangement."),
]:
    A.change(S, cite, words)

np_short = lambda *parts, h=330: dshort('<div class="dz-np">' + "".join(parts) + "</div>", h=h)
d_pause = D(np_short(np_title(), np_scrub(), np_transport("paused", play_pin=P(1, "right:-4px;top:-4px")), np_bottom()),
            "Now playing, paused (C, the part that changes)",
            [(1, "Paused: the big button shows Play; the place stays. REQ-PLR-05")], S)
d_buf = D(np_short(np_title(), np_scrub(), np_transport("playing", ring=True, play_pin=P(1, "right:-6px;top:-6px")), np_bottom()),
          "Now playing, buffering (C)",
          [(1, "The 72 dp button stays and can be pressed; a ring shows the wait (today a spinner takes its place, now_playing_screen.dart:452-459). REQ-PLR-05, REQ-NFR-18 (proposed card: " + N_RING + ")")], S)
d_wait = D(dshort(strip("Can’t reach your server.", pinhtml=P(1, "right:44px;top:-6px")), np_top(), '<div class="dz-np">' + np_title()
                  + np_scrub("1:12", wait=True, pinhtml=P(2, "right:0;top:-14px"))
                  + f'<div style="color:var(--t-warning);font-size:12.5px;margin-top:4px;position:relative">{P(3, "right:0;top:-4px")}Waiting for your server. The song goes on from 1:12 when it answers.</div>'
                  + np_transport("paused") + "</div>", h=420),
           "Now playing, waiting for the server (C)",
           [(1, "The strip where Now playing has it today, at the top (now_playing_screen.dart:98), with its cross and no Try again; one place for every screen is S-90’s decision. REQ-ONB-06"),
            (2, "The scrubber keeps its place, dashed in the warning colour with a hollow thumb (scrubber.dart:42-49). REQ-PLR-04"),
            (3, "The engine’s sentence stays under it while the wait lasts, and says nothing was lost; nothing hops to the next song. REQ-NFR-14, REQ-PLR-01")], S)
d_cannot = D(dshort('<div class="dz-np">' + np_title("Quiet Harbor") + np_scrub("0:02", "4:05", 2) + np_transport() + np_bottom() + "</div>"
                    + snack("Couldn’t play Low Tide", pinhtml=P(1, "right:-6px;top:-8px")), h=340),
             "Now playing, a song that cannot play (C)",
             [(1, "The app says “Couldn’t play &lt;title&gt;” (and the reason when it has one) and plays the next song (playback_engine.dart:2071-2088); after several in a row it stops on the song with “Playback stopped: several tracks in a row failed. Check your connection.” and Play tries again. REQ-NFR-14, REQ-PLR-04")], S)
d_other = D(np_short(np_title(), np_scrub(), np_transport("paused"), np_bottom("▭ Living room TV"),
                     f'<div class="dz-line" style="margin:8px 0 0;position:relative">{P(1, "right:-4px;top:-8px")}<span>▭</span><span class="tx">Playing on Living room TV</span><span class="act">Play here</span></div>', h=380),
            "Now playing, another device plays (C)",
            [(1, "The built line under the controls (now_playing_screen.dart:137), the same as above the mini player; the chip names the device that plays. REQ-PLR-04, REQ-PLR-10")], S)
d_end = D(np_short(np_title("Last Light", "Marlow Park"), np_scrub("0:00", "3:12", 0), np_transport("paused", next_off=True, pinhtml=P(1, "right:44px;top:-4px")), np_bottom()),
          "Now playing, the list has ended (C)",
          [(1, "The last song stays, paused at 0:00, Next grey (now_playing_screen.dart:494); Play starts the list over (playback_engine.dart:1052-1057). No sentence: nothing went wrong. With autoplay on, the list goes on instead. REQ-PLR-05, REQ-SET-03")], S)
d_jam = D(dshort(np_top("Jam", pinhtml=P(1, "left:50%;top:2px")), '<div class="dz-np">' + np_title("Dawn Signal", "Marlow Park") + np_scrub() + np_transport() + "</div>", h=360),
          "Now playing, a song of a Jam (C)",
          [(1, "PLAYING FROM says Jam (jam_facade.dart:137); every add from this page says the Jam (Add to Jam queue, Play next in the Jam, “Added to the Jam”). REQ-JAM-06")], S)
fail_np = (f'<div class="dz-card" style="margin:12px 0">{P(1, "right:-6px;top:-8px")}<div style="font-weight:700">The player did not start.</div>'
           '<div style="color:var(--t-on-muted);font-size:12.5px;margin-top:4px">Nothing was lost. Try again, or open Details to see what went wrong.</div>'
           f'<div style="display:flex;gap:8px;margin-top:10px">{chip("Try again", "on")}<span style="position:relative">{P(2, "right:-6px;top:-10px")}{chip("Details", "out")}</span></div></div>')
d_fail = D(dphone(np_top("Your library"), '<div class="dz-np">' + f'<div style="margin:8px auto;width:312px">{cov("SL", 0, 312, dim=True, fs=84)}</div>' + np_title("Dawn Signal", "Marlow Park") + fail_np + "</div>"),
           "Now playing, the player did not start (C; the words of PL-2, redrawn in the tokens)",
           [(1, "Says it, says nothing was lost, offers the way forward. REQ-PLR-01, REQ-PLR-02"),
            (2, "Details opens Diagnostics (Settings, About) with the start-up log; no password in it. REQ-PLR-02")], S)
d_lyr = D(dphone('<div class="dz-np" style="position:absolute;left:0;right:0;bottom:4px">' + f'<div style="margin:8px auto;width:312px">{cov("SL", 0, 312, fs=84)}</div>' + np_title() + np_scrub() + np_transport()
                 + np_bottom(pinhtml="") + lyr_card("lines", {"share": P(2, "right:-4px;top:-4px"), "card": P(1, "left:4px;top:4px")}) + '<div style="height:16px"></div></div>')
          .replace('<div class="dz-nav3">', f'<div class="dz-nav3">{P(3, "left:8px;top:-8px")}'),
          "Now playing scrolled to the end, the Lyrics card with lyrics (C, on the three-button bar)",
          [(1, "The Lyrics card keeps one height, 188 dp, in every state, peeks over the edge and the page scrolls to show it whole; a press opens Lyrics. REQ-VIS-06, REQ-PLR-06"),
           (2, "Share these lyrics: a 48 dp target (today about 26 dp, now_playing_screen.dart:652-666). REQ-NFR-24"),
           (3, "Scrolled to the end, the card’s last line clears the three-button bar. REQ-NFR-22, REQ-NFR-26")], S)
d_lyrs = D(dshort('<div class="dz-np">'
                  + '<div class="dz-tag" style="padding:4px 0 0">looking</div>' + lyr_card("looking", {"card": P(1, "right:8px;top:8px")}, mt=4)
                  + '<div class="dz-tag" style="padding:10px 0 0">none</div>' + lyr_card("none", {"card": P(2, "right:8px;top:8px")}, mt=4)
                  + '<div class="dz-tag" style="padding:10px 0 0">offline, lyrics not on the phone</div>' + lyr_card("offline", {"card": P(3, "right:8px;top:8px")}, mt=4)
                  + "</div>", h=700),
           "The Lyrics card on Now playing: looking, none, offline (C; each the same 188 dp)",
           [(1, "Looking: the built words “Looking for lyrics…” (now_playing_screen.dart:617) over soft bars; not a button yet. REQ-VIS-06"),
            (2, "None: a note, not a button: no share icon, no open icon, and a press does nothing (now_playing_screen.dart:630). REQ-PLR-06 (proposed card: " + N_LYR + ")"),
            (3, "Offline, and the song’s lyrics are not on the phone: its own sentence, never “none”. REQ-PLR-06 (proposed card: " + N_LYR + ")")], S)
x_jam_np = ('<div style="display:flex;gap:20px;align-items:flex-start">' + cov("SL", 0, 220, fs=64)
            + '<div style="flex:1;min-width:0"><div class="ov" style="font-size:10px;letter-spacing:.08em;color:var(--t-on-muted)">PLAYING FROM</div>'
            + f'<div style="font-weight:700;position:relative">{P(1, "right:0;top:-6px")}Jam</div>'
            + '<div style="font-size:22px;font-weight:800;margin-top:10px">Dawn Signal</div><div style="color:var(--t-on-muted)">Marlow Park</div></div></div>')
x_jam_q = ('<div class="dz-h" style="padding-top:4px">Jam queue</div><div class="dz-tag">Now playing</div>' + trow("Dawn Signal", "Marlow Park · added by Sam", 0, "SL", end="")
           + f'<div class="dz-tag" style="position:relative">{P(2, "right:8px;top:0")}Next in the Jam</div>' + trow("Low Tide", "Marlow Park · added by you", 2, "LT", end="≡")
           + trow("Ferris Wheel", "Ferris Lane · added by Noor", 4, "FL", end="≡"))
x_jam = D(browser("encore · Now playing", x_jam_np, side_on="", bar=pbar(), panel=x_jam_q),
          "Now playing at X in a Jam, with the Jam queue as its side panel (X)",
          [(1, "PLAYING FROM says Jam. REQ-JAM-06, REQ-CLT-09"),
           (2, "The Jam queue: its title and its words say the Jam, and every song says who added it. REQ-JAM-06, REQ-JAM-07")], S, wide=True)

for st, c, x, note in [
    ("playing", old(NP, "np", "playing", "C"), old(NP, "np", "playing", "X"), "Kept: the arrangement of the app and of REQ-PLR-05. The app adds the Lyrics card that peeks (@d_lyr@)."),
    ("paused", own(d_pause), own(x2), "At X the transport of Now playing changes as the bar does (@x2@)."),
    ("B", own(d_buf), own(x2), ""),
    ("waiting for the server", own(d_wait), own(x2), ""),
    ("cannot play", own(d_cannot), own(x2), ""),
    ("another device plays", own(d_other), own(x2), ""),
    ("ended", own(d_end), own(x2), ""),
    ("a Jam song", own(d_jam), own(x_jam), ""),
]:
    A.state(S, st, C=c, X=x, note=note)
A.state(S, "the player did not start", C=own(d_fail), X=na("the browser client has no separate player service that can fail to start (see S-30)"), card="REQ-PLR-01")
A.state(S, "scrolled to the Lyrics card", C=own(d_lyr), X=na("at X the lyrics are a column of their own beside the cover (S-32 at X), not a card under the controls"), card="REQ-VIS-06")
A.state(S, "the Lyrics card: looking, none, offline", C=own(d_lyrs), X=na("at X the lyrics are a column of their own (S-32 at X)"), need=N_LYR)

# ================================================================== S-32 Lyrics
S = "S-32"
A.rate(S, "KEEP", "The old frames <code>lyrics/*</code> (screens-player-together-and-more.html) are the target for every state, at C and at X: soft bars while loading, "
       "“From your music” or “From the web” with Synced or Not synced, the built words for none, a downloaded song’s lyrics offline. One state is added (offline, lyrics not on the phone).",
       reasons=[
           ("RULE", "The built page breaks rules the kept frames keep: a lone spinner while loading (lyrics_screen.dart:212-213); <code>Colors.black</code> and "
                    "<code>Colors.white</code> (lyrics_screen.dart:295, :460, :481); its source line says “Lyrics: server” or “Lyrics: lrclib” "
                    "(lyrics_screen.dart:433), not plain words."),
           ("WRONG", "REQ-PLR-14 (own lyrics files do not reach the app) and REQ-PLR-15 (the phone asks an outside lyrics service) are WRONG."),
       ])
for cite, words in [
    ("app/lib/features/player/lyrics_screen.dart:212-213", "Loading shows the soft bars of the old frame <code>lyrics/loading</code>, not a spinner."),
    ("app/lib/features/player/lyrics_screen.dart:433", "The source line says “From your music” or “From the web”, with Synced or Not synced (old frames <code>lyrics/synced</code>, <code>plain</code>, <code>web</code>)."),
    ("app/lib/features/player/lyrics_screen.dart:214", "An error offline says the offline sentence of @d_lyr_off@, not the none sentence; proposed card “" + N_LYR + "”."),
    ("app/lib/features/player/lyrics_screen.dart:295", "The colours come from the theme (the page’s tint, onBg, onBgMuted), not <code>Colors.black</code> and <code>Colors.white</code> (also :460, :481)."),
]:
    A.change(S, cite, words)
d_lyr_off = D(dshort(strip("You’re offline. Nothing can play until you reconnect."), top(center='<span class="c"><b>Dawn Signal</b><br><span style="color:var(--t-on-muted);font-size:12px">Marlow Park</span></span>', left="⌄", right="⋮"),
                     f'<div class="dz-sub" style="padding:40px 24px;font-size:16px;color:var(--t-on)">{P(1, "right:16px;top:30px")}You’re offline. Lyrics come back when you reconnect.</div>', h=330),
              "Lyrics, offline, and the song’s lyrics are not on the phone (C)",
              [(1, "Its own sentence, never “none”: the lyrics may exist and are only out of reach. A downloaded song keeps its lyrics (old frame lyrics/offline). REQ-PLR-06, REQ-ONB-06 (proposed card: " + N_LYR + ")")], S)
for st, key in [("L", "loading"), ("synced", "synced"), ("plain", "plain"), ("none", "none"), ("O", "offline")]:
    A.state(S, st, C=old(PT, "lyrics", key, "C"), X=old(PT, "lyrics", key, "X"),
            note="Kept; the source line in plain words." if key in ("synced", "plain") else ("Kept: a downloaded song keeps its lyrics." if key == "offline" else "Kept."))
A.state(S, "synced, found on the web by the server", C=old(PT, "lyrics", "web", "C"), X=old(PT, "lyrics", "web", "X"), card="REQ-PLR-15", note="Kept: “From the web”; the server asks, never the phone.")
A.state(S, "offline, lyrics not on the phone", C=own(d_lyr_off), X=na("a browser keeps no downloads and is not used offline (REQ-CLT-02): the strip of S-90 covers the whole client"), need=N_LYR)

# ================================================================== S-33 the queue
S = "S-33"
A.rate(S, "KEEP+", "The old frame <code>queue/plain</code> (a-cover-led.html) is the target for the loaded queue at C and at X: Now playing, Next in queue with Clear queue, "
       "Next from &lt;list&gt;. The empty queue keeps the app’s own words; the song that is not ready, reordering and the Jam queue are drawn here; Smart Shuffle keeps REC-1.",
       reasons=[
           ("SPOTIFY", "The built queue has one list, “Next up” (queue_sheet.dart:93). Read 10 Dec 2026: " + SP_Q1 + " (opened from the queue icon of Now Playing; a handle to "
                       "reorder; swipe to remove; Clear) and " + SP_Q2 + " (“Next in queue”: the songs you added, played first; “Next from”: the list playing). "
                       "No card gives a reason to differ; REQ-PLR-07 asks for the same sections."),
           ("STATES", "a song that is not ready and reordering are drawn nowhere (old frames: loaded, plain, empty)."),
           ("WRONG", "REQ-JAM-06 is WRONG: in a Jam the queue keeps its usual title and words."),
           ("RULE", "The remove background’s icon is <code>Colors.white</code> (queue_sheet.dart:122), not a token."),
       ])
for cite, words in [
    ("app/lib/features/player/queue_sheet.dart:86-98", "Three sections, “Now playing”, “Next in queue”, “Next from &lt;list&gt;” (old frame queue/plain), in place of one “Next up”."),
    ("app/lib/playback/queue_model.dart:319", "A song added with Play next or Add to queue carries a mark (added by the person), so the sections and Clear queue can tell it apart; proposed card “" + N_CLEAR + "”."),
    ("app/lib/features/player/queue_sheet.dart:77-81", "Clear becomes Clear queue at the head of Next in queue and removes only the songs the person added."),
    ("app/lib/features/player/queue_sheet.dart:122", "The remove icon takes onBg from the theme."),
    ("app/lib/features/player/queue_sheet.dart:63", "In a Jam the title is “Jam queue”, the section “Next in the Jam”, each row “added by &lt;name&gt;” (@d_qjam@; REQ-JAM-06, 07)."),
    ("app/lib/features/player/queue_sheet.dart:100-135", "A song that cannot play now is grey with its reason in the artist’s place (@d_qnr@; kNotDownloadedWords, kNotAvailableWords: playability.dart:58, :62)."),
]:
    A.change(S, cite, words)


def qsheet(inner, h=560, title="Queue", pin_title="", act="Save"):
    return dshort(f'<div class="dz-sheet" style="top:0;border-radius:20px 20px 0 0"><div class="grab"></div>'
                  f'<div class="dz-h" style="font-size:20px;padding-top:2px">{pin_title}<span>{title}</span><span class="act">{act}</span></div>{inner}</div>', h=h, nav=True)


d_qe = D(qsheet(head("Now playing") + trow("Dawn Signal", "Marlow Park", 0, "SL", end="", cls="cur") + head("Nothing queued")
                + f'<div class="dz-sub" style="padding-bottom:12px">{P(1, "right:12px;top:-4px")}Add songs with the three-dot menu or swipe a song to the right.</div>', h=330),
         "Queue, empty (C; the app’s own words kept)",
         [(1, "The built sentence (queue_sheet.dart:93-98), which says how to add: kept in place of the old frame’s “Your queue is empty.”. REQ-PLR-07, REQ-PLY-06")], S)
d_qnr = D(qsheet(head("Now playing") + trow("Dawn Signal", "Marlow Park", 0, "SL", end="", cls="cur") + head("Next from Slow Light")
                 + trow("Low Tide", "Not downloaded", 2, "LT", end="≡", cls="grey", pinhtml=P(1, "right:52px;top:4px"))
                 + trow("Harbor Lights", "Not available on your server", 3, "HL", end="≡", cls="grey", pinhtml=P(2, "right:52px;top:4px"))
                 + trow("Ferris Wheel", "Marlow Park", 4, "FW", end="≡"), h=430),
          "Queue, songs that are not ready (C)",
          [(1, "Offline, a song not downloaded is grey with “Not downloaded” in the artist’s place; the player passes over it. REQ-PLY-04"),
           (2, "A song the server already knows it cannot get: “Not available on your server” (playability.dart:62). REQ-PLY-04, REQ-PLR-08")], S)
d_qro = D(qsheet(head("Now playing") + trow("Dawn Signal", "Marlow Park", 0, "SL", end="", cls="cur") + head("Next from Slow Light")
                 + trow("Low Tide", "Marlow Park", 2, "LT", end="≡", cls="lift", pinhtml=P(1, "right:52px;top:-6px"))
                 + '<div style="height:52px;margin:0 16px;border:1px dashed var(--t-outline);border-radius:6px"></div>'
                 + trow("Ferris Wheel", "Marlow Park", 4, "FW", end="≡"), h=420),
          "Queue, a song being moved (C)",
          [(1, "Held by its handle, the row lifts and the place it will drop into opens; TalkBack offers Move up and Move down. REQ-PLR-07, REQ-NFR-27")], S)
d_qjam = D(qsheet(head("Now playing") + trow("Dawn Signal", "Marlow Park · added by Sam", 0, "SL", end="", cls="cur")
                  + head("Next in the Jam") + trow("Low Tide", "Marlow Park · added by you", 2, "LT", end="≡", pinhtml=P(2, "right:52px;top:4px"))
                  + trow("Ferris Wheel", "Ferris Lane · added by Noor", 4, "FW", end="≡") + trow("Harbor Lights", "Marlow Park · added by Sam", 3, "HL", end="≡"),
                  h=480, title="Jam queue", pin_title=P(1, "left:120px;top:4px"), act=""),
           "Queue in a Jam: the Jam queue (C)",
           [(1, "The title says “Jam queue”; the section “Next in the Jam”. REQ-JAM-06"),
            (2, "Every song says who added it: “added by &lt;name&gt;”, or “added by you”. REQ-JAM-07")], S)


def panel(title, inner, pinhtml=""):
    return (f'<div style="width:205px;flex:none;background:var(--t-surface);border:1px solid var(--t-outline);border-radius:8px;padding:8px 0;position:relative">{pinhtml}'
            f'<div class="dz-h" style="padding-top:2px">{title}</div>{inner}</div>')


def smallrow(a, b, t, lab, cls="", end=""):
    return (f'<div class="dz-row {cls}" style="padding:4px 10px;min-height:48px;gap:8px">{cov(lab, t, 32)}<div class="tx"><div class="a" style="font-size:12.5px">{a}</div>'
            f'<div class="b" style="font-size:11px">{b}</div></div><span style="color:var(--t-on-muted)">{end}</span></div>')


x_q = D('<div class="dzb"><div class="bar"><i></i><i></i><i></i><span class="url">encore · the queue panel at the right of the window, state by state</span></div>'
        '<div style="display:flex;gap:12px;padding:14px;align-items:flex-start;flex-wrap:wrap">'
        + panel("Queue", '<div class="dz-tag">Now playing</div>' + smallrow("Dawn Signal", "Marlow Park", 0, "SL", "cur") + '<div class="dz-tag">Nothing queued</div>'
                + '<div class="dz-sub" style="font-size:11.5px">Add songs with the three-dot menu or drag a song here.</div>', P(1, "right:-6px;top:-8px"))
        + panel("Queue", '<div class="dz-tag">Next from Slow Light</div>' + smallrow("Low Tide", "Not downloaded", 2, "LT", "grey", "≡")
                + smallrow("Harbor Lights", "Not available on your server", 3, "HL", "grey", "≡"), P(2, "right:-6px;top:-8px"))
        + panel("Queue", '<div class="dz-tag">Next from Slow Light</div>' + smallrow("Low Tide", "Marlow Park", 2, "LT", "lift", "≡")
                + '<div style="height:40px;margin:0 10px;border:1px dashed var(--t-outline);border-radius:6px"></div>', P(3, "right:-6px;top:-8px"))
        + panel("Queue", '<div class="dz-tag">Next up · Smart Shuffle</div>' + smallrow("✦ Quiet Harbor", "Suggested · Because you play Marlow Park", 1, "QH", "", "＋"), P(4, "right:-6px;top:-8px"))
        + "</div>" + pbar() + "</div>",
        "The queue at X: a side panel, state by state (X; Esc closes it)",
        [(1, "Empty: the app’s sentence; at X a song can also be dragged into the panel. REQ-PLR-07, REQ-CLT-09"),
         (2, "Songs that are not ready, grey with their reason. REQ-PLY-04"),
         (3, "A song being moved: dragged by its handle, or moved with the keyboard. REQ-PLR-07, REQ-NFR-27"),
         (4, "A suggestion of Smart Shuffle, as REC-1 draws it at C: the sparkle, “Suggested” and its reason, Add to the list. REQ-REC-12")], S, wide=True)
for st, c, x, note in [
    ("E", own(d_qe), own(x_q), ""),
    ("loaded", old(NP, "queue", "plain", "C"), old(NP, "queue", "plain", "X"), "Kept: “Now playing”, “Next in queue” with Clear queue, “Next from &lt;list&gt;”, a handle on each row."),
    ("a song that is not ready", own(d_qnr), own(x_q), ""),
    ("reordering", own(d_qro), own(x_q), ""),
]:
    A.state(S, st, C=c, X=x, note=note)
A.state(S, "in a Jam", C=own(d_qjam), X=own(x_jam), card="REQ-JAM-06")
A.state(S, "Smart Shuffle, with a suggestion", C=reqdr("req-rec.html", "REC-1"), X=own(x_q), card="REQ-REC-12", note="REC-1 kept (it uses only the tokens).")

# ================================================================== S-34 the song menu and Add to playlist
S = "S-34"
A.rate(S, "KEEP+", "The old frames <code>menu/addempty</code>, <code>menu/offline</code>, <code>menu/gone</code> and <code>menu/addto</code> are kept for their head line and for Add to "
       "playlist; the rows follow the app’s order (REQ-PLR-13), so the loaded menu, the menu of Now playing and the menu in a Jam are drawn here.",
       reasons=[
           ("WRONG", "REQ-JAM-06 is WRONG: in a Jam the menu says Add to queue and Play next (the picture NB-03, three-button bar, playing from a Jam; "
                     "track_menu.dart:275-302 has no Jam words)."),
           ("STATES", "the menu opened from Now playing (with Sleep timer, now_playing_screen.dart:551-562) and the menu in a Jam are drawn nowhere; the old "
                      "<code>menu/song</code> has another order than the app and REQ-PLR-13’s list."),
       ],
       checked="the quality after the artist (“Marlow Park • FLAC”) is the app’s on purpose (docs/design/03 row 9, now_playing_screen.dart:512-514); it is kept and not a RULE.")
for cite, words in [
    ("app/lib/features/common/track_menu.dart:330-338", "Add Show credits (REQ-BRW-09) and Share (REQ-SOC-24, REQ-PLR-11) after Go to artist (@d_menu@)."),
    ("app/lib/features/common/track_menu.dart:275-302", "In a Jam: “Play next in the Jam”, “Add to Jam queue”, and the toast “Added to the Jam” (@d_menu_jam@; REQ-JAM-06)."),
]:
    A.change(S, cite, words)


def menu_head(title="Low Tide", sub="Marlow Park • FLAC", t=2, pinhtml=""):
    return (f'<div class="dz-row" style="border-bottom:1px solid var(--t-outline)">{pinhtml}{cov("LT", t, 48)}<div class="tx"><div class="a" style="font-weight:700">{title}</div>'
            f'<div class="b">{sub}</div></div></div>')


ROWS_BUILT = [("♡", "Add to Liked Songs"), ("＋", "Add to playlist"), ("⇩", "Download"), ("⤴", "Play next"), ("☰", "Add to queue"), ("◎", "Go to album"), ("♟", "Go to artist")]


def menu_opts(rows):
    return "".join(f'<div class="dz-opt" style="min-height:48px">{ph}<span class="ic">{i}</span><span>{w}</span></div>' for i, w, ph in rows)


album_bg = top("Slow Light") + "".join(trow(a, "Marlow Park", t, lab, end="⋮") for a, t, lab in [("Dawn Signal", 0, "DS"), ("Low Tide", 2, "LT"), ("Quiet Harbor", 1, "QH"), ("Ferris Wheel", 4, "FW")])
rows1 = [(i, w, P(2, "right:16px;top:4px") if k == 0 else "") for k, (i, w) in enumerate(ROWS_BUILT)] + [("ⓘ", "Show credits", P(3, "right:16px;top:4px")), ("⇧", "Share", P(4, "right:16px;top:4px"))]
d_menu = D(dphone(album_bg + '<div class="dz-dim"></div><div class="dz-sheet"><div class="grab"></div>' + menu_head(pinhtml=P(1, "right:16px;top:6px")) + menu_opts(rows1) + "</div>")
           .replace('<div class="dz-nav3">', f'<div class="dz-nav3">{P(5, "left:8px;top:-8px")}'),
           "Song menu from a row, loaded (C)",
           [(1, "The head: cover, title, artist and the quality, as built (track_menu.dart:165-179). REQ-PLR-08"),
            (2, "The built rows in the built order. REQ-PLR-13, REQ-PLY-07"),
            (3, "Show credits opens the song’s credits. REQ-BRW-09"),
            (4, "Share opens the phone’s own sharing with the song’s link (S-37). REQ-SOC-24, REQ-PLR-11"),
            (5, "The sheet’s last row clears the three-button bar. REQ-NFR-22, REQ-NFR-26")], S)
rows2 = [(i, w, "") for i, w in ROWS_BUILT] + [("ⓘ", "Show credits", ""), ("⇧", "Share", ""), ("☾", "Sleep timer (12 min)", P(1, "right:16px;top:4px"))]
d_menu_np = D(dphone(np_top() + '<div class="dz-dim"></div><div class="dz-sheet"><div class="grab"></div>' + menu_head("Dawn Signal", "Marlow Park • FLAC", 0) + menu_opts(rows2) + "</div>"),
              "Song menu opened from Now playing, a sleep timer running (C)",
              [(1, "Only from Now playing: Sleep timer, which reads the time left while one runs (now_playing_screen.dart:551-562). REQ-PLR-09")], S)
rows3 = [(i, w, "") for i, w in ROWS_BUILT[:3]] + [("⤴", "Play next in the Jam", P(1, "right:16px;top:4px")), ("☰", "Add to Jam queue", "")] + [(i, w, "") for i, w in ROWS_BUILT[5:]]
d_menu_jam = D(dphone(np_top("Jam") + '<div class="dz-dim"></div><div class="dz-sheet"><div class="grab"></div>' + menu_head() + menu_opts(rows3) + "</div>"
                      + snack("Added to the Jam", pinhtml=P(2, "right:-6px;top:-8px")).replace("bottom:8px", "bottom:8px;z-index:5")),
               "Song menu in a Jam (C)",
               [(1, "In a Jam the adds say the Jam: “Play next in the Jam”, “Add to Jam queue”. REQ-JAM-06"),
                (2, "And afterwards: “Added to the Jam”. REQ-JAM-06")], S)


def popmenu(head_html, rows, pinhtml=""):
    r = "".join(f'<div class="dz-opt" style="min-height:36px;font-size:12.5px"><span class="ic">{i}</span><span>{w}</span></div>' for i, w in rows)
    return f'<div style="width:250px;flex:none;background:var(--t-surface-high);border-radius:8px;padding:6px 0;position:relative;box-shadow:0 8px 24px var(--t-bg)">{pinhtml}{head_html}{r}</div>'


mh = lambda t, s: f'<div style="padding:6px 12px 8px;border-bottom:1px solid var(--t-outline)"><b>{t}</b><br><span style="color:var(--t-on-muted);font-size:11px">{s}</span></div>'
x_menu = D('<div class="dzb"><div class="bar"><i></i><i></i><i></i><span class="url">encore · the song menu at X, opened by the ⋮ of a row or by a right-click</span></div>'
           '<div style="display:flex;gap:16px;padding:14px;align-items:flex-start;flex-wrap:wrap">'
           + popmenu(mh("Low Tide", "Marlow Park • FLAC"), ROWS_BUILT + [("ⓘ", "Show credits"), ("⇧", "Share")], P(1, "right:-6px;top:-8px"))
           + popmenu(mh("Dawn Signal", "from Now playing"), ROWS_BUILT + [("ⓘ", "Show credits"), ("⇧", "Share"), ("☾", "Sleep timer (12 min)")], P(2, "right:-6px;top:-8px"))
           + popmenu(mh("Low Tide", "in a Jam"), ROWS_BUILT[:3] + [("⤴", "Play next in the Jam"), ("☰", "Add to Jam queue")] + ROWS_BUILT[5:], P(3, "right:-6px;top:-8px"))
           + "</div>" + pbar() + "</div>",
           "The song menu at X: a popover beside the row (X)",
           [(1, "From a row, or a right-click on it: the same rows as the phone. REQ-CLT-09, REQ-PLR-13"),
            (2, "From Now playing, with Sleep timer. REQ-PLR-09, REQ-CLT-09"),
            (3, "In a Jam. REQ-JAM-06")], S, wide=True)
A.state(S, "loaded", C=own(d_menu), X=own(x_menu))
A.state(S, "E", C=old(PT, "menu", "addempty", "C"), X=old(PT, "menu", "addempty", "X"), note="Kept: Add to playlist with no playlists, “You have no playlists yet.” and Make a playlist.")
A.state(S, "O", C=old(PT, "menu", "offline", "C"), X=old(PT, "menu", "offline", "X"), note="Kept for the head line “Not downloaded”; the rows in the order of @d_menu@.")
A.state(S, "a song the server cannot get", C=old(PT, "menu", "gone", "C"), X=old(PT, "menu", "gone", "X"), note="Kept for the head line “Not available on your server”; the rows in the order of @d_menu@.")
A.state(S, "Add to playlist, loaded", C=old(PT, "menu", "addto", "C"), X=old(PT, "menu", "addto", "X"), card="REQ-PLR-08", note="Kept: New playlist, Find a playlist, a check on the playlists that hold the song, Done.")
A.state(S, "opened from Now playing", C=own(d_menu_np), X=own(x_menu), card="REQ-PLR-09")
A.state(S, "in a Jam", C=own(d_menu_jam), X=own(x_menu), card="REQ-JAM-06")

# ================================================================== S-35 sleep timer and equalizer
S = "S-35"
A.rate(S, "KEEP", "The old frames <code>tools/sleepoff</code>, <code>tools/sleepon</code> and <code>tools/eq</code> are the target at C and at X. The old set drew “a value” twice, for Speed "
       "(removed by D-23, so not a target) and for the equalizer; the equalizer is kept. One state is added: the equalizer before music has played on the phone.",
       checked="the old <code>sleepon</code> says “The volume fades over 10 seconds.”: the engine does fade over the last 10 seconds (playback_engine.dart:391, :1297-1298), so the sentence is true and kept.")
for cite, words in [
    ("app/lib/features/player/sleep_timer_sheet.dart:76", "While a timer runs, “Music stops in …” sits in a card with “The volume fades over 10 seconds.” (old frame sleepon)."),
    ("app/lib/features/player/sleep_timer_sheet.dart:92", "“Turn off” reads “Turn off timer”, as in the old frame."),
]:
    A.change(S, cite, words)
d_eq = D(dphone(top("Equalizer") + f'<div class="dz-sub" style="padding:24px 16px;font-size:14px;color:var(--t-on)">{P(1, "right:12px;top:14px")}The equalizer becomes available once music has started playing on this device.</div>'),
         "Equalizer before music has played on this phone (C; the built words, never drawn)",
         [(1, "The built sentence (equalizer_screen.dart:24-31): Android gives the equalizer only to a player that has started; nothing to press. REQ-PLR-09")], S)
A.state(S, "off", C=old(PT, "tools", "sleepoff", "C"), X=old(PT, "tools", "sleepoff", "X"), note="Kept: the list the app has, nothing chosen, no Turn off.")
A.state(S, "on", C=old(PT, "tools", "sleepon", "C"), X=old(PT, "tools", "sleepon", "X"), note="Kept: the time left in a card, the fade sentence, the check on the choice, Turn off timer.")
A.state(S, "a value", C=old(PT, "tools", "eq", "C"), X=old(PT, "tools", "eq", "X"), note="Kept: the equalizer with a preset; Speed’s frame is not a target (D-23).")
A.state(S, "the equalizer before music has played", C=own(d_eq), X=na("at X the equalizer opens beside a Now playing that already has a song (old frame eq/X), so this sentence has no place there"), card="REQ-PLR-09")

# ================================================================== S-36 Devices (Play on)
S = "S-36"
A.rate(S, "REDESIGN", "The arrangement of the old frames <code>devices/several</code>, <code>away</code> and <code>takeover</code> is kept (the current device first, the others listed, one sentence for one "
       "that does not answer, Play here); the words are the app’s (Play on, This phone, Your other devices), as REQ-PLR-10 asks, so all four states are drawn here.",
       reasons=[
           ("NEVER", "The built sheet (output_row.dart:86-133, read 10 Dec 2026: “Play on”, “THIS PHONE”, “The sound is playing here”, “Choose another sound output”, "
                     "“YOUR OTHER DEVICES”, “Another phone or a browser … is not built yet.”) is drawn nowhere and has no picture; the old frame <code>devices/one</code> draws other words "
                     "(“Devices”, “Current device”), which REQ-PLR-10 does not keep."),
       ],
       built=(True, "output_row.dart holds the Play on sheet and the chip that opens it (read 10 Dec 2026); only the other devices (P4-07) are not built"))
for cite, words in [
    ("app/lib/features/player/output_row.dart:124-133", "When the other devices are built (P4-07), Your other devices lists them (@d_dev2@ to @d_dev4@) in place of the grey row; until then the sheet stays as it is (REQ-PLR-10). Proposed card “" + N_DEVICES + "”."),
]:
    A.change(S, cite, words)


def playon(other_rows, current="This phone", cur_sub="The sound is playing here", pin_cur="", here_line=""):
    head_ = f'<div class="dz-opt">{pin_cur}<span class="ic" style="color:var(--t-accent)">▭</span><span class="two"><span style="color:var(--t-accent)">{current}</span><small>{cur_sub}</small></span><span style="margin-left:auto;color:var(--t-accent)">✓</span></div>'
    return ('<div class="dz-dim"></div><div class="dz-sheet"><div class="grab"></div><div class="st">Play on</div><div class="dz-tag">This phone</div>' + here_line + head_
            + '<div class="dz-opt"><span class="ic">♫</span><span class="two">Choose another sound output<small>Opens Android’s own list (speaker, headphones, Bluetooth).</small></span></div>'
            + '<div class="dz-tag">Your other devices</div>' + other_rows + "</div>")


def dev(name, sub, cls="", ph="", icon="▭"):
    return f'<div class="dz-opt {cls}">{ph}<span class="ic">{icon}</span><span class="two">{name}<small>{sub}</small></span></div>'


np_bg = np_top() + '<div class="dz-np">' + f'<div style="margin:8px auto;width:312px">{cov("SL", 0, 312, fs=84)}</div>' + "</div>"
d_dev1 = D(dphone(np_bg + playon(dev("Another phone or a browser", "Playing on your other devices from here is not built yet.", "off", P(2, "right:16px;top:4px")), pin_cur=P(1, "right:16px;top:4px"))),
           "Play on, one device: the built sheet (C)",
           [(1, "This phone, playing here, with Android’s own list one press away (output_row.dart:86-117). REQ-PLR-10"),
            (2, "Other devices say they are not built yet (output_row.dart:124-133). REQ-PLR-10")], S)
d_dev2 = D(dphone(np_bg + playon(dev("Living room TV", "Ready", ph=P(1, "right:16px;top:4px")) + dev("Kitchen tablet", "Ready") + dev("Study PC", "Ready", icon="▣"))),
           "Play on, several devices (C)",
           [(1, "Each of the person’s other signed-in devices, Ready; a press moves the music there at the same second. REQ-PLR-10 (proposed card: " + N_DEVICES + ")")], S)
d_dev3 = D(dphone(np_bg + playon(dev("Living room TV", "Ready") + dev("Kitchen tablet", "Open Encore on the tablet to play there.", "off", P(1, "right:16px;top:4px")) + dev("Study PC", "Last seen 2:10 pm", "off", icon="▣"))),
           "Play on, one device does not answer (C)",
           [(1, "Grey, with one sentence: a device can be told to play only while Encore is open on it; one not seen lately says when it was. REQ-PLR-10 (proposed card: " + N_DEVICES + ")")], S)
d_dev4 = D(dphone(np_bg + playon(dev("Kitchen tablet", "Ready"), current="Living room TV", cur_sub="Playing there",
                                    here_line=f'<div class="dz-opt">{P(1, "right:16px;top:4px")}<span class="ic">▯</span><span class="two">This phone<small>A remote for the TV</small></span><span style="margin-left:auto;color:var(--t-accent);font-weight:700">Play here</span></div>')),
           "Play on, another device plays: take over (C)",
           [(1, "This phone is a remote while the TV plays; Play here moves the music back to the phone at the same second. REQ-PLR-10, REQ-PLR-04 (proposed card: " + N_DEVICES + ")")], S)
x_dev = D('<div class="dzb"><div class="bar"><i></i><i></i><i></i><span class="url">encore · Play on at X, a popover from the device button of the bar</span></div>'
          '<div style="display:flex;gap:12px;padding:14px;align-items:flex-start;flex-wrap:wrap">'
          + popmenu(mh("Play on", "one device"), [("▭", "This browser · playing here"), ("▯", "Another phone or a browser: not built yet")], P(1, "right:-6px;top:-8px"))
          + popmenu(mh("Play on", "several"), [("▭", "This browser · playing here"), ("▭", "Living room TV · Ready"), ("▯", "Kitchen tablet · Ready")], P(2, "right:-6px;top:-8px"))
          + popmenu(mh("Play on", "one does not answer"), [("▭", "This browser · playing here"), ("▯", "Kitchen tablet: open Encore on the tablet to play there.")], P(3, "right:-6px;top:-8px"))
          + popmenu(mh("Play on", "another device plays"), [("▭", "Living room TV · playing there"), ("▭", "This browser · Play here")], P(4, "right:-6px;top:-8px"))
          + "</div>" + pbar() + "</div>",
          "Play on at X, state by state (X; a browser has no Android list of outputs)",
          [(1, "One device: the browser plays; the others are not built yet. REQ-PLR-10, REQ-CLT-09"),
           (2, "Several. REQ-PLR-10"),
           (3, "One does not answer. REQ-PLR-10"),
           (4, "Another device plays; Play here. REQ-PLR-10")], S, wide=True)
for st, c in [("one device", d_dev1), ("several", d_dev2), ("one is unreachable", d_dev3), ("take over", d_dev4)]:
    A.state(S, st, C=own(c), X=own(x_dev))

# ================================================================== S-37 Share
S = "S-37"
A.rate(S, "REDESIGN", "Drawn on this page: the phone’s own sharing, as the app opens it (REQ-PLR-11), carrying the song’s Encore link (REQ-SOC-24); the old Encore sheet with a QR code is not the target. "
       "The old frame <code>share/listening</code> is kept for Share what I’m listening to.",
       reasons=[
           ("NEVER", "What the app shares is drawn nowhere: it opens the phone’s own sharing with “&lt;title&gt; by &lt;artist&gt;” and a music.youtube.com address when the song has one "
                     "(share_text.dart:9-16; picture <code>S-37--emu-share-sheet-phones-own</code>). The old frames <code>share/song</code> and <code>share/playlist</code> draw an Encore sheet "
                     "(Copy link, Share…, QR code), which REQ-PLR-11 (“Share shall keep opening the system’s sharing”) does not keep."),
       ])
for cite, words in [
    ("app/lib/features/player/share_text.dart:9-16", "Share “&lt;title&gt; by &lt;artist&gt;” and the song’s Encore link (REQ-SOC-24) instead of the other service’s address; proposed card “" + N_SHARE_WHAT + "”."),
    ("app/lib/features/player/now_playing_screen.dart:542-548", "Offline, share the words without a link and say so once (@d_sh_off@); proposed card “" + N_SHARE_OFF + "”."),
]:
    A.change(S, cite, words)


def share_sheet(text, link, pin1="", pin2=""):
    apps = "".join('<span style="display:inline-flex;flex-direction:column;align-items:center;gap:4px;font-size:10px;color:var(--t-on-muted)">'
                   '<span style="width:48px;height:48px;border-radius:50%;background:var(--t-outline)"></span>app</span>' for _ in range(4))
    ln = f'<div style="color:var(--t-accent);font-size:12px;margin-top:2px">{link}</div>' if link else ""
    return ('<div class="dz-dim"></div><div class="dz-sheet" style="background:var(--t-surface-high)"><div class="grab"></div>'
            f'<div style="display:flex;gap:12px;padding:8px 16px 12px;position:relative">{pin1}{cov("DS", 0, 56)}<div style="min-width:0"><div style="font-weight:700">{text}</div>{ln}</div></div>'
            f'<div style="display:flex;gap:10px;padding:0 16px 10px;position:relative">{pin2}{chip("⧉ Copy", "out")}{chip("Nearby", "out")}</div>'
            f'<div style="display:flex;justify-content:space-around;padding:8px 8px 14px">{apps}</div></div>')


d_sh = D(dphone(np_bg + share_sheet("Dawn Signal by Marlow Park", "https://music.example.org/s/7KQ2PX", P(1, "right:12px;top:4px"), P(2, "right:12px;top:0"))),
         "Share, a song: the phone’s own sharing (C; the apps are drawn as blank circles on purpose)",
         [(1, "What is sent: “&lt;title&gt; by &lt;artist&gt;” and the song’s Encore link, which opens in the other person’s Encore, or on a page for people without the app; no password, no address of the phone. REQ-SOC-24 (proposed card: " + N_SHARE_WHAT + ")"),
          (2, "The phone’s own sheet: Copy and the person’s apps, nothing of Encore’s own. REQ-PLR-11")], S)
d_sh_off = D(dphone(strip("You’re offline. Downloaded music still plays.") + np_bg + share_sheet("Dawn Signal by Marlow Park", "", P(2, "right:12px;top:4px"))
                    + snack("You’re offline, so the song is shared without its link.", pinhtml=P(1, "right:-6px;top:-8px")).replace("bottom:8px", "bottom:auto;top:250px;z-index:5")),
             "Share while offline (C)",
             [(1, "Said once, before the phone’s sheet opens. REQ-SOC-24 (proposed card: " + N_SHARE_OFF + ")"),
              (2, "Only the words go; the link needs the server. REQ-PLR-11")], S)
A.state(S, "loaded", C=own(d_sh))
A.state(S, "O", C=own(d_sh_off))
A.state(S, "Share what I’m listening to", C=old(PT, "share", "listening", "C"), card="REQ-PLR-11", note="Kept: the shortcut to the setting of REQ-SOC-06.")

# ================================================================== S-94 the lock screen, the notification and the car
S = "S-94"
A.rate(S, "KEEP", "The old frames <code>notif/*</code> and <code>lock/*</code> (screens-first-run-and-settings.html) are the target for the four states; the car’s frames (class P) stay "
       "beside them. One state is added for REQ-REC-12: a suggestion in the notification.",
       checked="the old <code>cannot</code> frames show “Couldn’t play &lt;title&gt;” with a retry in the play button’s place; the engine already makes the next Play a fresh try once it "
               "has given up (playback_engine.dart:2091), so the frame asks only for the words and the mark, listed below.")
for cite, words in [
    ("app/lib/playback/encore_audio_handler.dart:253-258", "When the engine has given up (playback_engine.dart:2077-2082), the media session’s second line says “Couldn’t play &lt;title&gt;” and the cover is dimmed with a mark, as in the old frame notif/cannot; the controls stay previous, play, next."),
]:
    A.change(S, cite, words)
notif = ('<div class="dz-home" style="padding:14px 10px">'
         '<div style="color:var(--t-on-muted);font-size:11px;padding:0 6px 8px">9:41 · Wednesday, 10 December</div>'
         '<div style="background:var(--t-art-1);border-radius:20px;padding:12px;position:relative">' + P(1, "right:-6px;top:-8px")
         + '<div style="font-size:11px;color:var(--t-on-muted)">Encore</div><div style="display:flex;gap:10px;align-items:center;margin-top:6px">'
         + cov("QH", 1, 56) + '<div style="flex:1"><div style="font-weight:700">✦ Quiet Harbor</div><div style="font-size:12px;color:var(--t-on-muted)">Suggested · Marlow Park</div></div></div>'
         + '<div style="height:3px;background:var(--t-on-faint);border-radius:2px;margin:10px 0 4px"><i style="display:block;width:20%;height:3px;background:var(--t-on)"></i></div>'
         + '<div style="display:flex;justify-content:space-around;font-size:20px"><span class="dz-ib">⏮</span><span class="dz-ib">⏸</span><span class="dz-ib">⏭</span></div></div></div>')
d_notif = D(dshort(notif, h=280), "The notification, playing a suggestion of Smart Shuffle (C)",
            [(1, "The sparkle and the word “Suggested” before the artist, as in the queue and on Now playing. REQ-REC-12, REQ-PLR-12")], S)
for st, key in [("playing", "playing"), ("paused", "paused"), ("B", "waiting"), ("cannot play", "cannot")]:
    A.state(S, st, C=old(FR, "notif", key, "C"),
            note=("Kept with its twin lock/" + key + "; the car’s frame car/" + key + " (class P) stays.") + (" The frame is the B of the old set: “Waiting for your server.”, the dashed line." if key == "waiting" else ""))
A.state(S, "a suggestion plays", C=own(d_notif), card="REQ-REC-12")

# ================================================================== the home-screen widget (REQ-PLR-17), no inventory row
wall = 'background:var(--t-art-6)'


def wdg_small(title, icon="⏸", pinhtml="", words=None):
    inner = (f'<div style="font-size:12px;color:var(--t-on-muted);text-align:center">{words}</div>' if words else
             f'{cov("SL", 0, 56)}<div style="font-weight:700;font-size:12px;margin-top:6px">{title}</div><span class="dz-ib" style="margin-top:2px">{icon}</span>')
    return (f'<div style="width:140px;height:150px;background:var(--t-surface-high);border-radius:20px;display:flex;flex-direction:column;align-items:center;'
            f'justify-content:center;padding:8px;position:relative">{pinhtml}{inner}</div>')


def wdg_wide(title, artist, icon="⏸", pinhtml="", words=None, ctl=True):
    right = (f'<div style="flex:1;font-size:12.5px;color:var(--t-on-muted)">{words}</div>' if words else
             f'<div style="flex:1;min-width:0"><div style="font-weight:700">{title}</div><div style="font-size:12px;color:var(--t-on-muted)">{artist}</div>'
             f'<div style="display:flex;gap:2px;margin-top:4px"><span class="dz-ib">⏮</span><span class="dz-ib">{icon}</span><span class="dz-ib">⏭</span></div></div>')
    c = cov("SL", 0, 72) if not words else cov("♪", 1, 72)
    return f'<div class="dz-wdg">{pinhtml}{c}{right}</div>'


d_w1 = D(f'<div class="phone dph" style="height:560px">{dc.sb()}<div class="dz-body" style="{wall}">'
         f'<div style="display:flex;gap:16px;padding:16px 16px 0">{wdg_small("Dawn Signal", pinhtml=P(1, "right:-6px;top:-8px"))}<span class="dz-app"></span><span class="dz-app"></span></div>'
         + wdg_wide("Dawn Signal", "Marlow Park", pinhtml=P(2, "right:-6px;top:-8px"))
         + '<div style="display:flex;gap:22px;padding:16px 24px"><span class="dz-app"></span><span class="dz-app"></span><span class="dz-app"></span><span class="dz-app"></span></div>'
         + f'</div>{dc.nav3()}</div>',
         "The home-screen widget, small and wide, playing (C; a surface with no inventory row)",
         [(1, "Small: cover, title, play and pause; a press elsewhere opens the app. REQ-PLR-17"),
          (2, "Wide: cover, title, artist, previous, play and pause, next; it works with the app closed. REQ-PLR-17")], "widget")
d_w2 = D(f'<div class="phone dph" style="height:720px">{dc.sb()}<div class="dz-body" style="{wall};padding-top:4px">'
         + '<div class="dz-tag" style="color:var(--t-on)">paused</div>' + wdg_wide("Dawn Signal", "Marlow Park", "▶", P(1, "right:-6px;top:-8px"))
         + '<div class="dz-tag" style="color:var(--t-on)">nothing playing</div>' + wdg_wide("", "", words="Nothing playing. Tap to choose music.", pinhtml=P(2, "right:-6px;top:-8px"))
         + '<div class="dz-tag" style="color:var(--t-on)">offline</div>' + wdg_wide("", "", words="You’re offline. Downloaded music still plays.", pinhtml=P(3, "right:-6px;top:-8px"))
         + '<div class="dz-tag" style="color:var(--t-on)">the app never opened</div>' + wdg_wide("", "", words="Open Encore once to use this widget.", pinhtml=P(4, "right:-6px;top:-8px"))
         + f'</div>{dc.nav3()}</div>',
         "The wide widget’s states (C; the small one says the same words in its box)",
         [(1, "Paused: Play, the last song kept. REQ-PLR-17"),
          (2, "Nothing playing, in words; a press opens Home. REQ-PLR-17 (proposed card: " + N_WIDGET + ")"),
          (3, "Offline, in the connection strip’s words. REQ-PLR-17, REQ-ONB-06 (proposed card: " + N_WIDGET + ")"),
          (4, "Before the app was ever opened. REQ-PLR-17 (proposed card: " + N_WIDGET + ")")], "widget")
A.extra_surfaces.append(("The home-screen widget", "REQ-PLR-17", [d_w1, d_w2],
                         "REQ-PLR-17 (written 10 Dec 2026) asks for a small and a wide widget, “drawn and approved before built”. The inventory leaves the widget out on purpose "
                         "(its closing note), so it has no S-row: the lead is asked for one (Inventory rows this design needs). Nothing of it is built."))

# ------------------------------------------------------------------ new controls (no area page lists them)
A.control_rows = [
    K("Play here (the line above the mini player while another device plays)", "Z7", "Moves the music to this phone at the same second", "S · asks the server",
      "The line goes; the mini player plays", "REQ-PLR-04, REQ-PLR-10", "EXISTS"),
    K("Next song (a TalkBack and Switch Access action of the mini player)", "Z7", "Skips to the next song, as the sideways swipe does", "I",
      "The mini player shows the next song", "REQ-NFR-27", "MISSING"),
    K("Share these lyrics (inside the Lyrics card)", "Z4", "Opens the phone’s sharing with the lines shown", "L · on the phone",
      "The phone’s share sheet", "REQ-NFR-24, REQ-PLR-06", "PARTIAL"),
    K("A line of synced lyrics", "Z4", "Moves the song to that line", "I", "The song plays from that line", "REQ-PLR-06", "EXISTS"),
    K("Clear queue (at the head of Next in queue)", "Z10", "Removes the songs the person added; the list’s own songs stay", "L · on the phone",
      "Next in queue goes; Next from stays", "REQ-PLR-07", "PARTIAL"),
    K("Play next in the Jam / Add to Jam queue (song menu in a Jam)", "Z10", "Adds the song to the Jam’s list", "S · asks the server",
      "The toast “Added to the Jam”", "REQ-JAM-06", "WRONG"),
    K("A device under Your other devices (Play on)", "Z10", "Moves the music to that device at the same second", "S · asks the server",
      "That device plays; this phone becomes a remote", "REQ-PLR-10", "MISSING"),
    K("Previous, Play or Pause, Next (the widget)", "Z9", "Drives the player with the app closed", "I",
      "The widget shows the new state", "REQ-PLR-17", "MISSING"),
]

# ------------------------------------------------------------------ the rest of the page
A.cards_drawn["REQ-PLR-16"] = "no screen of the player: Crossfade is a row of S-72 Playback settings (REQ-SET-03 lists it), drawn when SET rolls out"
A.cards_drawn["REQ-PLR-17"] = "the home-screen widget, @d_w1@ and @d_w2@ (no inventory row: proposed S-97)"
A.cards_drawn["REQ-PLR-18"] = "no screen of its own: the volume is the phone’s own control; Volume levelling is a row of S-72 Playback settings, drawn when SET rolls out"
A.cards_drawn["REQ-SOC-24"] = "S-37 Share, @d_sh@ and @d_sh_off@ (the link in the phone’s sharing); the page for people without the app is drawn with HST"
A.deferred = [
    ("REQ-PLR-16", "SET", "S-72 Playback", "Crossfade is a setting (off, 1 to 12 s); no player screen changes."),
    ("REQ-PLR-18", "SET", "S-72 Playback", "Volume levelling is a setting; the volume itself is the phone’s, which Encore does not draw."),
    ("REQ-REC-26", "REC", "S-31 Now playing", "The shuffle button’s three states on Now playing (REC-5 uses colours outside the tokens, so it is redrawn with REC)."),
]
A.inv_rows = [("S-97 (proposed)", "Home-screen widget, small and wide: playing, paused, nothing playing, offline, never opened; class C (a phone surface)",
               "REQ-PLR-17 asks for it and for its approval before it is built; the inventory’s closing note leaves the widget out on purpose.", "REQ-PLR-17")]
A.amend = [
    ("req-plr.html, the state table of S-30", "It says the states of S-30 are linked to drawings; no frame of the old design files is labelled S-30 (@d1@ to @d9@ now draw them)."),
    ("REQ-PLR-07, Today EXISTS", "The built queue has one section, “Next up” (queue_sheet.dart:93): “Next in queue” and “Next from &lt;list&gt;” are missing, so Today is PARTIAL at best."),
    ("REQ-PLR-04, Today EXISTS", "Buffering and waiting both show a spinner in the button’s place (mini_player.dart:113-121); the waiting and cannot-play sentences are snackbars, not states of the mini player."),
    ("REQ-SOC-24, Today UNKNOWN", "What Share sends was read on 10 Dec 2026: “&lt;title&gt; by &lt;artist&gt;” and a music.youtube.com address (share_text.dart:9-16); no Encore link."),
    ("Old frames np/waiting, np/cannot, np/other (a-cover-led.html)", "Try again in the strip (REQ-ONB-06 forbids it), a failed song kept with a retry (the app plays the next), a chip for another device (the app has a line with Play here): superseded here by @d_wait@ to @d_other@."),
    ("Old frames devices/one and share/song, share/playlist", "Words the app does not have (REQ-PLR-10 keeps the built ones) and an Encore share sheet (REQ-PLR-11 keeps the system’s): superseded by @d_dev1@ and @d_sh@."),
    ("Old frame tools/speed, labelled “a value”", "Speed left the player (D-23); the frame is no target."),
    ("Requirement drawings PL-1 and PL-2 (req-plr.html)", "They use colours outside the tokens; redrawn here in the tokens with the same words (@d9@, @d_fail@)."),
    ("REQ-ONB-06 and S-90", "The strip sits above the mini player on tab pages (app/lib/app/shell.dart:46) and at the top of Now playing (now_playing_screen.dart:98); these drawings keep both places, and S-90 (ONB) chooses the one place."),
    ("The text scale in the mini player", "It is clamped to 1.2 (mini_player.dart:74-75); 03-design-method asks every screen to work from 0.85 to 2.0. Is a clamp allowed? Not drawn either way."),
    ("The inventory’s closing note", "It leaves the home-screen widget out on purpose; REQ-PLR-17 (10 Dec 2026) asks for it."),
]
A.decided = [
    "The ratings are the four of the index: KEEP, KEEP+ (an existing drawing kept for the arrangement, the named states drawn here), REDESIGN, NEW. KEEP+ is the lead’s “keep with changes” and needs a reason like REDESIGN.",
    "An old frame is kept for its arrangement and its words; its colours are the old files’ own and are not checked. A requirement drawing is kept only if it uses the tokens: PL-3 and REC-1 are kept, PL-1 and PL-2 are redrawn.",
    "Where the old frame and the app disagree, the app wins (D-43) unless a card says otherwise: the song menu keeps the app’s order (REQ-PLR-13), Play on the app’s words (REQ-PLR-10), Share the phone’s own sheet (REQ-PLR-11), a failed song is said and skipped as the app does.",
    "At X one drawing covers a family of states (the player bar’s states, the queue panel’s, the popovers’): the states of Now playing at X point at the bar’s, because REQ-CLT-09 puts the transport in the bar and on the page alike.",
    "While the player waits for the server, its sentence stays on the mini player’s second line (and under the scrubber of Now playing) instead of a snackbar only: the wait can last minutes and a snackbar goes in seconds.",
    "The connection strip is drawn where the app puts it today on each screen; one place for all is S-90’s choice (REQ-ONB-06), made when ONB rolls out.",
    "“a value” of S-35 is the equalizer: the old set drew Speed and the equalizer under that word, and Speed left the player (D-23).",
    "The shared link of REQ-SOC-24 is drawn as https://music.example.org/s/7KQ2PX: a made-up address of the person’s server, never the phone’s.",
    "The widget’s words are proposals (REQ-PLR-17 gives none); the person’s apps in the share sheet are blank circles, so no company’s name or mark is drawn.",
    "Every full phone at C is drawn on the three-button bar, the bar the owner uses (D-83), so a control that would sit under it shows.",
]

# every drawing can be named in the text as @<its variable>@ (resolved to its id and link when the page is written)
A.names.update({k: v for k, v in list(globals().items()) if isinstance(v, str) and v in A.drawings})

if __name__ == "__main__":
    dc.main(A)
