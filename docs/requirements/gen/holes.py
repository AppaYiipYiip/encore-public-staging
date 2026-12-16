from gen import *

NOTE = lambda t: '<div class="ph-card" style="border-left:3px solid var(--e-accent);font-size:12px">' + t + '</div>'
WARN = lambda t: '<div class="ph-card" style="border-left:3px solid #ff8a8a;font-size:12px">' + t + '</div>'
H = lambda t: top(t)


def block(frames_list):
    return '<h3>Drawings of the other states (each is the part of the screen that changes)</h3>\n<div class="frames">\n' + "\n".join(x.strip() for x in frames_list) + "\n</div>\n"


GRP = block([
    stateframe(short(H("Nearby speaker"), NOTE("<b>Encore needs to see phones near you.</b><div style='color:var(--e-on-muted);margin-top:3px'>Allow Nearby devices so Encore can find and connect to phones around you. Nothing is sent to the internet.</div>"), btn("Allow"), btn("Not now", True), h=290),
               "Drawing G-5 · Needs a permission.", "One sentence per permission, then the button; after a refusal, a button to the setting.", "REQ-GRP-14"),
    stateframe(short(H("Nearby speaker"), WARN("<b>Bluetooth is off.</b><div style='color:var(--e-on-muted);margin-top:3px'>Turn it on to find phones near you. Wi-Fi is needed too.</div>"), btn("Turn on Bluetooth"), h=250),
               "Drawing G-6 · Bluetooth or Wi-Fi is off.", "The same shape for Wi-Fi.", "REQ-GRP-14"),
    stateframe(short(H("Nearby speaker"), WARN("<b>This phone cannot start or join a nearby speaker.</b><div style='color:var(--e-on-muted);margin-top:3px'>It needs Google's Play services. Phones on the same Wi-Fi or hotspot can still join.</div>"), btn("Use a Wi-Fi or hotspot instead", True), h=250),
               "Drawing G-7 · This phone cannot do it.", "Says why; the second line and button exist only when the hotspot transport is built.", "REQ-GRP-15"),
    stateframe(short(H("Nearby speaker"), sub("Asking Sara's speaker…"), NOTE("<b>Waiting for Sara…</b><div style='color:var(--e-on-muted);margin-top:3px'>She sees your name and picture and decides.</div>"), btn("Cancel", True), h=250),
               "Drawing G-8 · Waiting to be let in.", "", "REQ-GRP-04"),
    stateframe(short(H("Nearby speaker"), WARN("<b>Sara did not let you in.</b>"), btn("Look for another speaker"), h=230),
               "Drawing G-9 · Refused.", "Said once; nothing was received.", "REQ-GRP-04"),
    stateframe(short(H("Sara's speaker"), card('<div style="display:flex;gap:9px;align-items:center"><div class="ph-cover"></div><div><div style="font-weight:700">Getting the song from Sara…</div><div style="font-size:11px;color:var(--e-on-muted)">60 %. It starts together with the others.</div></div></div>'), h=240),
               "Drawing G-10 · Receiving the first song.", "A guest waits for the file; the song starts everywhere at once.", "REQ-GRP-08"),
    stateframe(short(H("Sara's speaker"), head("Phones"), row("Mia", "In time", "", ""), row("Karim", "Out of reach · trying to rejoin", "grey", ""), NOTE("Guest side of Karim's phone: silence, and \"Trying to rejoin…\" under the song."), h=330),
               "Drawing G-11 · A phone dropped (host's list).", "Karim's phone is marked; the group goes on.", "REQ-GRP-10"),
    stateframe(short(H("Sara's speaker"), WARN("<b>The speaker is full.</b><div style='color:var(--e-on-muted);margin-top:3px'>Eight phones is the most. Nina can try again when one leaves.</div>"), h=240),
               "Drawing G-12 · The group is full (the ninth phone).", "Said to the host and to the phone that asked; the others are not disturbed.", "REQ-GRP-13"),
    stateframe(short(H("Sara's speaker"), WARN("<b>Sara has no internet.</b><div style='color:var(--e-on-muted);margin-top:3px'>The next song is not downloaded, so the speaker plays what it has.</div>"), h=240),
               "Drawing G-13 · The host's internet is lost while a streamed song is next.", "", "REQ-GRP-06, 08"),
    stateframe(short(H("Nearby speaker"), NOTE("<b>The speaker ended.</b><div style='color:var(--e-on-muted);margin-top:3px'>The songs were removed from this phone.</div>"), btn("Start a speaker"), btn("Join a speaker nearby", True), h=290),
               "Drawing G-14 · Ended.", "Everyone is back at the start page.", "REQ-GRP-07"),
])

SOC = block([
    stateframe(short(H("Friends"), '<div style="padding:26px 22px;text-align:center"><div style="font-weight:800;font-size:14px">Add a friend</div><div style="color:var(--e-on-muted);margin-top:6px">Friends can see what you choose to share, and join your Jam without a code.</div></div>', btn("Add a friend"), h=290),
               "Drawing F-5 · Friends: empty.", "", "REQ-SOC-04"),
    stateframe(short(H("Friends"), NOTE("You're offline. Showing your friends as of the last sync."), row("Sara", "Last seen: Sunflower", "", ""), row("Mia", "On another server", "", ""), h=300),
               "Drawing F-6 · Friends: offline.", "The last known list; a friend on another server is shown as last known.", "REQ-SOC-04, REQ-NFR-15"),
    stateframe(short(H(""), '<div class="ph-hero">' + circle_avatar("M", 70, "#6b3b5b") + '<div class="ph-h1">Mia</div></div>', WARN("Mia's server cannot be reached. You are still friends; nothing is lost."), btn("Try again", True), h=330),
               "Drawing F-7 · A friend's server cannot be reached.", "", "REQ-SOC-07"),
    stateframe(short(H("Add a friend"), row("Nina", "Waiting for Nina to accept", "", "Cancel"), row("Karim", "Accepted. You are friends.", "", "✓"), row("Dan", "Dan declined.", "grey", ""), row("Lea", "The code expired. Show a new one.", "grey", "New code"), h=330),
               "Drawing F-8 · Add a friend: waiting, accepted, refused, expired.", "One line each, with what to do next.", "REQ-SOC-03"),
    stateframe(short(H(""), '<div class="ph-hero">' + circle_avatar("R", 70, "#4b6b3b") + '<div class="ph-h1">Ravi</div><div class="ph-sub">On this server</div></div>', '<div style="display:flex;justify-content:center"><span class="ph-chip on">Add friend</span></div>', head("Shared with everyone on this server"), row("Workout mix", "18 songs", "", ""), h=350),
               "Drawing F-9 · Profile: a person on this server who is not a friend.", "Picture, name, Add friend, and only what is set to Everyone.", "REQ-SOC-02, 06"),
    stateframe(short(H(""), '<div class="ph-hero">' + circle_avatar("S", 70, "#6b4b3b") + '<div class="ph-h1">Sara</div></div>', head("Playlists"), row("", "", "grey", ""), row("", "", "grey", ""), WARN("Could not load Sara's playlists."), btn("Try again", True), h=400),
               "Drawing F-10 · Profile: loading, then failed.", "The header is at once from the phone; the sections are grey rows while loading; one sentence and Try again if it fails.", "REQ-SOC-05"),
    stateframe(short(H("Sara"), sheet("Mute Sara", [("For 5 minutes", ""), ("For an hour", ""), ("Until I unmute", "")]), h=300),
               "Drawing F-12 · Mute a friend: the sheet.", "Three durations, the owner's own; nothing else is offered.", "REQ-SOC-18"),
    stateframe(short(H("Muted friends"), row("Sara", "Muted until 3:40 pm", "", "Unmute"), row("Karim", "Muted until I unmute", "", "Unmute"), NOTE("Sara's invitation to a Jam is waiting in your invitations. No notification was shown."), h=330),
               "Drawing F-13 · The list of muted friends.", "Who and until when; an invitation from a muted friend waits quietly and nobody is told.", "REQ-SOC-19"),
    stateframe(short(H("Add a friend"), WARN("<b>This server only.</b><div style='color:var(--e-on-muted);margin-top:3px'>Connections between servers are switched off by whoever runs it. You can still add people on this server.</div>"), btn("Show people on this server"), h=270),
               "Drawing F-11 · The Host switched connections between servers off.", "", "REQ-SOC-12"),
])

PLR = block([
    stateframe(short(top("Library", "", ""), row("Liked Songs", "312 songs", "", ""), row("Road trip", "42 songs", "", ""), row("Late night", "31 songs", "", ""), NOTE("The first second after opening: the lists are there from the phone; the player is not shown until it has something to play, and nothing spins."), h=360),
               "Drawing PL-3 · The player is starting.", "", "REQ-PLR-03"),
])

DLD = block([
    stateframe(short(top("Downloaded", "‹", "⋮"), row("Road trip", "14 of 14 on this phone", "", "✓"), row("Gym", "20 of 20 on this phone", "", "✓"), NOTE("Cannot be downloaded · 0. The age-check refusals were forgotten when the Host switched the sign-in on; tap a song to try it."), h=330),
               "Drawing D-5 · The Host switched the YouTube sign-in on.", "The age-check refusals are forgotten; the songs are tried at the next tap or download.", "REQ-DLD-05"),
])

ONB = block([
    stateframe(short(top("Library", "", ""), NOTE("<b>No server found.</b><div style='color:var(--e-on-muted);margin-top:3px'>This phone is not connected to a server yet.</div>"), btn("Connect to a server"), h=250), "Drawing O-1 · Nothing to show: no server found.", "", "REQ-ONB-10"),
    stateframe(short(top("Library", "", ""), WARN("<b>Your server is not answering.</b><div style='color:var(--e-on-muted);margin-top:3px'>Downloaded songs still play.</div>"), btn("Check your server"), h=250), "Drawing O-2 · Nothing to show: the server is away.", "", "REQ-ONB-10"),
    stateframe(short(top("Library", "", ""), NOTE("<b>Getting your library for the first time…</b><div style='color:var(--e-on-muted);margin-top:3px'>It takes a minute for a big library.</div>"), btn("Try again", True), h=250), "Drawing O-3 · Nothing to show: the first sync has not finished.", "Shown after 3 seconds.", "REQ-ONB-10"),
    stateframe(short(top("Library", "", ""), WARN("<b>This phone could not read its saved music.</b><div style='color:var(--e-on-muted);margin-top:3px'>Your music is safe on your server.</div>"), btn("Rebuild from the server"), btn("Details", True), h=290), "Drawing O-4 · Nothing to show: the phone's data could not be read.", "", "REQ-ONB-10"),
])

ACC = block([
    stateframe(short(top("Home", "", ""), sheet('<div style="padding:2px 16px 6px;display:flex;gap:10px;align-items:center">' + circle_avatar("M", 30, "#3b4f6b") + '<b>Alex</b></div>', [("Add someone", ""), ("What's new", ""), ("Friends  ·  1 request", ""), ("People", ""), ("Settings", ""), ("Sign out", "")]), h=380),
               "Drawing A-1 · The profile menu with the Friends row.", "Only rows whose screen exists; a badge when a friend request waits.", "REQ-ACC-02"),
])

BRW = block([
    stateframe(short(top("Home", "", ""), head("Friends"), row("Sara", "Sunflower · now", "cur", ""), row("Karim", "Last played 2 h ago", "", ""), NOTE("Only friends who chose to share appear; the shelf is absent when there are none."), h=330),
               "Drawing B-1 · The Friends shelf on Home.", "", "REQ-BRW-03"),
])

IMP = block([
    stateframe(short(top("Requests", "‹", ""), NOTE("<b>Connect your download service</b><div style='color:var(--e-on-muted);margin-top:3px'>Looking for it next to your music server…</div>"), btn("I don't have one", True), h=260), "Drawing M-1 · The download service sheet: finding.", "", "REQ-IMP-05"),
    stateframe(short(top("Requests", "‹", ""), NOTE("<b>Found one.</b> Sign in to connect it."), '<div class="ph-card">Username<br>Password</div>', btn("Sign in"), h=300), "Drawing M-2 · The download service sheet: found, signing in.", "A typed address and its check follow the same shape.", "REQ-IMP-05"),
])

LST = block([
    stateframe(short(top("Road trip", "‹", "⋮"), WARN("<b>Your change was not saved.</b><div style='color:var(--e-on-muted);margin-top:3px'>The server turned it down. The list shows what the server has.</div>"), btn("Try again", True), row("Sunflower", "Post Malone", "", ""), h=330),
               "Drawing P-4 · An edit was refused.", "Words; the list returns to the server's truth.", "REQ-LST-09"),
])


# ====================================================================== drawings added in the designs round (10 Dec 2026)
# Helpers shared by the new drawings. All colours come from the page's own tokens; nothing here is a claim about the built app.
def snack(msg, action="Undo", bottom=96, pins=""):
    """The snackbar of the app (zone Z11): a light bar with one action."""
    return (f'<div class="ph-toast" style="bottom:{bottom}px;display:flex;justify-content:space-between;align-items:center;gap:10px">{pins}'
            f'<span>{msg}</span><b style="color:#0a7a4c">{action}</b></div>')


def tog(on=True):
    bg = "var(--e-accent)" if on else "var(--e-surface-high)"
    pos = "right:2px" if on else "left:2px"
    return (f'<span style="display:inline-block;position:relative;width:30px;height:16px;border-radius:8px;background:{bg};flex:none">'
            f'<i style="position:absolute;top:2px;{pos};width:12px;height:12px;border-radius:50%;background:#fff"></i></span>')


def act(t):
    """a text action at the end of a row (Zone Z5), in the accent colour, 48 dp tall in the real app"""
    return f'<span style="font-size:11px;letter-spacing:0;color:var(--e-accent);font-weight:700">{t}</span>'


def _tr(sym, col, label, msg, pinhtml):
    """One transport row (shuffle, previous, play, next, repeat) with the one-line message under it."""
    return ('<div style="margin:8px 12px 0;background:var(--e-surface);border-radius:10px;padding:8px 10px">'
            f'<div style="font-size:10.5px;color:var(--e-on-muted);margin-bottom:4px">{label}</div>'
            '<div style="display:flex;align-items:center;justify-content:space-between;position:relative">'
            f'<span style="position:relative;font-size:20px;color:{col};min-width:34px">{pinhtml}{sym}</span><span style="font-size:15px">⏮</span>'
            '<span style="width:38px;height:38px;border-radius:50%;background:#fff;color:#000;display:grid;place-items:center">▶</span>'
            '<span style="font-size:15px">⏭</span><span style="font-size:15px;color:var(--e-on-muted)">⟲</span></div>'
            f'<div style="font-size:10.5px;margin-top:6px;color:var(--e-on)">{msg}</div></div>')


_G, _M = "var(--e-accent)", "var(--e-on-muted)"
_SHUF = [
    _tr("⤮", _M, "1 · Off", "&ldquo;Shuffle is off&rdquo;  The list plays in its order.", pin(1, "left:-10px;top:-16px")),
    _tr("⤮", _G, "2 · Shuffle", "&ldquo;Shuffle is on&rdquo;  A random order, Fewer repeats.", pin(2, "left:-10px;top:-16px")),
    _tr('⤮<span style="font-size:11px">✦</span>', _G, "3 · Smart Shuffle", "&ldquo;Smart Shuffle is on&rdquo;  Marked suggestions, one in five.", pin(3, "left:-10px;top:-16px")),
    _tr("⤮", _G, "In a Jam, offline, under 10 songs, or Suggestions off", "Two states only: off, shuffle. No third tap.", pin(4, "left:-10px;top:-16px")),
]
rec_shuffle = short(top("Dawn Signal", "⌄", "⋮"), sub("Now playing · the shuffle button, left end of the transport row"), *_SHUF, h=545)

rec_paused = short(top("Queue", "‹", "⋮"), head("Now playing"), row("Glass Hours", "Marlow Park", "cur", "▮▮"),
    WARN("<b>Smart Shuffle paused.</b><div style='color:var(--e-on-muted);margin-top:3px'>Your server cannot be reached, so this is a plain shuffle. It says this once.</div>" + pin(5, "right:-4px;top:-8px")),
    head("Next up · Shuffle"), row("Soft Machine", "Marlow Park", "", "☰"), row("Quiet Orbit", "Marlow Park", "", "☰"), h=330)

_menu_rows = [("Add to Liked Songs", ""), ("Add to playlist", ""), ("Go to radio", "jam"), ("Download", ""), ("Play next", ""), ("Add to queue", ""),
              ("Go to album", ""), ("Go to artist", ""), ("Not for me", "jam"), ("Don&rsquo;t play this artist", "jam")]


def _menu_opt(t, c):
    p = pin(6, "right:12px;top:6px") if t == "Go to radio" else pin(7, "right:12px;top:6px") if t == "Not for me" else pin(8, "right:12px;top:6px") if t.startswith("Don") else ""
    return f'<div class="opt {c}" style="position:relative">{p}{t}</div>'


rec_menu = phone(top("Home", "", ""), head("Because you play Marlow Park"), row("Open Window", "Quiet Harbor · related to Marlow Park", "", "⋮"), row("Lamp Light", "The Lanterns", "", "⋮"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="display:flex;gap:9px;padding:2px 16px 6px;align-items:center;border-bottom:1px solid var(--e-outline)"><div class="ph-cover"></div><div><b>Open Window</b><div style="font-size:11px;color:var(--e-on-muted)">Quiet Harbor · ✦ Suggested</div></div></div>'
    + "".join(_menu_opt(t, c) for t, c in _menu_rows) + '</div>')

rec_radio = phone(top("Queue", "‹", "⋮"),
    sub("Playing from Radio · Marlow Park"),
    head("Now playing"), row("Glass Hours", "Marlow Park", "cur", "▮▮"),
    head("Next up · Radio"),
    row("Open Window", "Quiet Harbor · Because you play Marlow Park", "", "☰", pin(9, "right:-2px;top:-6px")),
    row("Soft Machine", "Marlow Park · from your library", "", "☰"),
    row("Lamp Light", "The Lanterns · New to you", "", "☰"),
    row("Blue Static", "Marlow Park · from your library", "", "☰"),
    row("Salt Wind", "Nina Hale · New to you", "", "☰"),
    row("Quiet Orbit", "Marlow Park · from your library", "", "☰"),
    row("Paper Moon", "The Lanterns · Because you play The Lanterns", "", "☰"),
    '<div style="padding:8px 12px;font-size:11px;color:var(--e-on-muted);position:relative">' + pin(10, "right:-4px;top:2px") + "Fifty songs. Twenty more are added when five are left, so a radio does not end.</div>",
    nav(2))

rec_radio_off = short(top("Home", "", ""), sheet("Open Window", [("Go to radio", "")]),
    '<div class="ph-toast" style="bottom:150px">A radio needs your server, and it cannot be reached. Try again when it can.' + pin(11, "right:-6px;top:-10px") + '</div>', h=300)

_hero_mp = '<div class="ph-hero">' + circle_avatar("MP", 84, "#8f5a2b") + '<div class="ph-h1">Marlow Park</div><div class="ph-sub">1 album</div></div>'
rec_artist_menu = phone(top("", "‹", ""), _hero_mp,
    '<div class="ph-actions"><span class="ico" style="position:relative">' + pin(12, "left:20px;top:-12px") + '⋮</span><span style="margin-left:auto;font-size:18px;color:var(--e-on-muted)">⤮</span><span class="ph-play">▶</span></div>',
    head("Popular"), row("Dawn Signal", "Marlow Park", "", "⋮"), row("Glass Hours", "Marlow Park", "", "⋮"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="padding:2px 16px 6px;border-bottom:1px solid var(--e-outline)"><b>Marlow Park</b><div style="font-size:11px;color:var(--e-on-muted)">Artist</div></div>'
    '<div class="opt">Go to radio</div><div class="opt jam" style="position:relative">' + pin(13, "right:12px;top:6px") + 'Don&rsquo;t play this artist</div>'
    '<div class="opt off">(the rows the page has today stay)</div></div>')

rec_artist_blocked = phone(top("", "‹", ""), _hero_mp,
    '<div class="ph-card" style="border-left:3px solid var(--e-accent);position:relative">' + pin(14, "right:-4px;top:-8px") +
    '<b>Marlow Park is blocked for you.</b><div style="color:var(--e-on-muted);margin-top:3px;font-size:11px">Not suggested, not shuffled. Songs in your own lists are skipped.</div>'
    '<div class="ph-chip on" style="display:inline-block;margin-top:6px">Unblock</div></div>',
    '<div class="ph-actions"><span class="ico">⋮</span><span style="margin-left:auto;font-size:18px;color:var(--e-on-faint)">⤮</span><span class="ph-play" style="opacity:.4">▶</span></div>',
    head("Popular"), row("Dawn Signal", "Blocked", "grey", act("Play anyway")), row("Glass Hours", "Blocked", "grey", act("Play anyway")),
    row("Soft Machine", "Blocked", "grey", act("Play anyway")), row("Quiet Orbit", "Blocked", "grey", act("Play anyway")),
    head("Discography"), row("Slow Light", "Album · 2024", "", "›"),
    snack("Marlow Park blocked", "Undo", 60, pin(15, "right:-4px;top:-10px")), nav(1))

rec_list_blocked = phone(top("Road trip", "‹", "⋮"), '<div class="ph-hero"><div class="ph-mosaic"><i></i><i></i><i></i><i></i></div><div class="ph-h1">Road trip</div><div class="ph-sub">sara · 5 songs</div></div>',
    '<div class="ph-actions"><span class="ico">⋮</span><span style="margin-left:auto;font-size:18px;color:var(--e-accent)">⤮</span><span class="ph-play">▶</span></div>',
    row("Sunflower", "Post Malone", "", "⋮"),
    row("Dawn Signal", "Marlow Park · Blocked", "grey", act("Play anyway"), pin(16, "right:-2px;top:-6px")),
    row("Lamp Light", "The Lanterns", "", "⋮"),
    row("Glass Hours", "Marlow Park · Blocked", "grey", act("Play anyway")),
    row("Salt Wind", "Nina Hale", "", "⋮"),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted);position:relative">' + pin(17, "right:-4px;top:-8px") + "Play, Next and Shuffle skip the two blocked songs. Nothing is removed from the list.</div>",
    nav(2))

rec_jam_blocked = short(top("Jam", "‹", ""),
    '<div class="ph-card" style="border-left:3px solid var(--e-accent);position:relative">' + pin(18, "right:-4px;top:-8px") +
    "<b>You blocked Marlow Park.</b><div style='color:var(--e-on-muted);margin-top:3px;font-size:11px'>In a Jam everybody hears the same list, so their songs still play. You can switch off Play on this phone, or leave the Jam. This is said once.</div></div>",
    row("Dawn Signal", "Marlow Park · Added by Nina", "cur", "⋮"), h=212)

rec_nfm = phone(top("Home", "", ""), head("Because you play Marlow Park"), row("Open Window", "Quiet Harbor · related to Marlow Park", "", "⋮"),
    row("Lamp Light", "The Lanterns · related to Marlow Park", "", "⋮"), row("Soft Machine", "Marlow Park · not played for 4 months", "", "⋮"),
    head("Made for you"), row("Made for you 1", "Marlow Park, Quiet Harbor and more", "", "›"), row("Made for you 2", "The Lanterns and more", "", "›"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="padding:2px 16px 6px;border-bottom:1px solid var(--e-outline)"><b>Not for me</b><div style="font-size:11px;color:var(--e-on-muted)">Open Window · Quiet Harbor</div></div>'
    '<div class="opt" style="position:relative">' + pin(19, "right:12px;top:6px") + 'This song<div style="font-size:10.5px;color:var(--e-on-muted)">Never suggested again.</div></div>'
    '<div class="opt" style="position:relative">' + pin(20, "right:12px;top:6px") + 'This artist: Quiet Harbor<div style="font-size:10.5px;color:var(--e-on-muted)">Not suggested. Their songs in your lists play as before.</div></div>'
    '<div class="opt jam" style="position:relative">' + pin(21, "right:12px;top:6px") + 'Block Quiet Harbor<div style="font-size:10.5px;color:var(--e-on-muted);font-weight:400">Not suggested, and skipped in your lists.</div></div></div>')

rec_hidden = phone(top("Suggestions", "‹", ""),
    head("Blocked artists · 1"), row("Marlow Park", "Blocked 3 days ago", "", act("Unblock"), pin(22, "right:-2px;top:-6px")),
    head("Suggestions you hid · 3 songs, 1 artist"),
    row("Open Window", "Quiet Harbor · yesterday", "", act("Bring back")), row("Paper Boats", "Quiet Harbor · 2 weeks ago", "", act("Bring back")), row("Salt Wind", "Nina Hale · 3 weeks ago", "", act("Bring back")),
    row("Quiet Harbor", "Artist · hidden 5 days ago", "", act("Bring back"), pin(23, "right:-2px;top:-6px")),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted)">A block or a hidden song belongs to you and follows you to your other phones.</div>')

rec_hidden_empty = short(top("Suggestions", "‹", ""), head("Blocked artists"),
    '<div style="padding:12px 22px;text-align:center;color:var(--e-on-muted);font-size:11.5px;position:relative">' + pin(24, "right:2px;top:-10px") + 'You have not blocked anyone. Block an artist from their page or from the Not for me sheet.</div>',
    head("Suggestions you hid"), '<div style="padding:8px 22px;text-align:center;color:var(--e-on-muted);font-size:11.5px">Nothing hidden yet.</div>', h=300)

rec_cold = short('<div style="padding:10px 14px;font-size:20px;font-weight:800">Good evening</div>',
    '<div class="ph-card" style="font-size:11.5px;position:relative">' + pin(25, "right:-4px;top:-8px") + "<b>Just starting out.</b><div style='color:var(--e-on-muted);margin-top:2px'>The more you listen, the better this gets.</div></div>",
    head("Start with something"), row("Marlow Park", "Artist · 1 album", "", "›"), row("The Lanterns", "Artist · 1 album", "", "›"),
    head("Made from your library"),
    '<div style="display:flex;gap:8px;padding:0 12px;position:relative">' + pin(26, "right:-4px;top:-16px") +
    '<div style="flex:1"><div class="ph-cover" style="width:100%;height:70px;background:linear-gradient(135deg,#2f6b55,#1d3b4f)"></div><div style="font-size:11px;font-weight:700">Made for you 1</div><div style="font-size:10px;color:var(--e-on-muted)">Made from your library</div></div>'
    '<div style="flex:1"><div class="ph-cover" style="width:100%;height:70px;background:linear-gradient(135deg,#6b4b3b,#2f2f55)"></div><div style="font-size:11px;font-weight:700">Made for you 2</div><div style="font-size:10px;color:var(--e-on-muted)">Made from your library</div></div></div>',
    '<div style="padding:8px 12px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(27, "right:-4px;top:2px") + "Made last night at 3:10 am · your server cannot be reached, so these are the last ones</div>", nav(0), h=480)

REC_FRAMES = frames([
    figure(rec_shuffle, "<b>Drawing REC-5 · The shuffle button, its three states and the fallback (S-31, S-17, S-18, S-14).</b> The same button and states sit on the transport row of Now playing (Z9) and on the action row of a list (Z6).", [
        (1, "Off: the list plays in its order; grey. <em>REQ-REC-26</em>"),
        (2, "Shuffle: green; the style of Settings, Playback. <em>REQ-REC-11, 26</em>"),
        (3, "Smart Shuffle: green with a sparkle; the third tap. <em>REQ-REC-12, 26</em>"),
        (4, "Where the third state does not exist: the button has two states and no message about the missing one. <em>REQ-REC-12, 26</em>")]),
    figure(rec_paused, "<b>Drawing REC-6 · Smart Shuffle while the server cannot be reached (S-33).</b> The list goes on as a plain shuffle and the queue says so once.", [
        (5, "One sentence, once; the song that plays next still plays. <em>REQ-REC-12, 30</em>")]),
    figure(rec_menu, "<b>Drawing REC-7 · A suggestion&rsquo;s menu (S-34).</b> Three rows are added to the song menu the app has; the rest stays as built. Not for me appears only on a suggestion.", [
        (6, "Go to radio, on every song&rsquo;s menu. <em>REQ-REC-14</em>"),
        (7, "Not for me opens the sheet of REC-14. <em>REQ-REC-16, 29</em>"),
        (8, "Don&rsquo;t play this artist blocks at once and shows Undo (REC-11). <em>REQ-REC-27, 28</em>")]),
    figure(rec_radio, "<b>Drawing REC-8 · A radio (S-33).</b> First sound within 2 s; every row says why.", [
        (9, "The place it plays from says Radio and the seed. <em>REQ-REC-14, 15</em>"),
        (10, "It does not end; the app does not show a count of what is left. <em>REQ-REC-15</em>")]),
    figure(rec_radio_off, "<b>Drawing REC-9 · Go to radio with no server.</b> The row stays; the tap says why in one sentence.", [
        (11, "A snackbar, never a dead row and never silence. <em>REQ-REC-22, 30</em>")]),
    figure(rec_artist_menu, "<b>Drawing REC-10 · The artist page&rsquo;s three dots (S-19).</b> The dots are in the action row under the picture (Z6); the sheet is Z10.", [
        (12, "The three dots of the artist page. <em>REQ-REC-28</em>"),
        (13, "Don&rsquo;t play this artist; no question first, because Undo is offered. <em>REQ-REC-28</em>")]),
    figure(rec_artist_blocked, "<b>Drawing REC-11 · The artist page just after the block (S-19).</b> Shuffle and Play are dimmed; the songs are greyed with Play anyway.", [
        (14, "The banner says what the block does and carries Unblock. <em>REQ-REC-28</em>"),
        (15, "Undo for 5 seconds, then the snackbar goes. <em>REQ-REC-16, 28</em>")]),
    figure(rec_list_blocked, "<b>Drawing REC-12 · A list that holds a blocked artist&rsquo;s songs (S-17, S-18, S-15).</b> The rows are greyed, not removed.", [
        (16, "Blocked in place of the artist&rsquo;s name; Play anyway plays that one song once. <em>REQ-REC-28</em>"),
        (17, "Play, Next and Shuffle skip them; the list keeps its songs. <em>REQ-REC-28</em>")]),
    figure(rec_jam_blocked, "<b>Drawing REC-13 · A block inside a Jam (S-50).</b> The queue is shared, so nothing is skipped; the phone says so once.", [
        (18, "Said once; Leave and Play on this phone are the Jam page&rsquo;s own controls. <em>REQ-REC-28</em>")]),
    figure(rec_nfm, "<b>Drawing REC-14 · The Not for me sheet (from a suggestion).</b> Three choices, from the lightest to the strongest.", [
        (19, "This song: never suggested again; the row leaves at once. <em>REQ-REC-16, 29</em>"),
        (20, "This artist: not suggested; their songs in the person&rsquo;s own lists play as before. <em>REQ-REC-16, 29</em>"),
        (21, "Block: as REC-10 and REC-11. <em>REQ-REC-28, 29</em>")]),
    figure(rec_hidden, "<b>Drawing REC-15 · Settings, Privacy, Suggestions: what was blocked and hidden (S-72).</b> One tap brings each back.", [
        (22, "Unblock; the songs return at the next suggestion run. <em>REQ-REC-17, 28</em>"),
        (23, "Bring back, one tap each. <em>REQ-REC-17</em>")]),
    figure(rec_hidden_empty, "<b>Drawing REC-16 · The same page with nothing blocked or hidden.</b> A sentence on how to, never an empty page.", [
        (24, "The two empty lines say what puts something here. <em>REQ-REC-17, 28</em>")]),
    figure(rec_cold, "<b>Drawing REC-17 · Home for a person just starting out, made from the library, and the age of the shelves (S-10).</b> No empty shelf and no spinner.", [
        (25, "One line, only below 20 plays. <em>REQ-REC-18</em>"),
        (26, "Every shelf item names its source; here the library. <em>REQ-REC-05, 08</em>"),
        (27, "When the shelves were made, and that they are the last ones; shown only when the server is not reachable. <em>REQ-REC-22, 30</em>")]),
])


# ---------------------------------------------------------------- ACC: the owner's section of the app (D-81)
def _line(mark, name, state, col="var(--e-accent)", todo=""):
    todo_html = f'<div style="font-size:10.5px;color:var(--e-on)">{todo}</div>' if todo else ""
    return ('<div style="display:flex;gap:9px;align-items:flex-start;padding:6px 0;border-bottom:1px solid var(--e-outline)">'
            f'<span style="width:16px;text-align:center;color:{col};font-weight:800;flex:none">{mark}</span>'
            f'<div style="flex:1"><div style="font-weight:600;font-size:12px">{name}</div><div style="font-size:10.5px;color:var(--e-on-muted)">{state}</div>{todo_html}</div></div>')


_OK, _WARN, _BAD = "var(--e-accent)", "#e8a33a", "var(--e-danger)"
_stat_ok = ('<div class="ph-card" style="position:relative">' + pin(1, "right:-6px;top:-10px")
            + _line("✓", "Music server", "Working · 22 songs")
            + _line("✓", "Songs from the web (YouTube)", "Working")
            + _line("✓", "Free space", "212 GB · about 40,000 songs fit")
            + _line("✓", "Last backup", "Last night, 3:10 am")
            + _line("!", "Version 0.9.4", "An update is waiting", _WARN, "Update it on the admin pages.")
            + _line("✓", "People", "3 people · 5 devices") + '</div>')

acc_owner = phone(top("Your server", "‹", ""),
    '<div style="padding:0 14px 2px;font-size:10.5px;color:var(--e-on-muted)">Only you see this part. Members see the rest.</div>',
    head("Status"), _stat_ok,
    head("Quick"),
    row("Invite someone", "Makes a link that works once", "", "›", pin(2, "right:-2px;top:-6px")),
    row("Pause keeping songs and imports", "Imports for 3 people would wait", "", tog(False), pin(3, "right:-2px;top:-6px")),
    row("Away from home", "Working · https://maple.example.net", "", "›", pin(4, "right:-2px;top:-6px")),
    btn("Open the admin pages", True, pin(5, "right:-2px;top:-8px")),
    nav(2))

acc_pause = short(top("Your server", "‹", ""),
    '<div class="ph-card" style="border-left:3px solid #e8a33a;position:relative">' + pin(6, "right:-4px;top:-8px") +
    "<b>Keeping songs and imports are paused.</b><div style='color:var(--e-on-muted);margin-top:3px;font-size:11px'>Since 3:12 pm. Imports for 3 people are waiting. Everyone can still play.</div>"
    '<div class="ph-chip on" style="display:inline-block;margin-top:6px">Resume</div></div>',
    head("Quick"), row("Invite someone", "Makes a link that works once", "", "›"),
    row("Pause keeping songs and imports", "Paused since 3:12 pm", "", tog(True), pin(7, "right:-2px;top:-6px")),
    snack("Paused for everybody", "Undo", 12, pin(8, "right:-4px;top:-10px")), h=345)

acc_needs = phone(top("Your server", "‹", ""),
    '<div class="ph-card" style="position:relative">' + pin(9, "right:-6px;top:-10px")
    + _line("✕", "Music server", "Not working", _BAD, "It is not answering. Restart it on the admin pages.")
    + _line("✓", "Songs from the web (YouTube)", "Working")
    + _line("!", "Free space", "4 GB left, under 5 GB", _WARN, "Free some space or add a disk.")
    + _line("!", "Last backup", "3 days ago", _WARN, "Open the admin pages to see why.")
    + _line("✓", "People", "3 people · 5 devices") + '</div>',
    btn("Open the admin pages", False, pin(10, "right:-2px;top:-8px")),
    '<div style="padding:6px 14px;font-size:10.5px;color:var(--e-on-muted)">Restart, update and restore are done on the admin pages, with a keyboard and a question first.</div>',
    head("Quick"), row("Invite someone", "Makes a link that works once", "", "›"),
    row("Pause keeping songs and imports", "Imports for 3 people would wait", "", tog(False)),
    nav(2))

acc_bell = phone(top("What's new", "‹", ""),
    '<div class="ph-card" style="position:relative;border-left:3px solid var(--e-danger)">' + pin(11, "right:-6px;top:-8px")
    + "<b>Your server needs you</b><div style='font-size:11px;color:var(--e-on-muted);margin-top:2px'>The music server is not answering. Open the admin pages to restart it.</div><div style='font-size:10px;color:var(--e-on-muted);margin-top:3px'>4 min ago · only owners see this</div></div>",
    '<div class="ph-card" style="border-left:3px solid #e8a33a"><b>Your server needs you</b><div style="font-size:11px;color:var(--e-on-muted);margin-top:2px">4 GB of free space left.</div><div style="font-size:10px;color:var(--e-on-muted);margin-top:3px">2 h ago · only owners see this</div></div>',
    '<div class="ph-card"><b>Riley Park joined</b><div style="font-size:11px;color:var(--e-on-muted);margin-top:2px">With the invitation you made on Tuesday.</div></div>',
    nav(0))

acc_notif = short(top("Notifications", "‹", ""),
    head("Choose what may reach the notification shade"),
    row("New music on your server", "Off", "", tog(False)), row("New releases", "Off", "", tog(False)),
    row("Your server needs you", "Only owners see this row. Off.", "", tog(False), pin(12, "right:-2px;top:-6px")),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted)">Android asks for its notification permission only when you switch one of these on.</div>', h=330)

acc_link_fail = short(top("Your server", "‹", ""), btn("Open the admin pages", False, pin(13, "right:-2px;top:-8px")),
    '<div class="ph-toast" style="bottom:70px">Your server has no address that works from here. Join your home Wi-Fi, or set up Away from home on the admin pages.' + pin(14, "right:-6px;top:-10px") + '</div>', h=270)

ACC_FRAMES = frames([
    figure(acc_owner, "<b>Drawing ACC-2 · Your server, as an owner sees it (S-71).</b> One app: the status card and the quick rows are added above what a member already sees (REQ-ACC-09 to 12). Figures are examples.", [
        (1, "Six lines from the same health route as the web Home; each has a state and, when it needs the owner, one thing to do. <em>REQ-ACC-10, 15</em>"),
        (2, "Invite someone: the dialog that exists. <em>REQ-ACC-11</em>"),
        (3, "A switch that acts at once; the line says what it would do to other people first. <em>REQ-ACC-11</em>"),
        (4, "Away from home is a status line: working or not set up; setting it up is on the admin pages. <em>REQ-ACC-12, 14</em>"),
        (5, "Open the admin pages: the browser, at the home or away address. <em>REQ-ACC-12</em>")]),
    figure(acc_pause, "<b>Drawing ACC-3 · After Pause.</b> The switch acted; the page says what is paused and for whom; Undo for 5 seconds.", [
        (6, "A standing banner until it is resumed, with Resume. <em>REQ-ACC-11</em>"),
        (7, "The switch shows its state at once; the server is told behind it. <em>REQ-ACC-11</em>"),
        (8, "Undo for 5 seconds. <em>REQ-ACC-11</em>")]),
    figure(acc_needs, "<b>Drawing ACC-4 · When the server needs the owner (S-71).</b> A line that is not working says what to do; destructive and slow jobs stay on the admin pages.", [
        (9, "Not working, needs you, working: three marks and three words, never colour alone. <em>REQ-ACC-10, 15</em>"),
        (10, "The one button for everything that is not quick: Restart, update, restore, away from home, backups. <em>REQ-ACC-12</em>")]),
    figure(acc_bell, "<b>Drawing ACC-5 · The bell, for an owner (S-24).</b> A member sees none of these entries.", [
        (11, "An entry that says what to do; cleared when it works again. <em>REQ-ACC-13</em>")]),
    figure(acc_notif, "<b>Drawing ACC-6 · Settings, Notifications, for an owner (S-72).</b> One more row than a member has.", [
        (12, "A phone notification only when the owner switched this on; off by default. <em>REQ-ACC-13, 15</em>")]),
    figure(acc_link_fail, "<b>Drawing ACC-7 · Open the admin pages with no address that works from here.</b>", [
        (13, "The button stays; it never opens a dead page. <em>REQ-ACC-12</em>"),
        (14, "One sentence with what to do. <em>REQ-ACC-12, 15</em>")]),
])


# ---------------------------------------------------------------- CLT: a browser and a television, drawn (D-79, design only)
_TINTS = ["linear-gradient(135deg,#2f6b55,#1d3b4f)", "linear-gradient(135deg,#6b4b3b,#2f2f55)", "linear-gradient(135deg,#3b4f6b,#4b2f55)",
          "linear-gradient(135deg,#6b3b5e,#3b2f1d)", "linear-gradient(135deg,#55662f,#1d3b4f)", "linear-gradient(135deg,#8f5a2b,#2b1a0e)"]


def _wtile(i, name, sub, size="100%", pinhtml=""):
    return (f'<div style="position:relative">{pinhtml}<div style="width:{size};aspect-ratio:1/1;border-radius:6px;background:{_TINTS[i % 6]}"></div>'
            f'<div style="font-weight:700;font-size:11px;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{name}</div>'
            f'<div style="color:#9a9aa3;font-size:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{sub}</div></div>')


def _bar(pins=("", "", "")):
    """the player bar of a wide window: the mini player (Z7) and the transport (Z9) in one strip"""
    return ('<div style="display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.5fr) minmax(0,1fr);align-items:center;gap:8px;margin:14px -14px -12px;padding:8px 14px;background:#1b1b20;border-top:1px solid #2a2a30;position:relative">'
            f'<div style="display:flex;align-items:center;gap:6px;min-width:0;position:relative">{pins[0]}<div style="width:30px;height:30px;border-radius:4px;flex:none;background:{_TINTS[0]}"></div>'
            '<div style="min-width:0"><div style="font-weight:700;font-size:10.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">Blue Static</div><div style="color:#9a9aa3;font-size:9.5px;white-space:nowrap">Marlow Park</div></div></div>'
            f'<div style="text-align:center;position:relative;white-space:nowrap">{pins[1]}<span style="color:#19E68C">⤮</span>&nbsp;&nbsp;⏮&nbsp;&nbsp;<span style="display:inline-block;width:24px;height:24px;border-radius:50%;background:#fff;color:#000;line-height:24px">▶</span>&nbsp;&nbsp;⏭&nbsp;&nbsp;<span style="color:#9a9aa3">⟲</span>'
            '<div style="display:flex;gap:5px;align-items:center;justify-content:center;font-size:9px;color:#9a9aa3;margin-top:3px">0:04<div style="width:50%;height:3px;background:#3a3a44;border-radius:2px"><div style="width:20%;height:3px;background:#fff;border-radius:2px"></div></div>3:41</div></div>'
            f'<div style="text-align:right;color:#9a9aa3;position:relative;white-space:nowrap">{pins[2]}☰&nbsp;&nbsp;🔈<span style="display:inline-block;width:34px;height:3px;background:#3a3a44;border-radius:2px;vertical-align:middle;margin-left:4px"></span></div></div>')


_SIDE = ["Home", "Search", "Your Library"]
clt_web_home = browser("home.example.net", _SIDE, "Home",
    '<div style="display:flex;align-items:center;justify-content:space-between;position:relative"><div style="font-size:17px;font-weight:800">Good evening</div>'
    '<div style="display:flex;gap:8px;align-items:center;position:relative">' + pin(1, "left:-30px;top:-6px") + '<span class="ph-chip" style="background:#26262c;border-radius:12px;padding:3px 9px">Jam</span><span style="color:#9a9aa3">🔔</span><span style="color:#9a9aa3">⚙</span>' + circle_avatar("S", 26) + '</div></div>'
    '<div style="display:flex;gap:8px;margin:8px 0">' + '<span style="background:#26262c;border-radius:12px;padding:3px 9px">Playlists</span><span style="background:#26262c;border-radius:12px;padding:3px 9px">Albums</span></div>'
    '<div style="background:#1b1b20;border-radius:8px;padding:8px 10px;margin-bottom:10px;position:relative">' + pin(2, "right:-6px;top:-8px") + '<b>Your Year in Music</b> <span style="color:#9a9aa3">Your minutes, favourites and listener type</span></div>'
    '<div style="font-weight:800;font-size:13px;margin-bottom:6px">New on the server</div>'
    '<div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;position:relative">' + pin(3, "right:-8px;top:-18px")
    + _wtile(0, "Slow Light", "2024 · Marlow Park") + _wtile(1, "Night Market", "2023 · The Lanterns") + _wtile(2, "Low Tide", "2022 · Quiet Harbor") + _wtile(3, "Glass Hours", "2021 · Marlow Park") + '</div>'
    + _bar((pin(4, "left:-4px;top:-14px"), pin(5, "left:40%;top:-14px"), pin(6, "right:0;top:-14px"))))

clt_web_lib = browser("home.example.net/library", _SIDE, "Your Library",
    '<div style="display:flex;align-items:center;justify-content:space-between"><div style="font-size:17px;font-weight:800">Your Library</div><div style="position:relative">' + pin(7, "left:-28px;top:-6px") + '<span style="color:#9a9aa3">⌕</span>&nbsp;&nbsp;<span style="color:#9a9aa3">＋</span></div></div>'
    '<div style="display:flex;gap:7px;margin:8px 0;position:relative">' + pin(8, "right:-4px;top:-8px")
    + '<span style="background:#19E68C;color:#000;border-radius:12px;padding:3px 9px;font-weight:700">Playlists</span>' + "".join(f'<span style="background:#26262c;border-radius:12px;padding:3px 9px">{t}</span>' for t in ("Artists", "Albums", "Liked")) + '</div>'
    '<div style="display:flex;justify-content:space-between;font-size:10.5px;color:#9a9aa3;margin-bottom:8px"><span>Only your music</span><span style="color:#19E68C">Show the whole server</span><span style="position:relative">' + pin(9, "left:-26px;top:-6px") + 'A–Z &nbsp;▦</span></div>'
    '<div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px">'
    + _wtile(0, "Liked Songs", "Playlist · 312 songs") + _wtile(1, "Road trip", "Playlist · 42 songs") + _wtile(2, "Late night", "Playlist · 31 songs") + _wtile(3, "Marlow Park", "Artist")
    + _wtile(4, "Slow Light", "Album · Marlow Park") + _wtile(5, "Night Market", "Album · The Lanterns") + _wtile(0, "Quiet Harbor", "Artist") + _wtile(1, "Low Tide", "Album") + '</div>'
    + _bar())

clt_web_np = browser("home.example.net/playing", _SIDE, "Home",
    '<div style="display:grid;grid-template-columns:132px minmax(0,1fr) 124px;gap:14px;position:relative">'
    '<div style="position:relative">' + pin(10, "right:6px;top:6px") + f'<div style="width:132px;height:132px;border-radius:8px;background:{_TINTS[0]}"></div></div>'
    '<div style="min-width:0"><div style="color:#9a9aa3;font-size:9.5px">PLAYING FROM Slow Light</div><div style="font-size:18px;font-weight:800;margin:3px 0;white-space:nowrap">Dawn Signal</div><div style="color:#9a9aa3">Marlow Park</div>'
    '<div style="display:flex;gap:5px;align-items:center;font-size:9px;color:#9a9aa3;margin:14px 0 10px;position:relative">' + pin(11, "left:-24px;top:-5px") + '0:04<div style="flex:1;height:3px;background:#3a3a44;border-radius:2px"><div style="width:20%;height:3px;background:#fff;border-radius:2px"></div></div>3:41</div>'
    '<div style="position:relative;font-size:14px;white-space:nowrap">' + pin(12, "left:-24px;top:5px") + '<span style="color:#19E68C">⤮</span>&nbsp;&nbsp;⏮&nbsp;&nbsp;<span style="display:inline-block;width:28px;height:28px;border-radius:50%;background:#fff;color:#000;line-height:28px;text-align:center">▶</span>&nbsp;&nbsp;⏭&nbsp;&nbsp;<span style="color:#9a9aa3">⟲</span>&nbsp;&nbsp;<span style="color:#19E68C">♥</span></div></div>'
    '<div style="position:relative;min-width:0">' + pin(13, "right:-8px;top:-8px")
    + '<div style="display:flex;gap:10px;font-weight:700;border-bottom:1px solid #2a2a30;padding-bottom:5px"><span style="color:#19E68C">Queue</span><span style="color:#9a9aa3">Lyrics</span></div>'
    '<div style="padding:5px 0;border-bottom:1px solid #202026"><b style="color:#19E68C">Glass Hours</b><div style="color:#9a9aa3;font-size:9.5px">Marlow Park</div></div>'
    '<div style="padding:5px 0;border-bottom:1px solid #202026"><b>Soft Machine</b><div style="color:#9a9aa3;font-size:9.5px">Marlow Park</div></div>'
    '<div style="padding:5px 0;border-bottom:1px solid #202026"><b>Quiet Orbit</b><div style="color:#9a9aa3;font-size:9.5px">Marlow Park</div></div>'
    '<div style="padding:5px 0"><b>Paper Moon</b><div style="color:#9a9aa3;font-size:9.5px">The Lanterns</div></div></div></div>'
    '<div style="margin-top:14px;background:#1b1b20;border-radius:8px;padding:8px 10px;color:#9a9aa3;font-size:10px;position:relative">' + pin(14, "right:-6px;top:-10px") + 'Space plays and pauses · the arrows move 10 seconds · the media keys work · the tab title shows the song</div>')


def tv(inner, label=""):
    """a television screen, 16:9, drawn at a ten-foot size; the frame is the page's own .browser box without its bar"""
    return ('<div class="browser" style="width:100%;max-width:100%;aspect-ratio:16/9;position:relative;border:5px solid #2b2b31;border-radius:12px;background:#0b0b0f;overflow:hidden;font-size:10px;color:#EDEDEF">'
            + inner + '</div>')


def _rail(active):
    items = [("⌂", "Home"), ("⌕", "Search"), ("▤", "Your Library"), ("⚙", "Settings")]
    out = ['<div style="position:absolute;left:0;top:0;bottom:0;width:86px;background:#13131a;padding:18px 0;display:flex;flex-direction:column;gap:14px;align-items:center">']
    for i, (ic, t) in enumerate(items):
        col = "#19E68C" if t == active else "#9a9aa3"
        out.append(f'<div style="text-align:center;color:{col};font-size:9px"><div style="font-size:18px">{ic}</div>{t}</div>')
    out.append("</div>")
    return "".join(out)


def _focus(inner, w=96):
    return (f'<div style="position:relative;width:{w}px;transform:scale(1.07);transform-origin:left top;outline:3px solid #fff;outline-offset:2px;border-radius:6px;'
            f'box-shadow:0 0 0 7px rgba(25,230,140,.55)">{inner}</div>')


def _ttile(i, name, sub, w=96, focus=False, pinhtml=""):
    t = (f'{pinhtml}<div style="width:{w}px;height:{w}px;border-radius:6px;background:{_TINTS[i % 6]}"></div>'
         f'<div style="font-weight:700;font-size:10px;margin-top:3px;width:{w}px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">{name}</div>'
         f'<div style="color:#b5b5bd;font-size:9px;width:{w}px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">{sub}</div>')
    return _focus(t, w) if focus else f'<div style="position:relative;width:{w}px">{t}</div>'


clt_tv_home = tv(_rail("Home")
    + '<div style="position:absolute;left:108px;top:12px;right:20px"><div style="font-size:18px;font-weight:800">Good evening</div>'
    '<div style="font-weight:700;font-size:12px;margin:8px 0 8px;color:#b5b5bd">Continue</div>'
    '<div style="display:flex;gap:14px;position:relative">' + pin(1, "left:-14px;top:-18px") + _ttile(0, "Slow Light", "Marlow Park", 64, True) + _ttile(1, "Road trip", "Playlist", 64) + _ttile(2, "Liked Songs", "312 songs", 64) + _ttile(3, "Marlow Park", "Artist", 64) + _ttile(4, "Late night", "Playlist", 64) + '</div>'
    '<div style="font-weight:700;font-size:12px;margin:12px 0 8px;color:#b5b5bd;position:relative">' + pin(2, "left:-24px;top:-3px") + 'New on the server</div>'
    '<div style="display:flex;gap:14px">' + _ttile(5, "Night Market", "The Lanterns", 64) + _ttile(0, "Low Tide", "Quiet Harbor", 64) + _ttile(1, "Glass Hours", "Marlow Park", 64) + _ttile(2, "Paper Moon", "The Lanterns", 64) + _ttile(3, "Blue Static", "Marlow Park", 64) + '</div></div>'
    '<div style="position:absolute;right:16px;top:16px;color:#b5b5bd;font-size:9px;text-align:right">' + pin(3, "left:-24px;top:-4px") + '▲ ▼ ◀ ▶ move · OK opens<br>Back goes back, and always works</div>')

clt_tv_np = tv(
    '<div style="position:absolute;left:30px;top:24px;width:170px">' + f'<div style="width:170px;height:170px;border-radius:8px;background:{_TINTS[0]}"></div></div>'
    '<div style="position:absolute;left:222px;top:24px;right:30px"><div style="color:#b5b5bd;font-size:9px">PLAYING FROM Slow Light</div><div style="font-size:26px;font-weight:800;margin:4px 0">Dawn Signal</div><div style="color:#b5b5bd;font-size:13px">Marlow Park</div>'
    '<div style="display:flex;gap:8px;align-items:center;font-size:10px;color:#b5b5bd;margin:22px 0 14px;position:relative">' + pin(4, "left:46%;top:-18px") + '0:04<div style="flex:1;height:5px;background:#3a3a44;border-radius:3px"><div style="width:20%;height:5px;background:#fff;border-radius:3px"></div></div>3:41</div>'
    '<div style="display:flex;gap:26px;align-items:center;font-size:20px;position:relative">' + pin(5, "left:96px;top:-18px")
    + '<span style="color:#19E68C">⤮</span><span>⏮</span><span style="display:inline-block;width:42px;height:42px;border-radius:50%;background:#fff;color:#000;line-height:42px;text-align:center;outline:3px solid #fff;outline-offset:3px;box-shadow:0 0 0 8px rgba(25,230,140,.55)">▶</span><span>⏭</span><span style="color:#b5b5bd">⟲</span></div></div>'
    '<div style="position:absolute;left:30px;right:30px;bottom:34px;color:#b5b5bd;font-size:10px;position:absolute"><b style="color:#EDEDEF">Up next</b> &nbsp; Glass Hours · Soft Machine · Quiet Orbit' + pin(6, "left:-26px;top:-4px") + '</div>'
    '<div style="position:absolute;left:30px;right:30px;bottom:8px;color:#b5b5bd;font-size:9px">OK plays and pauses · ◀ ▶ rewind and fast-forward · ▼ up next · Back closes · the screen stays awake while a song plays</div>')

CLT_FRAMES = frames([
    figure(clt_web_home, "<b>Drawing CLT-1 · Home in a browser window (S-10, class X).</b> The phone's tab bar becomes a side list; the mini player and the transport become one bar across the bottom.", [
        (1, "The profile, bell, settings and Jam stay at the top right of the page (Z3). <em>REQ-CLT-09</em>"),
        (2, "The same cards and shelves as the phone, in more columns; nothing is hidden because the window is wide. <em>REQ-CLT-09</em>"),
        (3, "A shelf shows as many tiles as fit; a click opens, there is no hover-only control. <em>REQ-CLT-09</em>"),
        (4, "The playing song: a click opens Now playing (Z7). <em>REQ-CLT-09</em>"),
        (5, "Shuffle, previous, play, next, repeat, with the scrubber under them (Z9). <em>REQ-CLT-09</em>"),
        (6, "Queue and volume: a wide window has a volume control, a phone uses its keys. <em>REQ-CLT-09</em>")]),
    figure(clt_web_lib, "<b>Drawing CLT-2 · Your Library in a browser window (S-14, class X).</b> The same chips, sort and A to Z, as a grid.", [
        (7, "Search and Create at the top right (Z3). <em>REQ-CLT-09</em>"),
        (8, "The same filter chips; one is on. <em>REQ-CLT-09</em>"),
        (9, "Sort and the list or grid switch. <em>REQ-CLT-09</em>")]),
    figure(clt_web_np, "<b>Drawing CLT-3 · Now playing in a browser window (S-31, class X).</b> Three columns instead of a scrolling page: the cover, the controls, the queue or the lyrics.", [
        (10, "The cover, large; it is never cut. <em>REQ-CLT-09</em>"),
        (11, "The scrubber with times. <em>REQ-CLT-09</em>"),
        (12, "The same transport row as the phone, with the same shuffle states. <em>REQ-CLT-09, REQ-REC-26</em>"),
        (13, "Queue and Lyrics side by side with the player, because a wide window has the room. <em>REQ-CLT-09</em>"),
        (14, "Keyboard and media keys work; a browser tab is the lock screen. <em>REQ-CLT-09</em>")]),
    figure(clt_tv_home, "<b>Drawing CLT-4 · Home on a television (S-10, class T, 960 by 540 dp).</b> A rail at the left, shelves in rows, one control with its focus drawn.", [
        (1, "The focus: a white outline and a green halo, never colour alone; it moves with the arrows. <em>REQ-CLT-09</em>"),
        (2, "A shelf is one row; down goes to the next row. <em>REQ-CLT-09</em>"),
        (3, "The remote's hints are on the screen; Back always works. <em>REQ-CLT-03, 09</em>")]),
    figure(clt_tv_np, "<b>Drawing CLT-5 · Now playing on a television (S-31, class T).</b> The centre press plays and pauses, left and right rewind and fast-forward, and the screen does not go ambient.", [
        (4, "The scrubber is read, not dragged; left and right move it. <em>REQ-CLT-03, 09</em>"),
        (5, "The focus starts on Play and Pause. <em>REQ-CLT-03, 09</em>"),
        (6, "Down moves to Up next. <em>REQ-CLT-09</em>")]),
])

CLT_VOICE = table(["You say", "Encore does", "What the person sees or is told", "Class"], [
    ("\"Play music on Encore\" (no name)", "Resumes what was playing; with nothing to resume, plays the most recent list; with no history, plays Liked Songs shuffled.", "The mini player appears; with no songs at all: \"Your Encore library is empty. Add some music first.\"", "S within 2 s at home"),
    ("\"Play <i>a song</i> on Encore\" / \"Play <i>a song</i> by <i>an artist</i> on Encore\"", "Searches the person's own server and plays the best match, without asking which; the words \"by\" and the artist narrow it.", "The player opens on that song; the app never asks a follow-up question by voice.", "S within 2 s at home"),
    ("\"Play <i>an album</i> on Encore\"", "Plays the album from track one, in order.", "The album page's list, the song on top.", "S"),
    ("\"Play <i>an artist</i> on Encore\"", "Plays the artist's songs the server holds, shuffled (the artist page's Play).", "The artist's songs in the queue.", "S"),
    ("\"Play my playlist <i>a name</i> on Encore\"", "Finds the person's own playlist by name through search and plays it in its order.", "The playlist's songs in the queue.", "S"),
    ("\"Play something I like on Encore\"", "Plays Liked Songs shuffled; when suggestions are on, a mix made for the person (REQ-REC-07).", "\"Made for you\" or \"Liked Songs\" as the place it plays from.", "S"),
    ("\"Play a radio from <i>an artist</i> on Encore\"", "Starts a radio (REQ-REC-14); needs the server.", "\"Radio · <i>an artist</i>\" as the place it plays from.", "S"),
    ("\"Pause\", \"Next\", \"Previous\", \"Shuffle on\"", "The same media-session commands the lock screen uses; Shuffle on sets the shuffle (REQ-REC-26).", "The player, as on the lock screen.", "I"),
    ("A name Encore cannot find", "Plays nothing and changes nothing that was playing.", "One sentence on the phone: \"I could not find <i>a name</i> in your Encore library.\"", "S"),
    ("Any request while the server cannot be reached", "Plays a match among the downloaded songs; otherwise nothing.", "\"Your server cannot be reached, so only downloaded music can play.\"", "S within 4 s"),
    ("Anything that changes the account or the server (a setting, an invitation, a block, a sign-out)", "Nothing: a voice request only plays, pauses and moves.", "Nothing.", "—"),
])


# ---------------------------------------------------------------- ONB: Connect and Join states the old drawings do not show (10 Dec 2026)
# The old drawings (docs/design/directions) already show Join in every state, Sign in (wrong password, not answering, another server), Sign in again,
# Pick a server, Sign in on a TV and Update needed. Only the three states below have no drawing anywhere.
def _field(label, value="", err="", pinhtml="", secret=False):
    line = "var(--e-danger)" if err else "var(--e-outline)"
    v = "&bull;" * 8 if secret else value
    e = f'<div style="font-size:10.5px;color:var(--e-danger);margin-top:3px">&#9888; {err}</div>' if err else ""
    return (f'<div style="margin:7px 14px;position:relative">{pinhtml}<div style="font-size:10px;color:var(--e-on-muted)">{label}</div>'
            f'<div style="border-bottom:1.5px solid {line};padding:3px 0;font-size:12px">{v or "&nbsp;"}</div>{e}</div>')


def _welcome_top():
    return ('<div style="text-align:center;padding:6px 14px 0"><div style="font-size:16px;color:var(--e-accent)">&#9646;&#9646;&#9646;&#9646;</div>'
            '<div style="font-size:15px;font-weight:800">Welcome to Encore</div>'
            '<div style="font-size:10.5px;color:var(--e-on-muted)">Your music, from your own server.</div></div>')


def _go(label, busy=False, pinhtml="", alt=False):
    bg = "var(--e-surface-high)" if alt else "var(--e-accent)"
    fg = "var(--e-on)" if alt else "var(--e-on-accent)"
    o = ";opacity:.85" if busy else ""
    return (f'<div style="margin:10px 14px 0;position:relative">{pinhtml}<div style="background:{bg};color:{fg};border-radius:24px;padding:13px;'
            f'text-align:center;font-weight:800;font-size:12px{o}">{label}</div></div>')


def _msg(html_, col="var(--e-danger)", pinhtml="", mark="&#9888;"):
    return f'<div style="margin:8px 14px 0;font-size:11px;color:{col};position:relative">{pinhtml}{mark} {html_}</div>'


on_busy = short(_welcome_top(), _field("Server address", "192.168.1.10:4533"), _field("Username", "sam"), _field("Password", "", secret=True),
                _go("&#9696; Looking for your server…", True, pin(1, "right:-6px;top:-8px")), h=300)
on_https = short(_welcome_top(), _field("Server address", "music.example.net", "An address on the internet must start with https://. Add it, or ask whoever runs the server.", pin(2, "right:-6px;top:-4px")),
                 _field("Username", ""), _field("Password", "", secret=True), _go("Connect"), h=335)
on_join_made = short('<div style="text-align:center;padding:4px 14px 0"><div style="font-size:15px;font-weight:800">Join Maple Street</div><div style="font-size:10.5px;color:var(--e-on-muted)">Riley invited you. Choose a username and a password: that is all.</div></div>',
                     _field("Username", "sam"), _field("Password", "", secret=True),
                     _msg("Your account &ldquo;sam&rdquo; is made, but signing in did not work just now. Tap &ldquo;I already have an account&rdquo; and sign in with the name and password you just chose.", pinhtml=pin(3, "right:-16px;top:-6px")),
                     _go("Join"), _go("I already have an account", False, pin(4, "right:-6px;top:-8px"), True), h=370)

ON_FRAMES = frames([
    figure(on_busy, "<b>Drawing ON-1 · Connect: working (S-03).</b> No old drawing shows the page while it works. The button says each step; the fields cannot be edited meanwhile.", [
        (1, "One line per step, as built: Looking for your server…, Reaching Home…, Looking at your library…, Saving…. <em>REQ-ONB-16</em>")]),
    figure(on_https, "<b>Drawing ON-2 · Connect: an address that cannot be used is refused before anything is sent (S-03).</b> The sentence is a PROPOSAL; the one as built says &ldquo;(music.example.net is not a private address)&rdquo;.", [
        (2, "Under the field it is about, in words a stranger knows; nothing is sent while the field is wrong, so the password never leaves the phone. <em>REQ-ONB-16</em>")]),
    figure(on_join_made, "<b>Drawing ON-3 · Join: the account is made but the first sign-in failed (S-02).</b> The old drawings show success only; the invitation is used up here, so the page must say how to go on.", [
        (3, "Says what is true (the account exists) and what to tap. <em>REQ-ONB-02, 16</em>"),
        (4, "The way on as a button (PROPOSAL; today it is a text button below Join). <em>REQ-ONB-16</em>")]),
])

ONB_SENTENCES = table(["Where", "When", "As built (read from the code)", "Class"], [
    ("Connect", "The username or password is refused", "&ldquo;The server is there, but the username or password was not accepted.&rdquo;", "S"),
    ("Connect", "The address does not answer", "&ldquo;Can't reach <i>host</i>. Are you on the same network (or connected through Tailscale)?&rdquo; The old drawing of this state says &ldquo;Can't reach your server. Are you on the same Wi-Fi as your server?&rdquo;: no product name.", "S"),
    ("Connect", "Another server answers at the address", "The service makes &ldquo;Another server answers at <i>host</i>, not the one you know.&rdquo;, but the page replaces every network failure with the sentence above, so this one is never shown. The old drawing says &ldquo;Another server answers at this address, not yours. Your password was not sent to it.&rdquo;", "S"),
    ("Connect", "An address on the internet without https", "&ldquo;Servers reached over the internet must use https:// (<i>host</i> is not a private address).&rdquo; Shown under the field, before anything is sent.", "I"),
    ("Connect", "A field is empty", "&ldquo;Enter your server address&rdquo;, &ldquo;Enter your username&rdquo;, &ldquo;Enter your password&rdquo;, under the field.", "I"),
    ("Connect", "Paste with nothing to read in the clipboard", "A snackbar: &ldquo;No setup link found. Copy the message you were sent, then tap here again.&rdquo;", "I"),
    ("Join", "The server named in the link is another server", "&ldquo;This is not the server that invited you. Ask for a new invitation.&rdquo;", "S"),
    ("Join", "The invitation is used up or expired", "&ldquo;This invitation is not valid any more. Ask whoever sent it for a new one.&rdquo;", "S"),
    ("Join", "Too many tries; a server fault", "&ldquo;Too many tries. Wait a minute and try again.&rdquo;; &ldquo;The server is having trouble. Try again in a minute.&rdquo;", "S"),
    ("Join", "The password would go over plain http to the internet", "&ldquo;Your password was not sent.&rdquo; and the https sentence.", "I"),
    ("Join", "The account is made, the first sign-in failed", "&ldquo;Your account &ldquo;<i>name</i>&rdquo; is made, but signing in did not work just now. Tap &ldquo;I already have an account&rdquo; and sign in with the name and password you just chose.&rdquo;", "S"),
])


# ---------------------------------------------------------------- HST: the Jam link page (W-11) as a browser on a phone (10 Dec 2026)
_JL_BG, _JL_FG, _JL_MUTED, _JL_ACC = "#0e1110", "#f1f4f2", "#a7b1ab", "#19e68c"


def _jl(url, *inner, h=420):
    """A page a stranger's phone gets from the server (the shell of join_page.py: a dark page, one column, 48 px button), under a browser's address bar."""
    bar = (f'<div style="margin:4px 10px 0;background:#1b1f1d;border-radius:14px;padding:6px 10px;font-size:10px;color:{_JL_MUTED};white-space:nowrap;overflow:hidden;'
           f'text-overflow:ellipsis">&#128274; {url}</div>')
    body = f'<div style="background:{_JL_BG};color:{_JL_FG};padding:14px 18px;line-height:1.5;font-size:12px">' + "".join(inner) + '</div>'
    return short(bar, body, h=h)


def _jl_head(title):
    return (f'<div style="font-size:9px;letter-spacing:.12em;color:{_JL_ACC};font-weight:700;margin:6px 0 10px">ENCORE</div>'
            f'<div style="font-size:19px;font-weight:700;line-height:1.2;margin-bottom:8px">{title}</div>')


def _jl_p(t, muted=False, pinhtml=""):
    c = f"color:{_JL_MUTED};" if muted else ""
    return f'<div style="margin:0 0 10px;{c}position:relative">{pinhtml}{t}</div>'


_JL_LINK = '<div style="font:10px/1.4 ui-monospace,Menlo,Consolas,monospace;border:1px solid #2a302d;border-radius:8px;padding:9px;word-break:break-all;margin:0 0 10px;position:relative">'

jl_valid = _jl("home.example.net/encore/jam/K7Q4M-9XP2T", _jl_head("A Jam on Maple Street"), _jl_p("This is a link to a Jam: listening together in Encore."),
               f'<div style="display:inline-block;background:{_JL_ACC};color:#05140d;font-weight:700;padding:14px 18px;border-radius:9px;margin:2px 0 12px;position:relative">' + pin(1, "right:-8px;top:-8px") + 'Open in Encore</div>',
               _jl_p("Or copy this link and paste it in Encore, in the &ldquo;Jam code&rdquo; box:"),
               _JL_LINK + pin(2, "right:-6px;top:-8px") + 'https://home.example.net/encore/jam/K7Q4M-9XP2T?id=3f9a…</div>',
               _jl_p("To join you need an account on Maple Street. If you have none, ask whoever sent you this link for an invitation.", False, pin(3, "right:-20px;top:-4px")),
               _jl_p("This page cannot tell whether the Jam is still on. Encore says so when you press Join.", True, pin(4, "right:-20px;top:-4px")), h=480)
jl_noorigin = _jl("home.example.net/encore/jam/K7Q4M-9XP2T", _jl_head("A Jam on Maple Street"), _jl_p("This is a link to a Jam: listening together in Encore."),
                  _jl_p("Copy the link you were sent and paste it in Encore, in the &ldquo;Jam code&rdquo; box.", False, pin(5, "right:-20px;top:-4px")),
                  _jl_p("To join you need an account on Maple Street. If you have none, ask whoever sent you this link for an invitation."),
                  _jl_p("This page cannot tell whether the Jam is still on. Encore says so when you press Join.", True), h=375)
jl_dead = _jl("home.example.net/encore/jam/oops", _jl_head("This link did not open"), _jl_p("It is not a whole Jam link of this server. Ask for it again.", False, pin(6, "right:-20px;top:-4px")), h=200)

HST_FRAMES = frames([
    figure(jl_valid, "<b>Drawing JL-1 · The Jam link page, a whole link (W-11).</b> What a phone's browser shows when a Jam link opens in it. The wording is as built (<code>jam_page.py</code>); the picture is drawn from the code, not captured.", [
        (1, "One 48 dp button that hands the link to the app (an Android intent). <em>REQ-JAM-09, REQ-CLT-01</em>"),
        (2, "The link to copy, selectable with one tap, for a phone where the button does nothing. <em>REQ-JAM-09</em>"),
        (3, "Says an account on this server is needed and what to do without one. <em>REQ-JAM-09</em>"),
        (4, "Says what the page cannot know: it looks nothing up, so a chat app that previews the link uses nothing up. <em>REQ-JAM-09</em>")]),
    figure(jl_noorigin, "<b>Drawing JL-2 · The Jam link page, address not confirmed (W-11).</b> When the page cannot be sure of the address the visitor used, it offers no button.", [
        (5, "Only the instruction to paste, never a button that could point somewhere else. <em>REQ-JAM-09</em>")]),
    figure(jl_dead, "<b>Drawing JL-3 · The Jam link page, a link that is not a whole link (W-11).</b> One page for every address that is not a whole Jam link; it names nothing.", [
        (6, "The same words for every dead link, so nothing can be guessed against it. <em>REQ-JAM-09</em>")]),
])
# ====================================================================== DLD: every state of a download and the offline rules (round 2, 10 Dec 2026)
# Every sentence is the app's own (read in domain/download_line.dart, download_stop_words.dart, connection_banner.dart, playability.dart,
# playback_engine.dart, storage_widgets.dart) or the old drawing's; the numbers are samples. Nothing here is a picture of the running app.
def _pbar(pct, dim=False):
    c = "var(--e-on-faint)" if dim else "var(--e-accent)"
    return f'<div style="height:3px;background:var(--e-outline);border-radius:2px;margin:5px 0 3px"><i style="display:block;height:3px;width:{pct}%;background:{c};border-radius:2px"></i></div>'


def _dl(name, state, pct=None, button="", reasons=(), pinhtml="", dim=False, mark=""):
    r = "".join(f'<div style="font-size:10.5px;color:var(--e-on-muted)">{x}</div>' for x in reasons)
    b = f'<div style="padding:6px 0 2px">{button}</div>' if button else ""
    bar = _pbar(pct, dim) if pct is not None else ""
    m = f'<span style="color:var(--e-accent);margin-right:5px">{mark}</span>' if mark else ""
    return (f'<div style="padding:6px 34px 6px 12px;position:relative;border-bottom:1px solid var(--e-outline)">{pinhtml}<div style="font-weight:700;font-size:12px">{m}{name}</div>'
            f'<div style="font-size:11px;color:var(--e-on-muted)">{state}</div>{bar}{r}{b}</div>')


def _strip(text, pinhtml="", cross_pin="", bottom=False):
    b = 44 if bottom is True else bottom
    pos = f"position:absolute;left:0;right:0;bottom:{b}px;" if bottom else "position:relative;"
    return (f'<div style="{pos}display:flex;align-items:center;gap:8px;background:var(--e-surface-high);padding:7px 12px;font-size:11px">'
            f'{pinhtml}<span style="color:#e8a33a;flex:none">&#9729;</span><span style="flex:1;padding-right:30px">{text}</span><span style="color:var(--e-on-muted);flex:none;position:relative;padding:0 2px">{cross_pin}&times;</span></div>')


def _set(a, b="", end="", pinhtml=""):
    return ('<div style="display:flex;align-items:center;gap:8px;padding:6px 12px;position:relative">' + pinhtml
            + f'<div style="flex:1;min-width:0"><div style="font-size:12.5px;font-weight:600">{a}</div>'
            + (f'<div style="font-size:10.5px;color:var(--e-on-muted)">{b}</div>' if b else "")
            + f'</div><span style="font-size:11px;color:var(--e-on-muted);flex:none">{end}</span></div>')


def _sopt(t, small="", pinhtml="", cls=""):
    s = f'<div style="font-size:10.5px;color:var(--e-on-muted);margin-top:1px">{small}</div>' if small else ""
    return f'<div class="opt {cls}" style="position:relative;padding-right:38px">{pinhtml}{t}{s}</div>'


def _note(t, pinhtml=""):
    return f'<div style="position:relative;padding:8px 34px 8px 12px;font-size:10.5px;color:var(--e-on-muted)">{pinhtml}{t}</div>'


_STOP = act("Stop")
_BEHIND = lambda: (top("Prog snob", "&lsaquo;", "&#8942;"), sub("Riley &bull; 217 songs &bull; 14 h 02 min"),
                   '<div style="padding:4px 12px;font-size:11px;color:var(--e-on-muted)">12 of 217 on this phone &middot; 40 ready on your server</div>',
                   find("Find in playlist"), row("Nude", "Radiohead &middot; In Rainbows", "", "&#8942;"), row("Paranoid Android", "Radiohead &middot; OK Computer", "", "&#8942;"),
                   row("Sky and Sand", "Paul Kalkbrenner", "", "&#8942;"))

# ---- S-16: the lines of what is coming
dl_flight = short(top("Downloaded", "&lsaquo;", "&#8942;"), head("Downloading"),
    _dl("Focus", "Waiting its turn on your server", None, _STOP, pinhtml=pin(1, "right:8px;top:6px")),
    _dl("Workout", "Getting it on your server &middot; 40 of 217 ready", 18, _STOP, pinhtml=pin(2, "right:8px;top:6px")),
    _dl("Prog snob", "12 of 217 on this phone &middot; 40 ready on your server", 6, _STOP, pinhtml=pin(3, "right:8px;top:6px")),
    _dl("Late night drive", "Downloading to this phone &middot; 30 of 40", 75, _STOP, pinhtml=pin(4, "right:8px;top:6px")),
    _dl("Road trip", "12 of 40 on this phone &middot; waiting for Wi-Fi", 30, _STOP, pinhtml=pin(5, "right:8px;top:6px")), h=500)
dl_stop = short(top("Downloaded", "&lsaquo;", "&#8942;"), head("Downloading"),
    _dl("Fairouz mornings", "Stopping&hellip;", 33, "", pinhtml=pin(1, "right:8px;top:6px"), dim=True),
    _dl("Prog snob", "Stopped &middot; 12 of 217 on this phone &middot; 40 ready on your server", None, act("Resume"), pinhtml=pin(2, "right:8px;top:6px")),
    _dl("Workout", "Stopped &middot; 0 of 217 on this phone &middot; 118 ready on your server", None, act("Resume")),
    _note("The app was closed and opened again: the rows are as they were left. Nothing restarts by itself.", pin(3, "right:8px;top:6px")), h=355)
dl_fail = short(top("Downloaded", "&lsaquo;", "&#8942;"), head("Downloading"),
    _dl("Time machine", "7 of 10 on this phone &middot; 3 songs did not come", 70, act("Retry"),
        reasons=("Nude: YouTube is resting.", "Reckoner: YouTube is resting.", "Weird Fishes: not found."), pinhtml=pin(1, "right:8px;top:6px")),
    _dl("Berlin Calling", "10 of 12 on this phone &middot; 2 songs did not come", 83, act("Retry"),
        reasons=("Nude: Interrupted before it finished.", "Reckoner: The server no longer has this song."), pinhtml=pin(2, "right:8px;top:6px")),
    head("Downloaded"),
    _dl("Wish You Were Here", "Downloaded &bull; 10 songs", None, "", pinhtml=pin(3, "right:8px;top:6px"), mark="&#10003;"), h=400)
dl_off = short(top("Downloaded", "&lsaquo;", "&#8942;"), head("Downloading"),
    _dl("Prog snob", "12 of 217 on this phone &middot; waiting for a connection", 6, "", pinhtml=pin(2, "right:8px;top:6px")),
    _dl("Workout", "Waiting for a connection", None, ""),
    _dl("Late night drive", "30 of 40 on this phone &middot; waiting for a connection", 75, ""),
    _note("One cause for the whole screen: the strip's own. Nothing is red; what is on the phone keeps its count and its bar.", pin(3, "right:8px;top:6px")),
    _strip("You're offline. Downloaded music still plays.", pin(1, "left:-4px;top:-8px"), "", True), nav(2), h=420)
dl_away = short(top("Downloaded", "&lsaquo;", "&#8942;"), head("Downloading"),
    _dl("Prog snob", "12 of 217 on this phone &middot; waiting for your server", 6, "", pinhtml=pin(2, "right:8px;top:6px")),
    _dl("Workout", "Waiting for your server", None, ""),
    _dl("Late night drive", "30 of 40 on this phone &middot; waiting for your server", 75, ""),
    _note("Internet found, the server silent. The same words in the strip and in every line."),
    _strip("Can't reach your server.", pin(1, "left:-4px;top:-8px"), "", True), nav(2), h=420)

# ---- S-17 and the sheet (S-96)
dl_page = short(top("Late night drive", "&lsaquo;", "&#8942;"), sub("Riley &bull; 10 songs &bull; 58 min"),
    '<div style="padding:4px 12px;font-size:11px;color:var(--e-on-muted);position:relative">' + pin(1, "right:4px;top:2px") + "2 of 10 on this phone &middot; 4 ready on your server</div>",
    '<div class="ph-actions" style="position:relative">' + pin(2, "left:4px;top:-4px") + '<span style="width:34px;height:34px;border-radius:50%;border:2px dashed #e8a33a;display:inline-flex;align-items:center;justify-content:center;font-size:14px">&#8595;</span><span style="color:var(--e-on-muted);font-size:11px">Download</span><span class="ph-play">&#9654;</span></div>',
    find("Find in playlist"), row("Nude", "Radiohead &middot; In Rainbows", "", "&#8942;"), row("Paranoid Android", "Radiohead &middot; OK Computer", "", "&#8942;"), row("Sky and Sand", "Paul Kalkbrenner", "", "&#8942;"), h=370)
dl_sheet = short(*_BEHIND(), '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="padding:2px 38px 6px 16px;border-bottom:1px solid var(--e-outline);position:relative">' + pin(1, "right:10px;top:10px") + '<div style="font-weight:700;font-size:14px">Prog snob</div><div style="font-size:11px;color:var(--e-on-muted)">12 of 217 on this phone &middot; 40 ready on your server</div></div>'
    + _sopt("Stop", "Keeps the 12 songs on this phone. Your server goes on saving the rest.", pin(2, "right:10px;top:8px"))
    + _sopt("Remove download", "Takes this download off this phone. You are asked first.", pin(3, "right:10px;top:8px"))
    + _sopt("Keep downloaded", "", pin(4, "right:10px;top:8px")) + "</div>", h=520)
dl_sheet_stopped = short(*_BEHIND(), '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="padding:2px 16px 6px;border-bottom:1px solid var(--e-outline)"><div style="font-weight:700;font-size:14px">Prog snob</div><div style="font-size:11px;color:var(--e-on-muted)">Stopped - 12 of 217</div></div>'
    + _sopt("Resume", "Copies the rest to this phone.", pin(5, "right:12px;top:8px"))
    + _sopt("Remove download", "Takes this download off this phone. You are asked first.") + _sopt("Keep downloaded") + "</div>", h=520)
dl_question = short(*_BEHIND(), '<div class="ph-dim"></div>',
    '<div style="position:absolute;left:16px;right:16px;top:150px;background:var(--e-surface-high);border-radius:14px;padding:16px 16px 10px;box-shadow:0 8px 24px rgba(0,0,0,.6)">'
    '<div style="font-weight:700;font-size:14px;margin-bottom:8px;position:relative">' + pin(6, "right:-8px;top:-12px") + "Remove Prog snob from this phone?</div>"
    '<div style="font-size:11.5px;margin-bottom:8px">The 12 songs on this phone (340 MB) are deleted, and the rest will not be downloaded.</div>'
    '<div style="font-size:11px;color:var(--e-on-muted);margin-bottom:10px">Your music stays on your server and you can download it again. A song that another download also has stays on this phone.</div>'
    '<div style="display:flex;justify-content:flex-end;gap:18px;font-weight:700;position:relative">' + pin(7, "right:-10px;top:-16px") + '<span style="color:var(--e-accent)">Cancel</span><span style="color:var(--e-accent)">Remove</span></div></div>', h=520)

# ---- S-72: Downloads & storage, and the pause it explains
dl_storage = short(top("Downloads &amp; storage", "&lsaquo;", ""),
    sub("Download playlists and albums to listen without a connection. Changes on your server reach the downloaded copies by themselves.", True),
    head("DOWNLOAD QUALITY"), _set("Quality", "Applies to new downloads. Opus 160 kbps &middot; transparent for most listening", "High"),
    _set("Download over Wi-Fi only", "Avoid using mobile data for downloads.", tog(True)),
    head("ON THIS PHONE"),
    '<div style="margin:6px 12px;background:rgba(232,163,58,.16);border:1px solid rgba(232,163,58,.5);border-radius:8px;padding:9px 11px;font-size:11.5px;display:flex;gap:9px;position:relative">' + pin(1, "right:-6px;top:-8px")
    + '<span style="color:#e8a33a">&#9208;</span><span>Downloads are paused: the storage limit of 5.00 GB is reached. Raise it in Settings or remove something you no longer need.</span></div>',
    _set("86 songs downloaded", "3.4 GB &bull; 7.65 GB free on the phone"),
    _set("Storage limit", "5 GB - downloads pause when it is reached.", "&rsaquo;", pin(2, "right:8px;top:6px")),
    '<div style="padding:4px 12px;font-size:11px;color:var(--e-on-muted);position:relative">' + pin(3, "right:4px;top:2px") + "Late night drive &middot; Playlist &bull; High</div>",
    btn("Remove all downloads", True, pin(4, "left:-2px;top:-8px")), h=540)

DL_FRAMES = frames([
    figure(dl_flight, "<b>Drawing DL-1 · A download that is coming: waiting, running, waiting for Wi-Fi (S-16).</b> One line per download, the phone's own number first. The lines are the app's own (<code>download_line.dart</code>); the names and numbers are samples.", [
        (1, "Waiting its turn on your server: nothing is on the way yet. Stop is under the line. <em>REQ-DLD-07</em>"),
        (2, "Getting it on your server: the songs are fetched on the server first. <em>REQ-DLD-07</em>"),
        (3, "Both numbers, the phone's first (the stages overlap). <em>REQ-DLD-07</em>"),
        (4, "The server has everything: the phone is copying it, with a bar. <em>REQ-DLD-07</em>"),
        (5, "The phone's own reason for waiting (here the Wi-Fi-only setting): its words replace the server's half. <em>REQ-DLD-07, 09</em>")]),
    figure(dl_stop, "<b>Drawing DL-2 · Stop: stopping, stopped, kept after the app is closed (S-16).</b> Stop is the phone's copy only; what is kept plays offline.", [
        (1, "The moment after Stop: no button, the bar dimmed, nothing red; it ends by itself. <em>REQ-DLD-07</em>"),
        (2, "Stopped, files kept, Resume in Stop's place. A stopped song is not a failure: no reason, no Retry. <em>REQ-DLD-06, 07</em>"),
        (3, "The stop is stored: the rows are as left, nothing restarts by itself, not when the connection comes back. <em>REQ-DLD-06</em>")]),
    figure(dl_fail, "<b>Drawing DL-3 · Songs that did not come, each with its reason, and a finished download (S-16).</b> The phone names the first three and says how many more.", [
        (1, "\"3 songs did not come\", the songs named with the server's reason, and Retry, which is the person's choice. <em>REQ-DLD-03, 04, 06</em>"),
        (2, "A file the phone could not take says why in the phone's words; the text the downloader recorded is never shown. <em>REQ-DLD-04</em>"),
        (3, "Finished: \"Downloaded &bull; 10 songs\", a check, nothing to press. <em>REQ-DLD-07</em>")]),
    figure(dl_off, "<b>Drawing DL-4 · Offline (no network, or no internet found): the lines wait for a connection (S-16).</b> What is on the phone is kept; the page says one cause once.", [
        (1, "The strip says it once, above the tab bar. <em>REQ-DLD-07, REQ-ONB-06</em>"),
        (2, "Every line says the same reason: \"waiting for a connection\". <em>REQ-DLD-07</em>"),
        (3, "They continue by themselves when the connection is back; the strip goes at once. <em>REQ-DLD-14</em>")]),
    figure(dl_away, "<b>Drawing DL-5 · The internet is found but the server does not answer (S-16).</b> The same page, the other cause.", [
        (1, "\"Can't reach your server.\" says the cause. <em>REQ-ONB-06</em>"),
        (2, "Every line says \"waiting for your server\". <em>REQ-DLD-07</em>")]),
    figure(dl_page, "<b>Drawing DL-6 · A playlist's page while it downloads (S-17).</b> The same line under the playlist's own line, and a Download button that shows the stage.", [
        (1, "The line is the one of the Downloaded list; the page shows it only while the download is not complete. <em>REQ-DLD-07</em>"),
        (2, "The Download button: a turning ring while a stage runs, a dashed ring while a reason holds it, a solid ring with a pause mark when stopped, a filled circle when done; a tap opens the sheet. <em>REQ-DLD-07</em>")]),
    figure(dl_sheet, "<b>Drawing DL-7 · The download's sheet while songs are coming (S-96).</b> Opened by the Download button of a playlist or an album.", [
        (1, "Its own line, so the sheet says what it is about. <em>REQ-DLD-07</em>"),
        (2, "Stop keeps what is on the phone and does not delete anything. <em>REQ-DLD-06, 10</em>"),
        (3, "Remove download, the one row that deletes; it asks first. <em>REQ-DLD-10</em>"),
        (4, "Keep downloaded closes the sheet and changes nothing. <em>REQ-DLD-10</em>")]),
    figure(dl_sheet_stopped, "<b>Drawing DL-8 · The sheet of a stopped download (S-96).</b> Stop's row becomes Resume in the same place.", [
        (5, "Resume copies the rest to this phone; Try again now is not here: a stopped download sends no asks. <em>REQ-DLD-06</em>")]),
    figure(dl_question, "<b>Drawing DL-9 · The question before a download is removed (S-96).</b> It reads the download as it is when it is answered.", [
        (6, "Says what is deleted and that the music stays on the server. <em>REQ-DLD-10</em>"),
        (7, "Cancel changes nothing; Remove deletes. <em>REQ-DLD-10</em>")]),
    figure(dl_storage, "<b>Drawing DL-10 · Downloads &amp; storage when the storage limit is reached (S-72).</b> The page of the picture (the quality, Wi-Fi only, the limit) with its pause banner and the list of downloads below it.", [
        (1, "Amber, not red: downloads are paused, music still plays. When the phone itself is nearly full the sentence is \"Downloads are paused: your phone is almost full. Free some space and they continue by themselves.\" <em>REQ-DLD-09</em>"),
        (2, "The limit; a choice opens a dialog. <em>REQ-DLD-09</em>"),
        (3, "One line per download, its kind and its quality. <em>REQ-DLD-09</em>"),
        (4, "Remove all downloads asks first. <em>REQ-DLD-10</em>")]),
])
# ---- offline: the pages that keep working (S-14, S-17, S-18, S-11) and the one sentence of a tap
_chk = '<span class="ck">&#10003;</span>'
off_lib = short(top("Your Library", "", "&#8942;"),
    chips(["Playlists", "Albums", "Artists", "Downloads"], 0),
    row("Liked Songs", "Playlist &bull; 248 songs", "", ""), row("Late night drive", "Playlist &bull; 10 songs", "", _chk, pin(2, "right:2px;top:-6px")),
    row("Road trip", "Not downloaded", "grey", "", pin(3, "right:2px;top:-6px")), row("Fairouz mornings", "Not downloaded", "grey", ""), row("Focus", "Not downloaded", "grey", ""),
    _strip("You're offline. Downloaded music still plays.", pin(1, "left:-4px;top:-8px"), "", True), nav(2), h=430)
off_pl = short(top("Late night drive", "&lsaquo;", "&#8942;"),
    row("Nude", "Radiohead &middot; In Rainbows", "", _chk, pin(1, "right:2px;top:-6px")),
    row("Paranoid Android", "Not downloaded", "grey", "", pin(2, "right:2px;top:-6px")),
    row("Sky and Sand", "Paul Kalkbrenner &middot; Berlin Calling", "", _chk),
    row("Veridis Quo", "Not downloaded", "grey", ""),
    snack("Not downloaded. Connect to play it.", "", 100, pin(3, "right:-4px;top:-10px")),
    _strip("You're offline. Downloaded music still plays.", "", "", True), nav(2), h=420)
off_next = short(top("Nude", "&#8964;", "&#8942;"), sub("Playing from Late night drive"),
    '<div style="margin:10px auto;width:120px;height:120px;border-radius:8px;background:#3b4f6b"></div>',
    '<div style="text-align:center;font-weight:700">Nude</div><div style="text-align:center;font-size:11px;color:var(--e-on-muted)">Radiohead</div>',
    '<div style="display:flex;justify-content:center;gap:22px;font-size:20px;padding:12px;position:relative">' + pin(1, "right:26px;top:6px") + '<span>&#10542;</span><span>&#9198;</span><span>&#9654;</span><span>&#9197;</span><span>&#10227;</span></div>',
    snack("The next songs are not downloaded. Connect to play them.", "", 12, pin(2, "right:-4px;top:-10px")), h=380)
off_search = short(top("Search", "", ""), '<div class="ph-find" style="margin:4px 12px;position:relative">' + pin(1, "right:4px;top:-8px") + "&#8981; Search your music</div>",
    '<div style="display:flex;justify-content:space-between;padding:8px 12px 0;font-weight:700;font-size:12px"><span>Recent searches</span><span style="color:var(--e-accent)">Clear</span></div>',
    row("pink floyd", "", "", "&times;"), row("daft punk", "", "", "&times;"),
    head("Browse all"),
    '<div style="position:relative">' + pin(2, "right:4px;top:-12px") + '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:4px 12px;opacity:.45">'
    + "".join(f'<div style="height:44px;border-radius:6px;background:{c};padding:6px 8px;font-weight:700;font-size:11.5px">{n}</div>' for n, c in (("Chill", "#3b6b57"), ("Focus", "#3b4f6b"), ("Workout", "#6b4b3b"), ("Rock", "#6b3b5e"))) + "</div></div>",
    nav(1), h=420)
off_back = short(top("Late night drive", "&lsaquo;", "&#8942;"),
    '<div style="margin:4px 12px;padding:7px 34px 7px 12px;border:1px dashed #e8c33a;border-radius:4px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(1, "right:8px;top:6px") + "The strip was here a moment ago and went at once, with no message. (The dashed outline is not part of the product.)</div>",
    row("Nude", "Radiohead &middot; In Rainbows", "", ""), row("Paranoid Android", "Radiohead &middot; OK Computer", "", "", pin(2, "right:2px;top:-6px")),
    row("Sky and Sand", "Paul Kalkbrenner", "", ""), row("Veridis Quo", "Daft Punk", "", ""),
    '<div style="padding:8px 12px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(3, "right:4px;top:2px") + "Nothing starts playing by itself.</div>", h=400)

OFF_FRAMES = frames([
    figure(off_lib, "<b>Drawing OFF-1 · Your Library offline (S-14).</b> Only what is on the phone keeps its colour.", [
        (1, "The strip says it once, above the player and the tab bar; nothing else on the page says it again. <em>REQ-ONB-06, REQ-BRW-04</em>"),
        (2, "A downloaded playlist keeps its colour and a check. <em>REQ-BRW-04</em>"),
        (3, "The rest is grey and says \"Not downloaded\" in words, not only in colour. <em>REQ-BRW-04, REQ-DLD-14</em>")]),
    figure(off_pl, "<b>Drawing OFF-2 · A playlist offline, and a tap on a song that is not downloaded (S-17; the album S-18 is the same).</b> A downloaded song plays; a song that is not says so and nothing else happens.", [
        (1, "A song on the phone: its colour, a check on its cover; it plays. <em>REQ-DLD-14</em>"),
        (2, "A song that is not: grey, \"Not downloaded\" where the artist stood. <em>REQ-DLD-14</em>"),
        (3, "A tap on it says \"Not downloaded. Connect to play it.\" (\"Not downloaded. Can't reach your server.\" when the phone has internet and the server is silent); nothing is loaded, nothing is skipped, the song that was playing goes on. <em>REQ-DLD-14</em>")]),
    figure(off_next, "<b>Drawing OFF-3 · Next while offline (S-31).</b> Next goes on to the next song that can play.", [
        (1, "Next lands on the next downloaded song; when there is none, nothing moves and one line says so. <em>REQ-DLD-14</em>"),
        (2, "\"The next songs are not downloaded. Connect to play them.\" <em>REQ-DLD-14</em>")]),
    figure(off_search, "<b>Drawing OFF-4 · Search offline (S-11).</b> The same page, working for what is on the phone.", [
        (1, "The hint says what can still be searched: \"Search your music\". <em>REQ-SRC-04</em>"),
        (2, "The genre tiles are dimmed (they need the server); a tap says why. Nothing is added: no banner, no line. <em>REQ-SRC-04</em>")]),
    figure(off_back, "<b>Drawing OFF-5 · The connection is back.</b> The page recovers by itself and says nothing.", [
        (1, "The strip goes at once, with no \"back online\" message and nothing to dismiss. <em>REQ-ONB-06</em>"),
        (2, "The grey goes; the songs that were not downloaded play as usual. <em>REQ-DLD-14</em>"),
        (3, "A song never starts by itself when the connection returns (a different song minutes later would be a surprise); waiting downloads do continue by themselves. <em>REQ-DLD-14</em>")]),
])

DL_CONTROLS = controls([
    K("A download that waits (its turn, Wi-Fi, a connection, your server)", "Z4", "(read from the code, drawings DL-1, DL-4, DL-5) the line says the cause in words and a bar shows what is on the phone; the phone's reason replaces the server's half; nothing is red <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: with Wi-Fi only on and no connection, Your Library said &ldquo;Waiting for Wi-Fi - 22 of 23&rdquo;, the sheet the same and the shade the same with a bar; the playlist page itself shows only the ring (F-25; <code>design-captures/S-16/road-trip-next-day.png</code>, <code>design-captures/S-96/sheet-waiting-for-wifi.png</code>, <code>design-captures/S-95/shade.png</code>, <code>design-captures/S-17/waiting-for-wifi.png</code>). Waiting for its turn, a lost connection and a silent server were not seen.</em>", "I", "—", "REQ-DLD-07", "PARTIAL"),
    K("The bar under a download's line", "Z4", "(read from the code, DL-1) shows how much of the download is on the phone; it is not pressed", "I", "—", "REQ-DLD-07", "UNKNOWN"),
    K("Stopping&hellip; (a download's line)", "Z4", "(read from the code, DL-2) the moment after Stop: no button, the bar dimmed; ends by itself", "I", "The Stopped line", "REQ-DLD-07", "UNKNOWN"),
    K("Songs that did not come: the named songs with their reasons", "Z4", "(read from the code, DL-3) the first three named, with the server's reason or the phone's, and how many more; not pressed <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: after one song of 23 could not come, the sheet says &ldquo;Some songs could not be downloaded&rdquo; and Your Library says &ldquo;22 of 23 downloaded - some did not come&rdquo;; no song is named and no reason is given anywhere (finding F-25; <code>design-captures/S-96/sheet-one-song-did-not-come.png</code>, <code>design-captures/S-16/road-trip-next-day.png</code>, <code>design-captures/S-17/one-song-did-not-come-bottom.png</code>).</em>", "I", "—", "REQ-DLD-04, 07", "MISSING"),
    K("A finished download: &ldquo;Downloaded &bull; N songs&rdquo;", "Z4", "(read from the code, DL-3) a line with a check; nothing to press <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: Your Library showed Low Tide as &ldquo;Album - Quiet Harbor - Downloaded - 4 songs&rdquo;; on the album page itself only the filled Download button was seen, no line (<code>design-captures/S-16/road-trip-stuck.png</code>, <code>design-captures/S-18/downloaded.png</code>).</em>", "I", "—", "REQ-DLD-07", "PARTIAL"),
    K("The Download button on a playlist's or album's page", "Z6", "(read from the code, DL-6) a ring with the stage; a tap opens the download's sheet <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: a ring with the stage (&ldquo;Downloading Road trip, 17 percent&rdquo;, &ldquo;Waiting for Wi-Fi to download Road trip&rdquo;, &ldquo;Some downloads failed. Tap for options&rdquo;); a tap opens the sheet (<code>design-captures/S-17/downloading-4s.png</code>, <code>design-captures/S-17/waiting-for-wifi.xml</code>, <code>design-captures/S-17/after-try-again.xml</code>).</em>", "I", "The sheet", "REQ-DLD-07", "EXISTS"),
    K("The download's sheet: Stop, Resume, Remove download, Keep downloaded", "Z10", "(read from the code, DL-7, DL-8) Stop and Resume change the phone's copy only; Remove download asks first; Keep downloaded closes the sheet <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the sheet showed Remove download and Keep downloaded every time and Try again now after a failure; Stop and Resume never appeared on these one-stage downloads (F-18; <code>design-captures/S-96/sheet-while-coming.png</code>, <code>design-captures/S-96/sheet-waiting-for-wifi.png</code>, <code>design-captures/S-96/sheet-one-song-did-not-come.png</code>).</em>", "S", "The line; the question", "REQ-DLD-06, 10", "PARTIAL"),
    K("The question before a download is removed: Cancel, Remove", "Z11", "(read from the code, DL-9) says what is deleted; Cancel changes nothing; Remove deletes the phone's copy <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: Downloads and storage, the trash on Road trip: the question said what is deleted (22 songs, 6.4 MB) and that the music stays on the server; Cancel changed nothing (<code>design-captures/S-72/remove-download-question.png</code>).</em>", "L", "The download is gone from the phone", "REQ-DLD-10", "EXISTS"),
    K("The pause banner on Downloads &amp; storage", "Z4", "(read from the code, DL-10) says why downloads are paused: the limit reached or the phone nearly full; not a control", "I", "—", "REQ-DLD-09", "UNKNOWN"),
    K("A song or list that is not on the phone, offline", "Z4", '(read from the code, OFF-1, OFF-2) greyed, with "Not downloaded" where the artist stood; a tap says why in a line and loads nothing <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: offline, rows and tiles of Road trip and Home were greyed with &ldquo;Not downloaded&rdquo; (<code>design-captures/S-17/offline-scrolled-1.png</code>, <code>design-captures/S-10/offline-after-a-while.png</code>).</em>', "I", "A snackbar", "REQ-DLD-14", "EXISTS"),
    K("The line after a tap on a song that is not downloaded", "Z11", '(read from the code, OFF-2) "Not downloaded. Connect to play it." or "Not downloaded. Can\'t reach your server."; goes by itself <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: offline, a tap showed the line &ldquo;Not downloaded. Connect to play it.&rdquo; at the bottom and the rows stayed grey (<code>design-captures/S-17/offline-tap-not-downloaded.png</code>).</em>', "I", "—", "REQ-DLD-14", "EXISTS"),
    K("Next while offline", "Z9", "(read from the code, OFF-3) goes to the next downloaded song; with none, nothing moves and \"The next songs are not downloaded. Connect to play them.\" shows", "L", "The next downloaded song", "REQ-DLD-14", "UNKNOWN"),
    K("Genre tiles while offline", "Z4", "(read from the code, OFF-4) dimmed, not removed; a tap says why", "I", "A line", "REQ-SRC-04", "UNKNOWN"),
    K("Your Library opens on Downloads when the phone starts offline", "Z4", "(read from the code, OFF-1) once, unless the person already chose a tab", "L", "The Downloads tab", "REQ-BRW-04, REQ-DLD-14", "UNKNOWN"),
])

DL_SENTENCES = table(["Where", "When", "The app's sentence (read from the code)", "Class"], [
    ("A download's line", "The server has not started it", "Waiting its turn on your server", "I"),
    ("A download's line", "Songs are being fetched on the server", "Getting it on your server &middot; 40 of 217 ready", "I"),
    ("A download's line", "The phone is copying", "Downloading to this phone &middot; 30 of 40", "I"),
    ("A download's line", "The Wi-Fi-only setting holds it", "12 of 40 on this phone &middot; waiting for Wi-Fi", "I"),
    ("A download's line", "No network, or no internet found", "12 of 217 on this phone &middot; waiting for a connection", "I"),
    ("A download's line", "Internet found, the server silent", "12 of 217 on this phone &middot; waiting for your server", "I"),
    ("A download's line", "The storage limit is reached / the phone is almost full", "&hellip; &middot; paused: your storage limit is reached / paused: your phone is almost full", "I"),
    ("A download's line", "The person pressed Stop", "Stopping&hellip;, then Stopped &middot; 12 of 217 on this phone", "I"),
    ("A download's line", "Songs did not come", "3 songs did not come, with Retry and the first three named with a reason", "I"),
    ("A song of that list", "A transfer was cancelled by something that is not the app's download manager", "Interrupted before it finished.", "I"),
    ("A song of that list", "The phone could not take the file", "The server no longer has this song. / There is no room on this phone. / Could not be saved on this phone.", "I"),
])
# ====================================================================== ONB: the connection strip, drawn from the code (round 2, 10 Dec 2026)
# Read in connection_banner.dart, shell.dart, now_playing_screen.dart and connection.dart; picture S-31 (waiting for the server) shows the top strip.
st_tab = short(top("Home", "", "&#8942;"), head("Your playlists"), row("Late night drive", "Playlist &bull; 10 songs", "", "&#10003;"), row("Road trip", "Not downloaded", "grey", ""),
    row("Focus", "Not downloaded", "grey", ""),
    _strip("You're offline. Downloaded music still plays.", pin(1, "left:-4px;top:-8px"), pin(2, "right:-8px;top:-14px"), 96),
    '<div class="ph-mini"><div class="cover"></div><div style="flex:1"><div style="font-weight:700;font-size:11.5px;position:relative">' + pin(3, "right:-40px;top:-6px") + 'Nude</div><div style="font-size:10px;color:var(--e-on-muted)">Radiohead</div></div><span>&#9654;</span></div>',
    nav(0), h=440)
st_np = short(_strip("Can't reach your server.", pin(1, "left:170px;top:4px") + pin(2, "right:26px;top:4px"), ""), top("Opening The", "&#8964;", "&#8942;"), sub("Playing from The Walk"),
    '<div style="margin:10px auto;width:130px;height:130px;border-radius:8px;background:#2c3a7a"></div>',
    '<div style="text-align:center;font-weight:700">Opening The</div><div style="text-align:center;font-size:11px;color:var(--e-on-muted)">Periphery</div>',
    '<div style="display:flex;justify-content:center;gap:22px;font-size:20px;padding:12px">&#10542; &#9198; &#9654; &#9197; &#10227;</div>', h=400)

ONB_STRIP = frames([
    figure(st_tab, "<b>Drawing ST-1 · The connection strip on a tab page (S-90).</b> Read from the code, not walked: on Home, Search, Your Library and the pages opened from them the strip is a row above the mini player and the tab bar.", [
        (1, "One slim row with the cause in one sentence, shown after 4 seconds of trouble and said once. <em>REQ-ONB-06</em>"),
        (2, "The cross hides it; there is no Try again and no other button. <em>REQ-ONB-06</em>"),
        (3, "The mini player is below it and goes on playing what is on the phone. <em>REQ-ONB-06, REQ-DLD-14</em>")]),
    figure(st_np, "<b>Drawing ST-2 · The connection strip on Now playing (S-90, S-31).</b> The picture S-31 \"waiting for the server\" shows this: on Now playing the strip is at the top of the page.", [
        (1, "The same sentence and icon as on a tab page. <em>REQ-ONB-06</em>"),
        (2, "The same cross. <em>REQ-ONB-06</em>")]),
])
ONB_SENTENCES2 = table(["When", "The strip says (read from the code)", "Class"], [
    ("No network, or Android found no internet (4G with no data, a Wi-Fi with a sign-in page), and songs are downloaded", "You're offline. Downloaded music still plays.", "I"),
    ("The same, and nothing is downloaded", "You're offline. Nothing can play until you reconnect.", "I"),
    ("Internet found, the server does not answer", "Can't reach your server.", "I"),
    ("An address answers with another server's key", "Another server answers at &lt;the address&gt;. (without the address when it is not known: Another server answers at this address.)", "I"),
    ("<strong>Not in the code</strong>, drawn in the old S-90 frames", "A Try again button, \"Looking for your server&hellip;\", a button \"Your server\" and \"Reconnecting to the Jam&hellip;\" in the strip: the code has none of them. The Jam page has its own card \"Reconnecting to the Jam&hellip;\"; Connect says \"Looking for your server&hellip;\" while it looks.", "—"),
])
ONB_STRIP_CONTROLS = controls([
    K("The connection strip (tab pages): its sentence", "Z7", "(read from the code, drawing ST-1) one slim row above the mini player and the tab bar; says the cause in one sentence; not pressed; goes by itself after 5 seconds", "I", "—", "REQ-ONB-06", "UNKNOWN"),
    K("Dismiss (connection strip, tab pages)", "Z7", "(read from the code, ST-1) the cross at the right end of the row above the mini player; hides it; there is no Try again", "I", "—", "REQ-ONB-06", "UNKNOWN"),
    K("The connection strip (Now playing): its sentence", "Z2", "The row across the top of the page (picture S-31); says the cause in one sentence; not pressed", "I", "—", "REQ-ONB-06", "EXISTS"),
])
# ====================================================================== DLD: the notification states (round 2, 10 Dec 2026)
# The sentences are DownloadCardWords (download_card_words.dart); the card never says what is going on now once the app is closed.
def _ncard(title, body="", pinhtml="", bar=None):
    b = f'<div style="font-size:11px;color:var(--e-on-muted)">{body}</div>' if body else ""
    br = _pbar(bar) if bar is not None else ""
    return ('<div class="ph-card" style="position:relative;padding-right:34px">' + pinhtml
            + '<div style="font-size:10px;color:var(--e-on-muted)">Encore &middot; Downloads</div>'
            + f'<div style="font-weight:700;font-size:12px">{title}</div>{b}{br}</div>')


n_run = short(top("", "", ""), '<div style="padding:8px 12px;font-size:12px;font-weight:700">Notifications</div>',
    _ncard("Starting&hellip;", "", pin(1, "right:8px;top:8px")),
    _ncard("Downloading Late night drive", "30 of 40 on this phone", pin(2, "right:8px;top:8px"), 75),
    _ncard("3 downloads", "12 of 217 songs on this phone", pin(3, "right:8px;top:8px"), 6),
    _ncard("Prog snob is still saving on your server", "40 of 217 were ready at 21:05. Open Encore to see how far it is now.", pin(4, "right:8px;top:8px")), h=470)
n_end = short(top("", "", ""), '<div style="padding:8px 12px;font-size:12px;font-weight:700">Notifications</div>',
    _ncard("Late night drive is ready offline", "10 songs are on this phone.", pin(1, "right:8px;top:8px")),
    _ncard("Time machine: 3 songs did not come", "7 of 10 on this phone. Tap to see why.", pin(2, "right:8px;top:8px")),
    _ncard("Prog snob is stopped", "12 of 217 stay on this phone. Resume continues from there.", pin(3, "right:8px;top:8px")),
    _ncard("&ldquo;Road trip&rdquo; is ready", "30 of 31 songs are in your library now.", pin(4, "right:8px;top:8px")), h=420)

NOT_FRAMES = frames([
    figure(n_run, "<b>Drawing N-1 · The cards while downloads run, outside the app (S-95).</b> One card on one id, refreshed in place; the words are <code>DownloadCardWords</code>; the names and numbers are samples.", [
        (1, "The first second after Download is pressed. <em>REQ-DLD-08</em>"),
        (2, "One download: its name, how many songs are on the phone, a bar. <em>REQ-DLD-08</em>"),
        (3, "Several downloads: one card, the total. <em>REQ-DLD-08</em>"),
        (4, "The app is closed: the card says what was so and when, never what is going on now, so it stays true when it freezes. <em>REQ-DLD-08</em>")]),
    figure(n_end, "<b>Drawing N-2 · The cards when a job is over (S-95).</b> What the code posts today; REQ-DLD-01 and 02 change the second one (one notice for all playlists, nothing on later starts: drawing D-2).", [
        (1, "Ready offline. <em>REQ-DLD-08</em>"),
        (2, "Songs did not come: today one card per playlist (the defect, D-1); the proposal is one notice with the reason. <em>REQ-DLD-01, 02</em>"),
        (3, "A download the person stopped: what is kept, and that Resume continues; no clock and no live count. <em>REQ-DLD-06, 08</em>"),
        (4, "An import's end card is the import's own (REQ-IMP-03). <em>REQ-DLD-08</em>")]),
])
NOT_CONTROLS = controls([
    K("A download card in the notification shade: a tap", "Z11", "(read from the code, drawings N-1, N-2) outside the app, in the shade (Z11 is the nearest zone); opens the Downloaded list (the route <code>/library/downloaded</code>); nothing else on the card is pressed", "I", "The Downloaded list", "REQ-DLD-08", "UNKNOWN"),
])
# ====================================================================== ONB: Sign in again, Pick a server, Update needed, Sign in on a TV (round 2, 10 Dec 2026)
# S-04 is read from the code (login_problem.dart); S-07, S-93 and S-08 have no screen in the code: they are the old drawings' words, drawn again as PROPOSAL.
si_home = short(top("Home", "", "&#8942;"),
    '<div class="ph-card" style="display:flex;gap:9px;align-items:center;position:relative;padding-right:34px">' + pin(1, "right:8px;top:10px")
    + '<span style="color:var(--e-accent);font-size:15px">&#128274;</span><div><div style="font-weight:700;font-size:12.5px">Sign in again</div>'
    '<div style="font-size:11px;color:var(--e-on-muted)">Your server did not accept the saved password. Your music, downloads and playlists on this phone are kept.</div></div></div>',
    head("Your playlists"), row("Late night drive", "Playlist &bull; 10 songs", "", "&#10003;"), row("Road trip", "Playlist &bull; 42 songs", "", "&#10003;"), nav(0), h=420)
si_form = short(top("Sign in again", "&lsaquo;", ""),
    '<div style="padding:10px 16px 0;font-size:12.5px">Maple Street did not accept the saved password. It was probably changed.</div>',
    '<div style="padding:6px 16px 4px;font-size:11px;color:var(--e-on-muted)">Sign in with the new one. Your music, playlists, downloads and the song you were listening to stay as they are.</div>',
    _field("Username", "sara", "", pin(1, "right:-2px;top:-2px")),
    _field("Password", "", "That password was not accepted. Check it and try again.", pin(2, "right:-2px;top:-2px"), True),
    _go("Sign in", False, pin(3, "right:-6px;top:-8px")),
    '<div style="text-align:center;margin-top:12px;font-size:12px;color:var(--e-accent);position:relative">' + pin(4, "right:60px;top:-8px") + "Use a different account</div>", h=450)

SI_FRAMES = frames([
    figure(si_home, "<b>Drawing SI-1 · The card that opens Sign in again (S-04).</b> Read from the code (<code>login_problem.dart</code>), not walked: a quiet card on Home when the server refused the saved password.", [
        (1, "The whole card is pressed and opens Sign in again; nothing else on Home changes and nothing is signed out. <em>REQ-ONB-03</em>")]),
    figure(si_form, "<b>Drawing SI-2 · Sign in again, the new password refused (S-04).</b> Read from the code, not walked; the server's name is a sample.", [
        (1, "The username is fixed and not editable: only the password is asked. <em>REQ-ONB-03</em>"),
        (2, "The sentence sits under the field it is about, with a mark; the typed password stays hidden. A network failure shows \"Cannot reach your server right now. Check your connection and try again.\" in the same place; there is no Try again button (the old drawing S-04 has one). <em>REQ-ONB-03, 04</em>"),
        (3, "Sign in sends the new password; on success the page closes and the phone syncs again at once. <em>REQ-ONB-03</em>"),
        (4, "Use a different account asks first and then signs this account out. <em>REQ-ONB-03</em>")]),
])

pk_two = short(top("Your servers", "&lsaquo;", ""),
    card('<div style="display:flex;justify-content:space-between;align-items:center;position:relative">' + pin(1, "right:-6px;top:-14px") + '<div><div style="font-weight:700">Maple Street</div><div style="font-size:11px;color:var(--e-on-muted)">Last used</div></div><span class="ph-chip on">In use</span></div>'),
    card('<div style="position:relative">' + pin(2, "right:-6px;top:-14px") + '<div style="font-weight:700">The Flat</div><div style="font-size:11px;color:var(--e-on-muted)">Answers on this Wi-Fi</div></div>'),
    btn("Switch to The Flat", True), '<div style="padding:8px 14px;font-size:12px;color:var(--e-accent);position:relative">' + pin(3, "right:12px;top:4px") + "Other ways to connect</div>", h=330)
pk_away = short(top("Your servers", "&lsaquo;", ""),
    card('<div style="display:flex;justify-content:space-between;align-items:center"><div><div style="font-weight:700">Maple Street</div><div style="font-size:11px;color:var(--e-on-muted)">Last used</div></div><span class="ph-chip on">In use</span></div>'),
    card('<div style="position:relative">' + pin(4, "right:-6px;top:-14px") + '<div style="font-weight:700">The Flat</div><div style="font-size:11px;color:#e8a33a">&#9729; Not answering</div><div style="font-size:11px;color:var(--e-on-muted);margin-top:3px">Songs you have not downloaded will not play until it answers.</div></div>'),
    btn("Try again", True, pin(5, "right:-6px;top:-8px")), h=330)
up_app = short(top("Encore", "", ""), '<div style="text-align:center;padding:22px 18px 4px;font-size:17px;font-weight:800">Update Encore</div><div style="text-align:center;padding:4px 34px 6px 18px;font-size:12.5px;position:relative">' + pin(1, "right:4px;top:4px") + "Maple Street needs a newer Encore than this one.</div>",
    '<div style="text-align:center;padding:4px 18px;font-size:12px;color:var(--e-on-muted);position:relative">' + pin(2, "right:4px;top:0px") + "Your downloads still play.</div>", btn("Update Encore", False, pin(3, "right:-6px;top:-8px")), h=300)
up_server = short(top("Encore", "", ""), '<div style="text-align:center;padding:26px 18px 6px;font-size:16px;font-weight:800;position:relative">' + pin(4, "right:4px;top:8px") + "Ask the owner of Maple Street to update the server.</div>",
    '<div style="text-align:center;padding:4px 18px;font-size:12px;color:var(--e-on-muted)">This Encore is newer than your server understands. Your downloads still play.</div>', btn("Check again", True, pin(5, "right:-6px;top:-8px")), h=300)
SRV_FRAMES = frames([
    figure(pk_two, "<b>Drawing PK-1 · Pick a server: two servers (S-07), PROPOSAL.</b> The phone uses the one it used last and offers the other. No screen like it is in the code; the old drawing's words.", [
        (1, "The one in use says so in words, not only by a ring. <em>REQ-ONB-05</em>"),
        (2, "Each server is a place with its own name. <em>REQ-ONB-05</em>"),
        (3, "The way to add another server, as on Welcome. <em>REQ-ONB-05</em>")]),
    figure(pk_away, "<b>Drawing PK-2 · Pick a server: one is away (S-07), PROPOSAL.</b>", [
        (4, "Amber, in words and with a mark, and what it means for listening. <em>REQ-ONB-05</em>"),
        (5, "Try again is next to it; the other server keeps working. <em>REQ-ONB-05</em>")]),
    figure(up_app, "<b>Drawing UP-1 · Update needed: the app is too old (S-93), PROPOSAL.</b> The server sends the oldest app version it works with; today nothing reads it.", [
        (1, "Says which side is old before anything shows wrong. <em>REQ-ONB-09</em>"),
        (2, "What still works. <em>REQ-ONB-09</em>"),
        (3, "One button to the store the app came from. <em>REQ-ONB-09</em>")]),
    figure(up_server, "<b>Drawing UP-2 · Update needed: the server is too old (S-93), PROPOSAL.</b> The page names the owner by role, never by name.", [
        (4, "Tells a guest whom to ask; a person who runs the server sees the update command (docs/22). <em>REQ-ONB-09</em>"),
        (5, "Check again asks the server once more. <em>REQ-ONB-09</em>")]),
])

_code6 = '<div style="display:flex;gap:6px;justify-content:center;padding:10px 0;position:relative">{p}' + "".join(f'<span style="width:30px;height:38px;border:1.5px solid var(--e-outline);border-radius:6px;display:inline-flex;align-items:center;justify-content:center;font-weight:800;font-size:16px">{d}</span>' for d in "482917") + "</div>"
tv_screen = tv('<div style="display:flex;align-items:center;gap:26px;padding:16px 24px;height:100%;box-sizing:border-box"><div style="flex:1;position:relative">'
    '<div style="font-size:18px;font-weight:800">Sign in with your phone</div>'
    '<div style="font-size:11px;color:#9a9aa3;margin-top:6px;line-height:1.45">Open Encore on a phone that is signed in, choose Settings, then Sign in on a TV, and enter this code or scan the square.</div>'
    '<div style="margin-top:14px"><div style="display:inline-block;position:relative;font-size:38px;font-weight:900;letter-spacing:8px">' + pin(1, "right:-30px;top:10px") + '482 917</div></div>'
    '<div style="margin-top:6px"><div style="display:inline-block;position:relative;font-size:11px;color:#9a9aa3;padding-right:2px">' + pin(2, "right:-30px;top:-4px") + 'This code works for 5 minutes.<br>Waiting for the phone to approve&hellip;</div></div>'
    '<div style="margin-top:16px;display:inline-block;padding:7px 14px;border-radius:14px;outline:3px solid #fff;outline-offset:2px;font-weight:700;font-size:11px;position:relative">' + pin(3, "right:-14px;top:-10px") + 'Other ways to connect</div></div>'
    '<div style="width:96px;height:96px;background:#fff;border-radius:6px;position:relative">' + pin(4, "left:-26px;top:-4px") + '</div></div>')
tv_enter = short(top("Sign in on a TV", "&lsaquo;", ""), sub("Enter the code you see on your TV."), _code6.replace("{p}", pin(1, "right:2px;top:-4px")),
    '<div style="text-align:center;font-size:11px;color:var(--e-on-muted)">This code works for 5 minutes.</div>', btn("Continue", False, pin(2, "right:-6px;top:-8px")), h=330)
tv_allow = short(top("Sign in on a TV", "&lsaquo;", ""), _code6.replace("{p}", ""),
    card('<div style="font-weight:700;position:relative">' + pin(1, "right:-6px;top:-8px") + 'Living room TV</div><div style="font-size:11px;color:var(--e-on-muted)">Wants to sign in to Maple Street with your account.</div>'),
    '<div style="text-align:center;font-weight:700;margin:6px 0">Allow the TV?</div>', btn("Allow", False, pin(2, "right:-6px;top:-8px")), btn("Not me", True), h=430)
TV_FRAMES = frames([
    figure(tv_screen, "<b>Drawing TV-1 · The television while it waits (S-08, class T), PROPOSAL.</b> Design only: the television is parked (D-18). A six-digit code and the same code as a square; the focus is on the one button.", [
        (1, "The code, large enough to read across a room. <em>REQ-ONB-11</em>"),
        (2, "What it waits for and how long the code lasts; the TV keeps the code until it works or expires. <em>REQ-ONB-11</em>"),
        (3, "The remote's focus is on the one other way in. <em>REQ-ONB-11</em>"),
        (4, "The same code as a square for a phone camera (drawn as a plain square). <em>REQ-ONB-11</em>")]),
    figure(tv_enter, "<b>Drawing TV-2 · The signed-in phone: enter the code (S-08), PROPOSAL.</b> Reached from Settings, Sign in on a TV.", [
        (1, "Six boxes; a wrong or old code says \"That code is not valid any more. Ask for a new one.\" and offers Try another code. <em>REQ-ONB-11</em>"),
        (2, "Continue. <em>REQ-ONB-11</em>")]),
    figure(tv_allow, "<b>Drawing TV-3 · The signed-in phone: allow this TV (S-08), PROPOSAL.</b> Nothing is signed in until the person says so.", [
        (1, "The TV is named in its own name. <em>REQ-ONB-11</em>"),
        (2, "Allow signs the TV in; Not me refuses and the TV shows a new code. When it is done the TV greets the person and the phone says \"Your TV is signed in.\" <em>REQ-ONB-11</em>")]),
])

SI_CONTROLS = controls([
    K("The Sign in again card on Home", "Z4", "(read from the code, drawing SI-1) a card under the top bar: the whole card is pressed and opens Sign in again", "I", "Sign in again", "REQ-ONB-03", "UNKNOWN"),
    K("Sign in again: the password field and Sign in", "Z4", "(read from the code, drawing SI-2) the username is fixed; a refused password shows its sentence under the field; Sign in sends the new one", "S", "The page closes and the phone syncs", "REQ-ONB-03, 04", "UNKNOWN"),
    K("Pick a server: the list, Switch to &lt;server&gt;, Try again (new)", "Z4", "A page with a card per server (drawings PK-1, PK-2); the one in use says so in words; a server that is away shows its state and Try again", "I", "That server's Home", "REQ-ONB-05", "MISSING"),
    K("Update needed: Update Encore, Check again (new)", "Z4", "A full page with one sentence and one button (drawings UP-1, UP-2)", "I", "The store; or the server asked again", "REQ-ONB-09", "MISSING"),
    K("Sign in on a TV: the code, Other ways to connect (the TV, new)", "Z4", "The television screen of drawing TV-1; the remote's arrows move the focus and Select presses", "S", "Waiting; then signed in", "REQ-ONB-11", "MISSING"),
    K("Sign in on a TV: the six boxes, Continue, Allow, Not me (the phone, new)", "Z4", "Two pages of the signed-in phone (drawings TV-2, TV-3); nothing is signed in until Allow", "S", "The TV is signed in", "REQ-ONB-11", "MISSING"),
])
# ====================================================================== ONB: Join, drawn from the picture and the code (round 2, 10 Dec 2026)
# Picture S-02 (the Join form) and join_screen.dart; the sentences of the failures are in the table above (ONB_SENTENCES).
_JO_BARS = '<div style="text-align:center;padding:26px 0 4px;font-size:20px;color:var(--e-accent)">&#9646;&#9646;&#9646;&#9646;</div>'
jo_form = short(_JO_BARS, '<div style="padding:4px 14px 0;font-size:17px;font-weight:800">Join Maple Street</div>',
    '<div style="padding:2px 34px 6px 14px;font-size:11.5px;position:relative">' + pin(1, "right:8px;top:-2px") + "Riley Park invited you. Choose a username and a password: that is all.</div>",
    '<div style="margin:7px 14px;position:relative">' + pin(2, "right:-4px;top:-2px") + '<div style="font-size:10px;color:var(--e-on-muted)">Username</div><div style="border-bottom:1.5px solid var(--e-outline);padding:3px 0;font-size:12px">&nbsp;</div><div style="font-size:10px;color:var(--e-on-muted);margin-top:2px">Letters and digits, no capitals or spaces</div></div>',
    '<div style="margin:7px 14px;position:relative">' + pin(3, "right:30px;top:-6px") + '<div style="font-size:10px;color:var(--e-on-muted)">Password</div><div style="border-bottom:1.5px solid var(--e-outline);padding:3px 0;font-size:12px;display:flex;justify-content:space-between">&nbsp;<span>&#128065;</span></div><div style="font-size:10px;color:var(--e-on-muted);margin-top:2px">At least 8 characters</div></div>',
    _go("Join", False, pin(4, "right:-6px;top:-6px")),
    '<div style="text-align:center;margin-top:10px;font-size:11.5px;color:var(--e-accent);position:relative">' + pin(5, "right:48px;top:-8px") + "I already have an account</div>", h=470)
jo_check = short(_JO_BARS, '<div style="text-align:center;padding:10px 0;font-size:11.5px;position:relative">' + pin(1, "right:36px;top:8px") + "Checking your invitation&hellip;</div>",
    '<div style="text-align:center;font-size:10.5px;color:var(--e-on-muted);padding:0 24px">While the phone finds out which server invited it: no covers and no name yet, and nothing to press.</div>', h=300)
jo_dead = short('<div style="text-align:center;padding:26px 0 4px;font-size:20px;color:var(--e-accent)">&#128279;</div>', '<div style="padding:4px 14px 0;font-size:17px;font-weight:800">This invitation did not open</div>',
    '<div style="padding:8px 34px 6px 14px;font-size:12.5px;position:relative">' + pin(1, "right:8px;top:8px") + "This invitation is not valid any more. Ask whoever sent it for a new one.</div>",
    '<div style="text-align:center;margin-top:14px;font-size:11.5px;color:var(--e-accent);position:relative">' + pin(2, "right:48px;top:-8px") + "I already have an account</div>", h=300)
JO_FRAMES = frames([
    figure(jo_form, "<b>Drawing JO-1 · Join: the form (S-02).</b> Drawn from the picture of the app; the server and the person who invited are samples.", [
        (1, "The server named in the invitation and who invited: one decision follows. <em>REQ-ONB-02</em>"),
        (2, "A username; the helper line is the app's. <em>REQ-ONB-02</em>"),
        (3, "A password with an eye at the end of the field to show it. <em>REQ-ONB-02</em>"),
        (4, "Join makes the account and signs in; the button names each step while it works. <em>REQ-ONB-02, 16</em>"),
        (5, "For a person who already has an account: back to Welcome. <em>REQ-ONB-02</em>")]),
    figure(jo_check, "<b>Drawing JO-2 · Join: checking the invitation (S-02).</b> Read from the code, not walked.", [
        (1, "The one sentence while the phone asks who invited it; \"Reaching the server&hellip;\" while it reaches it. <em>REQ-ONB-02</em>")]),
    figure(jo_dead, "<b>Drawing JO-3 · Join: the invitation did not open (S-02).</b> One page for every reason; the sentence is the one of its cause (the table above). Read from the code, not walked.", [
        (1, "The sentence of the cause: used or expired, another server, offline, too many tries. A used-up invitation has no Try again, because trying again cannot help it; when the server could not be reached, a Try again button is added above the text button. <em>REQ-ONB-02, 16</em>"),
        (2, "The way on for someone who already has an account. <em>REQ-ONB-02</em>")]),
])
# ====================================================================== BRW: Genre, Show all, Recently played, Song credits (round 2, 10 Dec 2026)
# The genre page and Show all are read from the code (genre_screen.dart, artist_sections.dart, away_words.dart); Recently played and Song credits
# have no screen in the app: the old drawings' words, drawn again as PROPOSAL.
def _sec(t, end="", pinhtml=""):
    e = f'<span style="color:var(--e-on-muted);font-size:11px;font-weight:600">{end}</span>' if end else ""
    return f'<div style="display:flex;justify-content:space-between;align-items:center;padding:10px 12px 2px;font-weight:800;font-size:13px;position:relative{";padding-right:40px" if pinhtml else ""}">{pinhtml}<span>{t}</span>{e}</div>'


gn_ok = short(top("Electronic", "&lsaquo;", ""), _sec("Top songs", "", pin(1, "right:6px;top:8px")),
    row("Get Lucky", "Daft Punk &middot; Random Access Memories", "", "&#8942;"), row("One More Time", "Daft Punk &middot; Discovery", "", "&#8942;"),
    _sec("Top artists", "", pin(2, "right:6px;top:8px")),
    '<div class="ph-row" style="position:relative"><div class="ph-cover" style="border-radius:50%"></div><div class="tx"><div class="a">Daft Punk</div><div class="b">Artist</div></div></div>',
    _sec("Top albums", "", pin(3, "right:6px;top:8px")), row("Discovery", "Daft Punk &middot; 2001", "", ""), nav(1), h=450)
gn_off = short(top("Electronic", "&lsaquo;", ""),
    '<div style="text-align:center;padding:50px 24px 8px;font-size:22px;color:var(--e-on-muted)">&#9729;</div>',
    '<div style="text-align:center;font-weight:800;font-size:15px;position:relative">' + pin(1, "right:20px;top:-4px") + "Not available right now</div>",
    '<div style="text-align:center;padding:6px 34px 18px;font-size:12px;color:var(--e-on-muted);position:relative">' + pin(2, "right:8px;top:4px") + "Browsing needs a connection.</div>",
    btn("Back to Search", False, pin(3, "right:-6px;top:-8px")), nav(1), h=380)
gn_err = short(top("Electronic", "&lsaquo;", ""),
    '<div style="text-align:center;padding:50px 24px 8px;font-size:22px;color:var(--e-on-muted)">&#9729;</div>',
    '<div style="text-align:center;font-weight:800;font-size:15px">Could not load this genre</div>',
    '<div style="text-align:center;padding:6px 34px;font-size:12px;color:var(--e-on-muted);position:relative">' + pin(1, "right:8px;top:6px") + "It needs the internet. Check your connection and try again.</div>",
    btn("Try again", False, pin(2, "right:-6px;top:-8px")), nav(1), h=380)
ar_show = short(top("Daft Punk", "&lsaquo;", "&#8942;"), _sec("Albums", "Show all", pin(1, "right:2px;top:6px")),
    row("Discovery", "2001", "", ""), row("Random Access Memories", "2013", "", ""), row("Homework", "1997", "", ""), row("Human After All", "2005", "", ""), row("Alive 2007", "2007", "", ""),
    '<div style="padding:8px 12px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(2, "right:8px;top:4px") + "Show all opens the rest of this list in place and the words become Show less. There is no Discography page, no filter chips and no list or grid switch.</div>", h=430)
BRW_FRAMES = frames([
    figure(gn_ok, "<b>Drawing GN-1 · A genre page, loaded (S-13).</b> Read from the code (<code>genre_screen.dart</code>), not walked: three lists from the catalogue's chart. The old drawing adds the genre's colour across the top; the code does not.", [
        (1, "Top songs: a tap plays the list from that song. <em>REQ-BRW-06</em>"),
        (2, "Top artists: a tap opens the artist. <em>REQ-BRW-06</em>"),
        (3, "Top albums: a tap opens the release. <em>REQ-BRW-06</em>")]),
    figure(gn_off, "<b>Drawing GN-2 · A genre page while the server cannot be reached (S-13).</b> Read from the code (<code>away_words.dart</code>): the sentence is the one of its cause, \"Browsing needs a connection.\" (no internet found) or \"Browsing needs your server.\" (internet found, the server silent).", [
        (1, "What cannot be done, not an error; never red. <em>REQ-BRW-06</em>"),
        (2, "The cause in words, the same split as the connection strip. <em>REQ-BRW-06, REQ-ONB-06</em>"),
        (3, "A way back. <em>REQ-BRW-06</em>")]),
    figure(gn_err, "<b>Drawing GN-3 · A genre page that did not load (S-13).</b> Read from the code, not walked: <strong>the same card is shown for a failure and for a chart with nothing in it</strong> (the old drawing separates them with \"Nothing here yet\"; the code does not).", [
        (1, "Says the page needs the internet, also when the real cause is an empty chart. <em>REQ-BRW-06</em>"),
        (2, "Try again asks the catalogue again. <em>REQ-BRW-06</em>")]),
    figure(ar_show, "<b>Drawing AR-1 · \"Show all\" on an artist's page (S-19, S-21).</b> Read from the code (<code>artist_sections.dart</code> for the catalogue artist, <code>detail_screens.dart</code> for the library artist), not walked: on both pages there is no Discography page. On the catalogue artist Show all is an in-place toggle; the library artist page has a section titled Discography (a grid of the library's own albums, shown while the catalogue is away) with no Show all at all.", [
        (1, "Shown only when the section has more than 5 or 8 releases; a tap shows them all in place. <em>REQ-BRW-06</em>"),
        (2, "What the app does not have on either artist page: a Discography page with the chips Popular releases, Albums, Singles and EPs, a list or grid switch and Appears on. <em>REQ-BRW-06</em>")]),
])

rp_ok = short(top("Recently played", "&lsaquo;", ""), '<div style="padding:4px 40px 4px 12px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(1, "right:8px;top:2px") + "Songs you play in private listening are not listed here.</div>",
    head("Today"), row("Time", "Pink Floyd &middot; 6:53", "", "&#8942;", pin(2, "right:36px;top:14px")), row("Paranoid Android", "Radiohead &middot; 6:23", "", "&#8942;"),
    head("Yesterday"), row("Sky and Sand", "Paul Kalkbrenner &middot; 5:49", "", "&#8942;"), nav(0), h=420)
rp_empty = short(top("Recently played", "&lsaquo;", ""), '<div style="text-align:center;padding:70px 30px 6px;font-weight:800;font-size:15px;position:relative">' + pin(1, "right:14px;top:66px") + "Nothing played yet</div>",
    '<div style="text-align:center;padding:0 34px;font-size:12px;color:var(--e-on-muted)">Songs you play show up here, newest first.</div>', nav(0), h=330)
cr_ok = short(top("Late night drive", "&lsaquo;", "&#8942;"), row("Time", "Pink Floyd", "", "&#8942;"), row("Paranoid Android", "Radiohead", "", "&#8942;"), '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="padding:2px 38px 6px 16px;border-bottom:1px solid var(--e-outline);position:relative">' + pin(1, "right:10px;top:6px") + '<div style="font-weight:700;font-size:14px">Time</div><div style="font-size:11px;color:var(--e-on-muted)">Pink Floyd</div></div>'
    + '<div class="opt" style="padding-right:38px;position:relative">' + pin(2, "right:10px;top:6px") + '<b>Performed by</b><div style="font-size:11px;color:var(--e-on-muted)">Pink Floyd</div></div>'
    + '<div class="opt" style="padding-right:38px"><b>Written by</b><div style="font-size:11px;color:var(--e-on-muted)">Roger Waters, David Gilmour, Nick Mason, Richard Wright</div></div>'
    + '<div class="opt" style="padding-right:38px;position:relative">' + pin(3, "right:10px;top:6px") + '<b>Source</b><div style="font-size:11px;color:var(--e-on-muted)">Our music</div></div></div>', h=470)
cr_part = short(top("Late night drive", "&lsaquo;", "&#8942;"), row("Time", "Pink Floyd", "", "&#8942;"), row("Paranoid Android", "Radiohead", "", "&#8942;"), '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="padding:2px 38px 6px 16px;border-bottom:1px solid var(--e-outline)"><div style="font-weight:700;font-size:14px">Paranoid Android</div><div style="font-size:11px;color:var(--e-on-muted)">Radiohead</div></div>'
    + '<div class="opt" style="padding-right:38px"><b>Performed by</b><div style="font-size:11px;color:var(--e-on-muted)">Radiohead</div></div>'
    + '<div class="opt" style="padding-right:38px;position:relative">' + pin(1, "right:10px;top:6px") + '<b>Written by</b><div style="font-size:11px;color:var(--e-on-muted)">Not known for this song.</div></div>'
    + '<div class="opt" style="padding-right:38px"><b>Source</b><div style="font-size:11px;color:var(--e-on-muted)">Our music</div></div></div>', h=470)
NEW_FRAMES = frames([
    figure(rp_ok, "<b>Drawing RP-1 · Recently played (S-23), PROPOSAL.</b> No screen in the app (the profile menu leaves the row out until it exists). The old drawing's words.", [
        (1, "Says once that private listening is not listed. <em>REQ-BRW-07, REQ-ACC-06</em>"),
        (2, "The usual song row, newest first with a heading per day; a tap plays, the dots open the song menu. <em>REQ-BRW-07</em>")]),
    figure(rp_empty, "<b>Drawing RP-2 · Recently played, nothing yet (S-23), PROPOSAL.</b>", [
        (1, "One sentence says where plays will appear; there is no button because there is nothing to do. <em>REQ-BRW-07</em>")]),
    figure(cr_ok, "<b>Drawing CR-1 · Song credits (S-25), PROPOSAL.</b> A sheet from \"Show credits\" in the song menu; no screen in the app. The names are samples.", [
        (1, "The song, then who and where. <em>REQ-BRW-09</em>"),
        (2, "Performed by. <em>REQ-BRW-09</em>"),
        (3, "Source: where the song comes from (the old drawing says Our music). <em>REQ-BRW-09</em>")]),
    figure(cr_part, "<b>Drawing CR-2 · Song credits, partly known (S-25), PROPOSAL.</b> Credits come from the song's tags and the catalogue; a plain file may have only its artist.", [
        (1, "What is not known says so in one short line and nothing is guessed. <em>REQ-BRW-09</em>")]),
])
BRW_CONTROLS = controls([
    K("A genre page: a song, an artist, an album (Top songs, Top artists, Top albums)", "Z4", "(read from the code, drawing GN-1) three lists; a song plays the list from there, an artist and an album open their pages", "S", "The player; S-19; S-18", "REQ-BRW-06", "UNKNOWN"),
    K("A genre page that cannot load: Try again", "Z4", "(read from the code, GN-3) asks the catalogue again; the same card is shown for a failure and for an empty chart", "S", "The page, or the same card", "REQ-BRW-06", "UNKNOWN"),
    K("A genre page offline: Back to Search", "Z4", "(read from the code, GN-2) a button under the sentence of the cause; goes back", "I", "Search", "REQ-BRW-06", "UNKNOWN"),
    K("Show all / Show less (a release section of a catalogue artist's page)", "Z5", "(read from the code, AR-1) the words at the end of the section's heading; show every release in place; offered only for a long list", "L", "The same page, longer", "REQ-BRW-06", "UNKNOWN"),
    K("Discography page: the chips, the list or grid switch, Appears on (new)", "Z4", "The page of the old drawing S-21; the app has no such page", "S", "S-18", "REQ-BRW-06", "MISSING"),
    K("Recently played: the page and its row in the profile menu (new)", "Z4", "A page of rows newest first with a heading per day (drawing RP-1); reached from the profile menu", "L", "The player", "REQ-BRW-07", "MISSING"),
    K("Credits (a sheet from the song menu, new)", "Z10", "A sheet with Performed by, Written by, Source (drawings CR-1, CR-2)", "S", "—", "REQ-BRW-09", "MISSING"),
])
# ====================================================================== PIECE 3: Year in Music as built, Friend activity, Taste match, Bring your music, Language and accessibility (round 2, 10 Dec 2026)
# Year in Music: picture S-52 (empty, golden) and year_screen.dart. The others: no screen in the app; the old drawings' words, drawn again as PROPOSAL.
def _ymchips(pinhtml=""):
    return '<div style="position:relative">' + pinhtml + chips(["This month", "2026", "All time"], 1) + "</div>"


def _ymrow(rank, name, sub_, end, round_=False):
    r = "border-radius:50%;" if round_ else ""
    return (f'<div style="display:flex;align-items:center;gap:8px;padding:5px 12px"><span style="width:14px;color:var(--e-on-muted);font-size:12px">{rank}</span>'
            f'<div style="width:30px;height:30px;{r}background:var(--e-surface-high);flex:none"></div><div style="flex:1;min-width:0"><div style="font-weight:700;font-size:12px">{name}</div>'
            f'<div style="font-size:10px;color:var(--e-on-muted)">{sub_}</div></div><span style="font-size:10.5px;color:var(--e-on-muted)">{end}</span></div>')


ym_ok = short(top("Year in Music", "&larr;", ""), _ymchips(pin(1, "right:4px;top:2px")),
    '<div style="margin:6px 12px 4px;padding:12px;border-radius:14px;background:linear-gradient(135deg,rgba(29,185,84,.45),var(--e-surface));position:relative">' + pin(2, "right:8px;top:8px")
    + '<div style="font-size:10.5px">You listened for</div><div style="font-size:22px;font-weight:800">42 minutes</div><div style="font-size:10px;color:var(--e-on-muted)">12 plays &middot; 3 songs &middot; 3 artists this year</div></div>',
    '<div style="margin:0 12px 4px;padding:9px 12px;border-radius:14px;background:var(--e-surface);position:relative">' + pin(3, "right:8px;top:8px")
    + '<div style="font-weight:800;font-size:12.5px">You are a Night Owl</div><div style="font-size:10px;color:var(--e-on-muted);padding-right:30px">42% of your listening was between 10 pm and 4 am.</div></div>',
    '<div style="position:relative">' + pin(4, "right:8px;top:8px") + head("Top songs") + "</div>",
    _ymrow(1, "Echoes Ghost", "Opeth", "6 plays"), _ymrow(2, "Opening Kodama", "Alcest", "3 plays"),
    head("Top artists"),
    _ymrow(1, "Opeth", "22 min", "6 plays", True), nav(0), h=520)
ym_load = short(top("Year in Music", "&larr;", ""), _ymchips(),
    '<div style="text-align:center;padding:50px 24px 8px"><div style="display:inline-block;width:22px;height:22px;border:2.5px solid var(--e-accent);border-top-color:transparent;border-radius:50%"></div></div>',
    '<div style="text-align:center;font-size:11.5px;color:var(--e-on-muted);padding:0 34px 0 24px;position:relative">' + pin(1, "right:10px;top:-2px") + "Reading your listening history&hellip;</div>", nav(0), h=330)
ym_empty = short(top("Year in Music", "&larr;", ""), _ymchips(),
    '<div style="text-align:center;padding:40px 24px 6px;font-size:22px;color:var(--e-on-muted)">&#10024;</div>',
    '<div style="text-align:center;font-weight:800;font-size:15px;position:relative">' + pin(1, "right:20px;top:-4px") + "Nothing to count yet</div>",
    '<div style="text-align:center;padding:6px 34px 0;font-size:12px;color:var(--e-on-muted)">Play some music and what you listen to will show up here.</div>', nav(0), h=330)
ym_fail = short(top("Year in Music", "&larr;", ""), _ymchips(),
    '<div style="text-align:center;padding:36px 24px 6px;font-size:22px;color:var(--e-on-muted)">&#9729;</div>',
    '<div style="text-align:center;font-weight:800;font-size:14px;padding:0 34px;position:relative">' + pin(1, "right:8px;top:-4px") + "Could not read your listening history.</div>",
    '<div style="text-align:center;padding:6px 34px 14px;font-size:12px;color:var(--e-on-muted);position:relative">' + pin(2, "right:8px;top:4px") + "Your server keeps it. Check that it can be reached.</div>",
    btn("Try again", False, pin(3, "right:-6px;top:-8px")), nav(0), h=360)
YM_FRAMES = frames([
    figure(ym_ok, "<b>Drawing YM-1 · Year in Music as built, loaded (S-52).</b> Drawn from the picture of the app (a test image) and <code>year_screen.dart</code>; the names are the picture's. Not walked. The cards of REQ-SOC-22 (drawings SOC-D1 to D4) are a PROPOSAL and replace how this looks, not what it counts.", [
        (1, "Three period chips; the year is the current one. <em>REQ-SOC-14</em>"),
        (2, "The minutes, then the plays, songs and artists of the period. <em>REQ-SOC-14</em>"),
        (3, "The listener type and the one fact it rests on. <em>REQ-SOC-14</em>"),
        (4, "Top songs, then Top artists, Top albums, Top genres, Your busiest day, Longest streak, When you listen, New to you, First and latest, each only when there is something to show. The figures are the person's own, from the listening history the server keeps. <em>REQ-SOC-14</em>")]),
    figure(ym_load, "<b>Drawing YM-2 · Year in Music, reading the history (S-52).</b> Read from the code, not walked.", [
        (1, "A spinner and one sentence; the chips already work. <em>REQ-SOC-14</em>")]),
    figure(ym_empty, "<b>Drawing YM-3 · Year in Music, nothing to count yet (S-52).</b> Drawn from the picture of the app.", [
        (1, "One sentence says what makes it fill; there is no button. <em>REQ-SOC-14</em>")]),
    figure(ym_fail, "<b>Drawing YM-4 · Year in Music, the history could not be read (S-52).</b> Read from the code, not walked.", [
        (1, "Says what failed, in words. <em>REQ-SOC-14</em>"),
        (2, "Says where the history lives and what to check. <em>REQ-SOC-14</em>"),
        (3, "Try again reads it again. <em>REQ-SOC-14</em>")]),
])

def _fcard(init, name, what, status, on, pinhtml=""):
    col = "var(--e-accent)" if on else "var(--e-on-muted)"
    mark = "&#9646;&#9646;" if on else "&#10074;&#10074;"
    return ('<div style="flex:none;width:210px;display:flex;gap:8px;align-items:center;background:var(--e-surface);border-radius:12px;padding:8px;position:relative">' + pinhtml
            + f'<div style="width:44px;height:44px;border-radius:8px;background:var(--e-surface-high);display:grid;place-items:center;font-weight:800;flex:none">{init}</div>'
            f'<div style="min-width:0"><div style="font-weight:800;font-size:12px">{name}</div>'
            f'<div style="font-size:10.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:125px">{what}</div>'
            f'<div style="font-size:10px;color:{col}">{mark} {status}</div></div></div>')


fa_card = short(top("Home", "", ""), head("Friends"),
    '<div style="display:flex;gap:8px;padding:16px 12px 6px;overflow:hidden">' + _fcard("NI", "nina", "Paranoid Android &bull; Radiohead", "Listening now", True, pin(1, "right:6px;top:-10px"))
    + _fcard("SA", "sara", "Nassam Alayna El Hawa &bull; Fairouz", "Paused", False, pin(2, "left:6px;top:-10px")) + "</div>", nav(0), h=250)
FA_FRAMES = frames([
    figure(fa_card, "<b>Drawing FA-1 · A friend's card on the Friends shelf as built (S-53), PARTIAL.</b> Read from the code (<code>friends_shelf.dart</code>), not walked. The page named Friend activity in the old drawing of S-53 (a list of friends who share, with \"Listening now\", \"Paused &middot; 12 minutes ago\", \"Listened 2 hours ago\") <strong>does not exist and REQ-SOC-08 does not ask for it</strong>: it stays an old drawing until the owner says whether he wants the page as well as the shelf.", [
        (1, "The card shows the friend's name, the song and artist, and \"Listening now\" in green with bars. With no cover it shows who the friend is (initials), not the song's letter. <em>REQ-SOC-08</em>"),
        (2, "\"Paused\" in grey with a pause mark; the card says nothing about when. <em>REQ-SOC-08</em>")]),
])


def _tm_top(t="Taste match"):
    return top(t, "&larr;", "")


def _tm_switch(on, pinhtml=""):
    knob = "right:2px" if on else "left:2px"
    bg = "var(--e-accent)" if on else "var(--e-surface-high)"
    return ('<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 12px;position:relative">' + pinhtml
            + '<div style="padding-right:10px"><div style="font-weight:700;font-size:12px">Taste match</div><div style="font-size:10px;color:var(--e-on-muted)">Shares your most played artists and genres with this one person. Never your history.</div></div>'
            f'<div style="width:34px;height:18px;border-radius:9px;background:{bg};position:relative;flex:none"><div style="position:absolute;top:2px;{knob};width:14px;height:14px;border-radius:50%;background:#fff"></div></div></div>')


tm_off = short(_tm_top(), '<div style="padding:6px 34px 0 12px;position:relative">' + pin(1, "right:8px;top:6px") + '<div style="font-weight:800;font-size:14px">See what you both like.</div>'
    '<div style="font-size:10.5px;color:var(--e-on-muted)">Each of you has to turn this on. Nothing is shown to either of you before that, and either of you can stop it at any time.</div></div>',
    _tm_switch(False, pin(2, "right:-2px;top:2px")), 
    '<div style="position:relative">' + pin(3, "right:8px;top:6px") + head("Choose a friend") + "</div>",
    row("Nina", "Member", "", '<span style="font-size:10.5px;color:var(--e-accent);font-weight:700">Ask Nina</span>'), row("Sara", "Can invite", "", '<span style="font-size:10.5px;color:var(--e-accent);font-weight:700">Ask Sara</span>'), h=380)
tm_wait = short(_tm_top(), '<div style="padding:6px 12px 0;font-weight:800;font-size:14px">See what you both like.</div>', _tm_switch(True),
    '<div style="padding:10px 34px 14px 12px;font-size:11.5px;position:relative">' + pin(1, "right:8px;top:8px") + "Waiting for Nina to turn it on too.</div>",
    '<div style="padding:0 34px 16px 12px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(2, "right:8px;top:-6px") + "Nina sees nothing of yours until she agrees.</div>", '<div style="height:10px"></div>', btn("Withdraw", True, pin(3, "right:-4px;top:-10px")), h=330)
tm_match = short(_tm_top("You and Nina"), '<div style="padding:6px 12px 0;font-weight:800;font-size:14px;position:relative">' + pin(1, "right:34px;top:6px") + "Your taste, together</div>",
    '<div style="padding:0 12px;font-size:12px;color:var(--e-accent);font-weight:800">72 % match</div>', head("You both like"),
    '<div style="padding:0 12px;font-size:11.5px;line-height:1.5">Radiohead<br>Daft Punk<br>Pink Floyd</div>', head("Favourite genres"),
    '<div style="padding:0 12px;font-size:11.5px;line-height:1.5;position:relative">' + pin(2, "right:12px;top:10px") + "Electronic &middot; 64 %<br>Rock &middot; 47 %<br>Arabic classics &middot; 22 %</div>",
    head("A playlist for the two of you"), row("You + Nina", "Playlist &middot; 50 songs", "", ""), btn("Stop sharing", True, pin(3, "right:-4px;top:-8px")), h=560)
tm_gone = short(_tm_top(), '<div style="padding:6px 34px 0 12px;position:relative">' + pin(1, "right:8px;top:6px") + '<div style="font-weight:800;font-size:14px">You stopped Taste match with Nina.</div>'
    '<div style="font-size:10.5px;color:var(--e-on-muted)">Nothing of yours is shown to her now. What she could see is gone from her screen.</div></div>',
    _tm_switch(False), btn("Turn it on again", False, pin(2, "right:-4px;top:-8px")), h=290)
TM_FRAMES = frames([
    figure(tm_off, "<b>Drawing TM-1 · Taste match, off (S-54), PROPOSAL.</b> Later (COULD, REQ-SOC-15); no screen in the app. The old drawing's words, drawn again.", [
        (1, "Both people must turn it on; nothing is shown before that. <em>REQ-SOC-15</em>"),
        (2, "One switch and one sentence on exactly what is shared: the artists and genres played most, never a history. <em>REQ-SOC-15</em>"),
        (3, "Choose a friend; the friend is asked. Only offered when the server has Taste match on. <em>REQ-SOC-15</em>")]),
    figure(tm_wait, "<b>Drawing TM-2 · Taste match, waiting for the other (S-54), PROPOSAL.</b>", [
        (1, "This person has agreed; the other has not. <em>REQ-SOC-15</em>"),
        (2, "Says that nothing of this person's is shown yet. <em>REQ-SOC-15</em>"),
        (3, "Withdraw stops it at once. <em>REQ-SOC-15</em>")]),
    figure(tm_match, "<b>Drawing TM-3 · Taste match, matched (S-54), PROPOSAL.</b> The figures are samples.", [
        (1, "Both agreed. <em>REQ-SOC-15</em>"),
        (2, "Each still sees only the artists and genres the other shares. <em>REQ-SOC-15</em>"),
        (3, "Either can stop it from here; the match and the shared playlist's link go at once on both screens. <em>REQ-SOC-15</em>")]),
    figure(tm_gone, "<b>Drawing TM-4 · Taste match, withdrawn (S-54), PROPOSAL.</b>", [
        (1, "Takes effect at once on both screens. <em>REQ-SOC-15</em>"),
        (2, "Turning it on again starts from the beginning and needs the other to agree again. <em>REQ-SOC-15</em>")]),
])
SOC_P3_CONTROLS = controls([
    K("Year in Music: the period chips (This month, the year, All time)", "Z4", "Choose the period; the figures are counted again on the phone (picture S-52, drawing YM-1)", "L", "The same page", "REQ-SOC-14", "EXISTS"),
    K("Year in Music: Try again (the history could not be read)", "Z4", "(read from the code, YM-4) reads the history again; the other states are YM-2 (reading) and YM-3 (nothing to count yet)", "S", "The same page", "REQ-SOC-14", "UNKNOWN"),
    K("A friend's card on the Friends shelf (name, song, Listening now / Paused)", "Z4", "(read from the code, FA-1) shows what a friend plays; the card is read as one sentence by a screen reader", "S", "S-26", "REQ-SOC-08", "UNKNOWN"),
    K("Friend activity on a wide window", "Z4", "On an expanded window (REQ-CLT-11) the friends who share are listed in the second pane, newest first; on a phone there is no separate page: the Friends shelf on Home and each friend\u2019s profile carry it (decided by the advisor, D-88, reuse before new, D-75/76)", "S", "The player", "REQ-SOC-08, REQ-CLT-11", "MISSING"),
    K("Taste match: the switch and Choose a friend (later)", "Z4", "(old drawing S-54, TM-1) turns it on for one friend and asks the friend; nothing is shown until both agree", "S", "TM-2 or TM-3", "REQ-SOC-15", "MISSING"),
    K("Taste match: Withdraw, Stop sharing, Turn it on again (later)", "Z4", "(old drawing S-54, TM-2 to TM-4) stop it at once on both screens, or start again", "S", "TM-4 or TM-1", "REQ-SOC-15", "MISSING"),
])

# ---------------------------------------------------------------- Bring your music (S-06): no screen in the app, the old drawings' words as PROPOSAL
def _bm_way(n, t, d, later=False, pinhtml=""):
    o = ";opacity:.5" if later else ""
    return ('<div style="position:relative">' + pinhtml + '<div style="display:flex;gap:10px;align-items:center;padding:8px 12px' + o + '">'
            + f'<div style="width:20px;height:20px;border-radius:50%;background:var(--e-surface-high);display:grid;place-items:center;font-weight:800;font-size:11px;flex:none">{n}</div>'
            f'<div style="padding-right:30px"><div style="font-weight:700;font-size:12px">{t}</div><div style="font-size:10px;color:var(--e-on-muted)">{d}</div></div></div></div>')


bm_1 = short(top("Encore", "", "&#8981;"), '<div style="padding:30px 34px 4px 16px;font-size:17px;font-weight:800;position:relative">' + pin(1, "right:8px;top:34px") + "Bring your music</div>",
    '<div style="padding:0 16px 8px;font-size:11.5px;color:var(--e-on-muted)">Bring your playlists and artists over from Spotify or YouTube Music.</div>',
    _go("From Spotify", False, pin(2, "right:-6px;top:-6px")), _go("From YouTube Music", False, "", True),
    '<div style="text-align:center;margin-top:12px;font-size:11.5px;color:var(--e-accent);position:relative">' + pin(3, "right:60px;top:-8px") + "Skip for now</div>", h=360)
bm_sp = short(top("From Spotify", "&larr;", ""), '<div style="padding:6px 16px;font-size:11.5px;color:var(--e-on-muted)">Three ways, the first is the easiest.</div>',
    _bm_way(1, "Share it to Encore", "In Spotify, open a playlist, choose Share, then choose Encore.", False, pin(1, "right:8px;top:12px")),
    _bm_way(2, "Paste a link", "Copy the link of a playlist, then paste it here.", False, pin(2, "right:8px;top:12px")),
    _bm_way(3, "Use Spotify's data file", "One file with all your playlists at once.", False, pin(3, "right:8px;top:12px")),
    '<div style="text-align:center;margin-top:10px;font-size:11.5px;color:var(--e-accent)">Back</div>', h=340)
bm_yt = short(top("From YouTube Music", "&larr;", ""), '<div style="padding:6px 16px;font-size:11.5px;color:var(--e-on-muted)">Three ways, the first is the easiest.</div>',
    _bm_way(1, "Share it to Encore", "In YouTube Music, open a playlist, choose Share, then choose Encore."),
    _bm_way(2, "Paste a link", "Copy the link of a playlist, then paste it here."),
    _bm_way(3, "The file with all your YouTube Music data", "later", True, pin(1, "right:8px;top:12px")),
    '<div style="text-align:center;margin-top:10px;font-size:11.5px;color:var(--e-accent)">Back</div>', h=340)
bm_card = short(top("Home", "", ""), '<div style="padding:10px 16px 2px;font-size:14px;font-weight:800">Start with something</div>',
    '<div style="margin:8px 12px;padding:12px;border-radius:14px;background:var(--e-surface);position:relative">' + pin(1, "right:8px;top:8px")
    + '<div style="font-weight:800;font-size:13px">Bring your music</div><div style="font-size:10.5px;color:var(--e-on-muted);padding-right:30px">From Spotify or YouTube Music.</div>'
    '<div style="margin-top:8px;display:inline-block;background:var(--e-surface-high);border-radius:16px;padding:6px 12px;font-size:11px;font-weight:700;position:relative">' + pin(2, "right:-30px;top:-2px") + "Bring it over</div></div>", nav(0), h=300)
BM_FRAMES = frames([
    figure(bm_1, "<b>Drawing BM-1 · Bring your music, after joining (S-06), PROPOSAL.</b> No screen in the app. The old drawing's words (US-05): two sources and a way out, once per person, not once per device; Spotify and YouTube Music are named in words, with no logo or colour of theirs.", [
        (1, "One welcome screen that follows joining. <em>REQ-IMP-01</em>"),
        (2, "A source; it shows the ways for that source (BM-2, BM-3). <em>REQ-IMP-01</em>"),
        (3, "Skip for now ends the offer; Home keeps a card (BM-4). <em>REQ-IMP-01</em>")]),
    figure(bm_sp, "<b>Drawing BM-2 · The three ways for Spotify (S-06), PROPOSAL.</b> The share route first, in plain words; each way has a small picture in the old drawing.", [
        (1, "Share it to Encore: the app already accepts a share from another app (<code>AndroidManifest.xml</code>, <code>ACTION_SEND</code>). <em>REQ-IMP-01</em>"),
        (2, "Paste a link: the field of the page Import music, which exists (picture S-72). <em>REQ-IMP-01, 02</em>"),
        (3, "Spotify's data file: the Choose a file button of the same page. <em>REQ-IMP-01, 02</em>")]),
    figure(bm_yt, "<b>Drawing BM-3 · The three ways for YouTube Music (S-06), PROPOSAL.</b> US-05 defines a data file for Spotify only and the server has no reader for a YouTube Music file, so the third row is drawn grey, one line, not pressable.", [
        (1, "\"later\": nothing happens when it is pressed. <em>REQ-IMP-01</em>")]),
    figure(bm_card, "<b>Drawing BM-4 · Bring your music after Skip, on Home (S-06), PROPOSAL.</b> A card that stays, dismissible, until the first import; Settings, Import music is always there.", [
        (1, "The card; the old drawing says it is dismissible. <em>REQ-IMP-01</em>"),
        (2, "Bring it over opens BM-1's sources. <em>REQ-IMP-01</em>")]),
])
IMP_P3_CONTROLS = controls([
    K("Bring your music: From Spotify, From YouTube Music, Skip for now (BM-1, new)", "Z4", "The welcome screen after joining (old drawing S-06); a source opens its ways, Skip ends the offer once", "I", "BM-2, BM-3, or Home", "REQ-IMP-01", "MISSING"),
    K("Bring your music: Share it to Encore, Paste a link, Use Spotify's data file (BM-2, new)", "Z4", "Three ways, the share route first; the link and the file are the page Import music as built (picture S-72)", "J", "S-20", "REQ-IMP-01", "MISSING"),
    K("Bring your music: Back (BM-2, BM-3, new)", "Z4", "Returns to the two sources", "I", "BM-1", "REQ-IMP-01", "MISSING"),
    K("Home's Bring your music card: Bring it over, dismiss (BM-4, new)", "Z4", "The card Home shows after Skip, until the first import; Bring it over opens the sources", "I", "BM-1", "REQ-IMP-01", "MISSING"),
])

# ---------------------------------------------------------------- Language and Accessibility options (S-75): later, old words as PROPOSAL
def _la_row(t, d, end="", pinhtml=""):
    return ('<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 12px;position:relative">' + pinhtml
            + f'<div style="padding-right:36px"><div style="font-weight:700;font-size:12px">{t}</div><div style="font-size:10px;color:var(--e-on-muted)">{d}</div></div><span style="font-size:11px;color:var(--e-on-muted);margin-right:30px;white-space:nowrap">{end}</span></div>')


la_lang = short(top("Language", "&larr;", ""), '<div style="padding:4px 34px 4px 12px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(1, "right:8px;top:4px") + "Later. Drawn so the layout is decided; it ships with the first translation.</div>",
    _la_row("Follow the phone", "The language of the phone, if Encore has it. Otherwise English.", "&#10003;", pin(2, "right:8px;top:12px")),
    _la_row("English", "", ""), _la_row("Fran&ccedil;ais", "", ""), _la_row("&#1575;&#1604;&#1593;&#1585;&#1576;&#1610;&#1577;", "Right to left languages mirror the whole screen.", "", pin(3, "right:8px;top:12px")), h=330)
la_acc = short(top("Accessibility options", "&larr;", ""), '<div style="padding:4px 34px 4px 12px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(1, "right:8px;top:4px") + "Later. Drawn so the layout is decided; the phone's own settings keep working until then.</div>",
    head("Reading"), _la_row("Text size", "On top of your phone's own text size.", "120 %", pin(2, "right:8px;top:12px")),
    _la_row("Lyrics text size", "Set in Lyrics.", ""), head("Motion"), _la_row("Stop motion", "Follows your phone's \"Remove animations\". Covers, bars and rings stand still.", "", pin(3, "right:8px;top:12px")), h=400)
LA_FRAMES = frames([
    figure(la_lang, "<b>Drawing LA-1 · Language (S-75), PROPOSAL, later.</b> The old drawing's words. A language is listed only when its words are done: no empty rows and no \"coming soon\". French and Arabic come first (<code>docs/tasks/P6-later.md</code>).", [
        (1, "A page that says it is later; it ships with the first translation. <em>REQ-SET-09</em>"),
        (2, "Follow the phone is first and is the default. <em>REQ-SET-09</em>"),
        (3, "A right-to-left language mirrors the whole screen. <em>REQ-SET-09, REQ-NFR-27</em>")]),
    figure(la_acc, "<b>Drawing LA-2 · Accessibility options (S-75), PROPOSAL, later.</b> The old drawing's words. Today Encore follows Android's own text size (<code>MediaQuery.textScalerOf</code>); the old drawing says it follows Remove animations too, but the app's own code does not read that setting (searched for <code>disableAnimations</code> in <code>app/lib</code>; Flutter's own widgets may).", [
        (1, "A page that says it is later. <em>REQ-SET-09</em>"),
        (2, "Encore's own text size on top of the phone's. <em>REQ-SET-09</em>"),
        (3, "Stop motion would follow the phone's setting; covers, bars and rings stand still. <em>REQ-SET-09</em>")]),
])
SET_P3_CONTROLS = controls([
    K("Language: Follow the phone, a language (later, LA-1)", "Z4", "Chooses the language of the app; a language is listed only when its words are done", "L", "The same page, in that language", "REQ-SET-09", "MISSING"),
    K("Accessibility options: Text size, Stop motion (later, LA-2)", "Z4", "Encore's own text size on top of the phone's; stops the motion of covers, bars and rings", "L", "How the app looks", "REQ-SET-09", "MISSING"),
])
