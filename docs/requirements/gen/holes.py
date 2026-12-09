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
