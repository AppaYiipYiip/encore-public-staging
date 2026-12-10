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
