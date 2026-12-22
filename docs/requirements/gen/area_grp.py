from gen import *

Q4 = ("another important feature for me and my friends is that when we are out, we want to use our phones as a single powerful speaker, like merge our phones to play one song. "
      "i need the app to be able to sync our phones for us, bluethoth or idk, we dont need internet for that, maybe only one person with internet he plays songs from server or locally downloaded songs . "
      "friends or no, it should be able to pick up these profiles are near you, merge into one speaker. this shouldnt be in the homepage, it s a niche requirement, we do need it with my friends sometimes.")

b = []
b.append(decided([
    "<strong>Name and place.</strong> \"Nearby speaker\". It is <strong>not on Home</strong> and not on any shelf: it is reached from Settings, and while it runs the mini player shows one line, \"Nearby speaker · 4 phones\", because the person must be able to stop it.",
    "<strong>How it works, in one paragraph.</strong> One phone is the <em>host</em> and chooses the music. The other phones are <em>guests</em>. The host sends each song to the guests <em>phone to phone</em> (no server, no internet), and tells everyone the exact moment to start; every phone plays the song itself, so the group is as loud as the number of phones. Guests need no internet and no downloaded music. The host needs internet only for songs that are not downloaded on the host.",
    "<strong>Phones, not Bluetooth speakers.</strong> Bluetooth sound (A2DP) cannot play the same song on several phones in time, and Auracast, the new Bluetooth broadcast in Android 16, sends sound to headphones and speakers, not to other phones (research below). The radios are used only to find each other and to carry the files and the timing; the sound comes out of each phone's own speaker.",
    "<strong>Who can join.</strong> Friends or not: the host sees \"Mia wants to join\" with her profile name and picture and says yes or no. The host can switch on \"Let my friends in without asking\" (REQ-GRP-04). A host is visible to phones nearby <strong>only while the Nearby speaker screen is open on the host</strong>, never in the background.",
    "<strong>Songs.</strong> Downloaded songs of the host, and songs the host can stream from the host's server. The guests keep nothing: the files live in a private cache that is emptied when the group ends, they are never shown in the library or as a file, and they cannot be shared on (D-16: no file leaves a person's server for keeps).",
    "<strong>The sound must be in time, and this is not yet proven.</strong> The numbers (30 ms steady, 50 ms worst, 8 phones) are the advisor's and are tagged PROPOSAL. Nobody has measured what Android phones can do with the sound of several phones side by side; measurements M-6 to M-8 (section 6) are owed before the numbers are approved, and the page names what changes if they cannot be met.",
    "<strong>Architecture is decided before any code</strong> (a pending decision, section 6): the radio and message layer sits behind one interface; the first implementation is Google's Nearby Connections; a second one over a shared Wi-Fi or one phone's hotspot (found like a server is found today) keeps phones without Google Play services in.",
]))

b.append(h2("1. What the owner said, and what exists"))
b.append(callout('The owner, 9 Dec 2026 (fourth message): <em>"' + Q4 + '"</em>'))
b.append(table(["Wish", "As built (read in the code, not walked)"], [
    ["Phones merged into one speaker", pill("s-missing", "MISSING") + " nothing in the app plays in step with another phone except the Jam, which needs the internet and a server; the app's package list has no Bluetooth, Wi-Fi Direct or nearby-devices package."],
    ["No internet needed", pill("s-missing", "MISSING") + " every shared playback today goes through the server."],
    ["One person with internet plays songs from the server or downloaded songs", pill("s-partial", "PARTIAL") + " the host's own player already plays both kinds; sending the file to other phones is new."],
    ["Phones near me are found, friends or not", pill("s-missing", "MISSING") + " no discovery of people nearby exists; finding a server by mDNS is the nearest thing (ADR-R40)."],
    ["Not on the home page", pill("s-exists", "EXISTS") + " (nothing to remove) this is a requirement on the new screen's place."],
]))

b.append(h2("2. What exists in the world (read 9 Dec 2026)"))
b.append(table(["Option", "What the sources say", "Use for Encore"], [
    ["Google Nearby Connections (Android, Play services)", "Works offline over Bluetooth, BLE and Wi-Fi; strategies <em>P2P_CLUSTER</em> (default, groups within radio range, about 100 m, lower bandwidth), <em>P2P_STAR</em> and <em>P2P_POINT_TO_POINT</em> (more bandwidth, stricter shape); payloads of bytes (about 1 MB each), files and streams; files land in the receiver's Downloads folder with a generic name; discovery needs the Nearby devices or location permission depending on the Android version. <a href=\"https://developers.google.com/nearby/connections/overview\">overview</a>, <a href=\"https://developers.google.com/nearby/connections/strategies\">strategies</a>, <a href=\"https://developers.google.com/android/reference/com/google/android/gms/nearby/connection/Payload\">payload</a>", "The first transport. One host and several guests is a star; the exact strategy is chosen after M-7. The file landing place is a risk: the file must be moved to a private cache at once or sent as a stream (REQ-GRP-07)."],
    ["Bluetooth audio (A2DP)", "One phone to one speaker or headset; no standard way to play one song on several phones in time.", "Not usable for phones as speakers."],
    ["Auracast / LE Audio broadcast (Android 16 and newer)", "A phone broadcasts sound to several <em>headphones or speakers</em> that support LE Audio; both sides need LE Audio; supported on some Pixel, Galaxy and Xiaomi phones. <a href=\"https://blog.google/products-and-platforms/platforms/android/le-audio-auracast-support/\">Google</a>", "Not a way to make phones into speakers. A future option for guests who wear LE Audio headphones."],
    ["Synchronised playback by a clock", "Patent literature describes the same design as below: a master measures the network latency to each slave, each slave computes its clock offset from the master and the latency, and playback starts at an agreed time; delays among devices under 100 ms are called acceptable \"under some circumstances\". No source gives measured accuracy on Android phones.", "The design of REQ-GRP-05. The accuracy is unproven (M-6)."],
]))
b.append(callout("What could not be established from published sources: how closely two ordinary Android phones can be made to play the same sound over Nearby Connections, whether the host keeps its Wi-Fi internet while the group uses Wi-Fi, and where a received file ends up. These are the three measurements of section 6.", "bad"))

b.append(h2("3. What the person sees (drawings)"))
ph_entry = phone(top("Settings", "‹", ""),
    row("Playback", "Crossfade, normalise, equalizer", "", "›"),
    row("Downloads", "Where songs are kept", "", "›"),
    row("Nearby speaker", "Play one song on several phones, no internet needed", "", "›", pin(1, "right:-2px;top:-6px")),
    row("Get new music", "Alerts", "", "›"),
    row("Privacy", "Who can see what", "", "›"),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted);position:relative">' + pin(2, "right:-4px;top:-8px") + 'Not on Home, not in the player menu. One line appears in the mini player only while it is running.</div>',
    nav(2))
ph_start = phone(top("Nearby speaker", "‹", ""),
    '<div style="text-align:center;padding:8px 22px 2px;font-size:12px;color:var(--e-on-muted)">Put your phones next to each other and play one song on all of them. Nobody needs internet except the phone that plays songs from the server.</div>',
    btn("Start a speaker", False, pin(3, "left:-2px;top:-8px")),
    btn("Join a speaker nearby", True, pin(4, "left:-2px;top:-8px")),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted);position:relative">' + pin(5, "right:-4px;top:-8px") + 'Uses Bluetooth and Wi-Fi to find phones near you. It does not use your mobile data. Turn on Bluetooth and Wi-Fi if they are off.</div>',
    nav(2))
ph_host = phone(top("Sara's speaker", "‹", "⋮"),
    '<div style="padding:2px 12px;font-size:11px;color:var(--e-accent);position:relative">● Playing on 4 phones' + pin(6, "right:2px;top:-4px") + '</div>',
    card('<div style="display:flex;gap:9px;align-items:center"><div class="ph-cover"></div><div><div style="font-weight:700;font-size:12.5px;color:var(--e-accent)">Sunflower</div><div style="font-size:11px;color:var(--e-on-muted)">Post Malone · next song is ready on all phones</div></div></div>'),
    head("Phones"),
    row("Sara (this phone)", "Host", "", ""),
    row("Mia", "In time", "", "⋮", pin(7, "right:-2px;top:-6px")),
    row("Karim", "In time · Bluetooth speaker, set by itself", "", "⋮"),
    row("Nina wants to join", "Nearby · asked just now", "", "✓ ✕", pin(8, "left:-4px;top:-6px")),
    btn("Stop the speaker", True, pin(9, "left:-2px;top:-8px")),
    mini("Sunflower", "Nearby speaker · 4 phones"))
ph_guest = short(top("Nearby speaker", "‹", ""),
    '<div style="padding:8px 12px 2px;font-weight:700;font-size:12px;color:var(--e-on-muted)">Looking for phones near you…</div>',
    row("Sara's speaker", "Nearby · you are friends", "", "Join", pin(10, "left:-6px;top:-2px")),
    row("Daniel's speaker", "Nearby", "", "Join"),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted);position:relative">' + pin(11, "right:-4px;top:-8px") + 'After you join: the host lets you in, the song arrives on your phone, and it starts together with the others. You need no internet. Turn your volume up.</div>',
    '<div class="ph-card" style="font-size:11.5px;position:relative">' + pin(12, "right:-4px;top:-8px") + 'Every phone keeps in step by itself, also with a Bluetooth speaker.</div>', h=380)
b.append(frames([
    figure(ph_entry, "<b>Drawing G-1 · The way in: Settings (S-70 row).</b>", [
        (1, "One row, in Settings. <em>REQ-GRP-01</em>"),
        (2, "Nowhere else: not on Home, not in the player. <em>REQ-GRP-01</em>")]),
    figure(ph_start, "<b>Drawing G-2 · Nearby speaker, not started (S-55).</b>", [
        (3, "Host: start. <em>REQ-GRP-02</em>"),
        (4, "Guest: look for a host. <em>REQ-GRP-03</em>"),
        (5, "What it uses, in words. <em>REQ-GRP-14</em>")]),
    figure(ph_host, "<b>Drawing G-3 · The host's view while it plays (S-55, S-30).</b>", [
        (6, "How many phones; the mini player carries the same line. <em>REQ-GRP-01, 13</em>"),
        (7, "A phone's menu: Remove; Check it with the microphone. <em>REQ-GRP-11</em>"),
        (8, "A phone asks to join: yes or no. <em>REQ-GRP-04</em>"),
        (9, "Stop ends it for everyone and empties the cache on every phone. <em>REQ-GRP-07</em>")]),
    figure(ph_guest, "<b>Drawing G-4 · A guest finds a speaker (S-55).</b>", [
        (10, "Hosts found nearby; a friend is marked. <em>REQ-GRP-03</em>"),
        (11, "What will happen, in one sentence. <em>REQ-GRP-06, 14</em>"),
        (12, "Nothing to set: the phones keep in step by themselves. <em>REQ-GRP-11</em>")]),
]))

ph_guest2 = phone(top("Sara's speaker", "‹", ""),
    '<div style="padding:2px 12px;font-size:11px;color:var(--e-accent);position:relative">● Playing on 4 phones · this phone is in step' + pin(1, "right:2px;top:-4px") + '</div>',
    card('<div style="display:flex;gap:9px;align-items:center"><div class="ph-cover"></div><div><div style="font-weight:700;font-size:12.5px;color:var(--e-accent)">Sunflower</div><div style="font-size:11px;color:var(--e-on-muted)">Post Malone · the host controls the music</div></div></div>'),
    row("Mute this phone", "Silences this phone; you stay in the group", "", '<span style="display:inline-block;width:30px;height:16px;border-radius:8px;background:var(--e-surface-high)"></span>', pin(2, "right:-2px;top:-6px")),
    row("Sounds late? Check with the microphone", "About 5 seconds; nothing is recorded or sent", "", "›", pin(3, "right:-2px;top:-6px")),
    btn("Leave the speaker", True, pin(4, "left:-2px;top:-8px")),
    mini("Sunflower", "Nearby speaker · 4 phones"))
b.append(frames([
    figure(ph_guest2, "<b>Drawing G-15 · A guest, joined (S-55).</b> The page a guest has once the song plays; the host's page is G-3.", [
        (1, "How many phones, and that this one is in step. <em>REQ-GRP-05, 13</em>"),
        (2, "Mute this phone without leaving. <em>REQ-GRP-09</em>"),
        (3, "The microphone check, only when a person hears this phone late. <em>REQ-GRP-11</em>"),
        (4, "Leave: the group goes on without this phone, and the songs it received are removed. <em>REQ-GRP-10, 07</em>")]),
]))

b.append(h2("4. Every control"))
b.append(h3("S-70 Settings: the new row"))
b.append(controls([K("Nearby speaker", "Z4", "A row in Settings (drawing G-1); opens S-55", "I", "S-55", "REQ-GRP-01", "MISSING")]))
b.append(h3("S-55 Nearby speaker (new)"))
b.append(controls([
    K("Start a speaker", "Z4", "A button on the page (G-2). This phone becomes the host: it starts advertising its session name and asks for the permissions it needs", "L over the radio; nothing goes to the server", "The host view (G-3)", "REQ-GRP-02", "MISSING"),
    K("Join a speaker nearby", "Z4", "A button on the page (G-2). This phone looks for hosts and lists them; it is not visible while looking", "L over the radio", "G-4", "REQ-GRP-03", "MISSING"),
    K("A host in the list: Join", "Z5", "The word at the end of a host's row (G-4). Asks the host to let this phone in; shows \"Waiting for Sara…\"", "L the host's phone answers over the radio", "Joined, or \"Sara said no\"", "REQ-GRP-03, 04", "MISSING"),
    K("Host: Play / Pause / Next / Previous / seek (the normal player)", "Z9", "Controls the whole group; the player is the ordinary one", "L", "Every phone follows", "REQ-GRP-05, 09", "MISSING"),
    K("Host: the queue and Add to queue", "Z10", "Choose songs as always (the song menu's row); only songs that can be sent (downloaded or streamable by the host) are accepted", "L", "Songs of a friend's phone are not added", "REQ-GRP-07, 08", "MISSING"),
    K("Host: a phone asks to join (✓ ✕)", "Z5", "The two marks at the end of the asking phone's row (G-3). Lets it in or refuses it; \"Let my friends in without asking\" is a switch in the ⋮ menu", "L", "The phone appears in the list", "REQ-GRP-04", "MISSING"),
    K("Host: Check every phone", "Z4", "A row on the host’s page (G-3): asks for the microphone at that tap; every phone plays its tone in turn while this phone listens (about 1 s per phone); then one sentence per phone that was moved or not heard", "J", "The same page; each row says In step", "REQ-GRP-11", "MISSING"),
    K("Host: a phone's ⋮", "Z5", "The menu at the end of a phone's row (G-3): Remove from the group; Check it with the microphone (runs the check of REQ-GRP-11 on that phone)", "I", "A removed phone is told once", "REQ-GRP-11, 13", "MISSING"),
    K("Host: Stop the speaker", "Z4", "A button at the foot of the page (G-3). Ends the group; every phone stops; each phone deletes the received songs", "L", "S-55 not started", "REQ-GRP-07", "MISSING"),
    K("Guest: Leave", "Z4", "A button at the foot of the guest's page (drawing G-15). This phone leaves; the group goes on", "L", "S-55 not started", "REQ-GRP-10", "MISSING"),
    K("Guest: Mute this phone", "Z4", "A switch on the guest's page (G-15). Silences this phone without leaving", "L", "A muted row on the host's list", "REQ-GRP-09", "MISSING"),
    K("Guest: Sounds late? Check with the microphone", "Z4", "A row on the guest's page (G-15). Asks for the microphone only now, with the sentence of REQ-GRP-11; plays a short tone, listens for about 5 seconds, corrects this phone and says by how much in words (\"Your phone was a little late; it is in step now\")", "S", "The same page; the row says \"Checked just now\"", "REQ-GRP-11", "MISSING"),
    K("Advanced: move the sound by hand", "Z11", "Under the guest page's ⋮, Advanced (not on the page itself): − 5 ms / + 5 ms / Reset, up to 300 ms either way, for earbuds the microphone cannot hear; kept for this phone and this output", "I", "—", "REQ-GRP-11", "MISSING"),
    K("The permission and \"turn on Bluetooth / Wi-Fi\" cards", "Z4", "A card with one sentence and one button (G-5, G-6): explain in words what is needed and open the system's page", "L the system answers", "System settings", "REQ-GRP-14", "MISSING"),
]))
b.append(h3("S-30 Mini player: one line while a group runs"))
b.append(controls([
    K("\"Nearby speaker · 4 phones\" and a Stop control", "Z7", "A line in the mini player while a group runs (G-3): shows that this phone is in a group; tapping opens S-55", "I", "S-55", "REQ-GRP-01", "MISSING"),
    K("The Stop control of that line", "Z7", "Stops the speaker on the host's phone, or leaves it on a guest's phone", "L", "S-55 not started", "REQ-GRP-01, 07", "MISSING"),
]))

b.append(h2("5. Requirements"))
b.append(req("REQ-GRP-01", "A nearby speaker is reached from Settings, never from Home", "MUST", "PROPOSAL",
    "The nearby speaker shall be started and joined only from S-55, which is opened from a row in Settings; no shelf, card or button on Home shall offer it; while a group runs, the mini player shall show one line naming it and the number of phones, which opens S-55.",
    ("MISSING", "(read) nothing exists."),
    "Inspection of Home and the player for any entry (none); Settings has the row; with a group running the mini player shows the line and a tap opens S-55.",
    "Inspection + demonstration.",
    why="The owner, 9 Dec 2026: \"this shouldnt be in the homepage, it s a niche requirement\". Settings as the place, and the mini-player line, are the advisor's."))
b.append(req("REQ-GRP-02", "Start a speaker", "MUST", "PROPOSAL",
    "A person shall be able to start a speaker from their phone; their phone shall then be the host, visible to phones nearby under a session name (their profile name by default, which they can change) for as long as S-55 is open on it.",
    ("MISSING", "(read) nothing exists."),
    "Start: a second phone within 10 m lists it within 10 s (the numbers are the advisor's); leave S-55 or lock the screen for a minute: the host is no longer visible (a new phone does not list it) but the group that exists goes on.",
    "Demonstration on two real phones.",
    why="The owner, 9 Dec 2026: \"it should be able to pick up these profiles are near you, merge into one speaker\". The numbers, and \"visible only while the screen is open\", are the advisor's, for privacy and battery."))
b.append(req("REQ-GRP-03", "Find and join a speaker nearby", "MUST", "PROPOSAL",
    "A person shall be able to look for hosts near them, see each host's session name (and mark it if the host is a friend), and ask to join; the looking phone shall not itself be visible.",
    ("MISSING", "(read) nothing exists."),
    "Three phones: two hosts and a guest: the guest lists both and joins either; a friend host shows the friend mark; the looking guest is not listed by anyone.",
    "Demonstration.",
    why="The owner, 9 Dec 2026: \"friends or no, it should be able to pick up these profiles are near you\". That the looking phone is itself invisible is the advisor's."))
b.append(req("REQ-GRP-04", "The host lets people in", "MUST", "PROPOSAL",
    "Every phone that asks to join shall be shown to the host with its profile name and picture, and shall be let in only when the host says yes; the host shall be able to switch on \"Let my friends in without asking\".",
    ("MISSING", "(read) nothing exists."),
    "A stranger's phone asks: the host sees the name and picture and refuses: the stranger is told once and receives nothing, not even the song's name. With friends on, a friend is let in at once.",
    "Demonstration + test of the message layer.",
    why="The need (\"friends or no\") is the owner's; refusing by default is the advisor's, so that a stranger in a crowd cannot attach to a person's speaker."))
b.append(req("REQ-GRP-05", "One song, in time, on every phone", "MUST", "PROPOSAL",
    "A song shall start on every phone of the group at the same moment and stay together: no two phones shall differ by more than 30 ms for 95 % of a song and never by more than 50 ms, measured at the speakers on real phones; a phone that drifts shall correct itself without an audible jump.",
    ("MISSING", "(read) nothing exists; the Jam's clock exchange (<code>docs/13</code> section 5) is the nearest design and is server-based."),
    "Measurement M-6: three real phones play a 4-minute test song; a fourth device records them; the delay between phones is read from the recording at 20 points; also with one guest wearing Bluetooth earbuds before and after its nudge (REQ-GRP-11). <strong>If the figures cannot be met on the owner's phones, the number is changed with the evidence, not the test.</strong>",
    "Test (M-6) + demonstration.",
    why="\"Sync our phones\" is the owner's need. 30 ms and 50 ms are the advisor's (several phones in one room are heard as an echo when they differ by much more than a few tens of milliseconds; the patents quoted in section 2 call under 100 ms acceptable only \"under some circumstances\").",
    reuse="The design is a shared clock plus a start time, as the Jam does over the internet; the new part is that the clock and the audio come over the nearby link."))
b.append(req("REQ-GRP-06", "Guests need no internet", "MUST", "OWNER",
    "A guest phone shall need no mobile data, no Wi-Fi network and no Encore server to take part, and shall be able to take part with its internet switched off; the host shall need internet only for songs that are not downloaded on the host.",
    ("MISSING", "(read) nothing exists."),
    "Guests in airplane mode with Bluetooth and Wi-Fi switched back on: they join and play a downloaded song of the host; the host plays a streamed song with its own internet and the guests hear it.",
    "Demonstration (airplane mode).",
    source="The owner, 9 Dec 2026: \"we dont need internet for that, maybe only one person with internet he plays songs from server or locally downloaded songs\"."))
b.append(req("REQ-GRP-07", "Songs travel phone to phone and are never kept", "MUST", "PROPOSAL",
    "The host shall send each song to the guests over the nearby link; a guest shall hold it only in a private cache of the app, never in the library, never in a folder the person can open, and never shared on; every phone shall delete what it received when the group ends, when it leaves, and at the next start of the app.",
    ("MISSING", "(read 10 Dec 2026) nothing of the nearby speaker exists. The worry that a received file lands in the Downloads folder belongs to Nearby Connections' file payloads; the design sends songs as stream payloads instead, decided (A-1, D-88), which should leave no file on the guest phone; that is the design, not something read in code, and M-8 confirms it on a guest phone after a group."),
    "After a group ends and after a leave, an inspection of the guest phone's storage finds no audio file of the group (app cache, Downloads, media store); a song cannot be found in the library, and the app cannot share it.",
    "Test + inspection on a real phone (M-8).",
    why="D-16 and <code>docs/13</code> section 5: no file stays with a person who does not own it. The advisor's rule applies it to phones nearby; if the transport cannot honour it, a stream payload or the other transport is used instead of weakening the rule."))
b.append(req("REQ-GRP-08", "The next songs are sent ahead", "SHOULD", "PROPOSAL",
    "While a song plays, the host shall send the next two songs to every guest, so that a skip or the end of a song starts the next one at once on every phone; when a guest does not have the next song yet, the group shall wait for it for at most 5 s and say so.",
    ("MISSING", "(read) nothing exists."),
    "A queue of three 4 MB songs on four phones: songs two and three start within 1 s of the skip on every phone; with one slow guest the group waits no more than 5 s and the screen says \"Waiting for Karim's phone\". The numbers are the advisor's.",
    "Demonstration + timing run (M-7).",
    why="Without it every song would begin with a pause while the file is sent."))
b.append(req("REQ-GRP-09", "Host controls; guests can mute or leave", "SHOULD", "PROPOSAL",
    "Only the host shall play, pause, skip, seek and change the queue; a guest shall be able to mute its own phone and to leave.",
    ("MISSING", "(read) nothing exists."),
    "A guest's pause attempt (the lock screen button) pauses only itself and says \"Only Sara controls the speaker\"; the host's pause pauses every phone within 0.3 s.",
    "Demonstration.",
    why="A small group in a room has one person choosing the music. Letting guests add songs is a later option (a Jam is for that)."))
b.append(req("REQ-GRP-10", "A phone that drops or joins late catches up", "SHOULD", "PROPOSAL",
    "A phone that loses the link shall try to rejoin for 60 s and, when it is back, shall catch up to the song and the second the group is at; a phone that joins late shall start the current song in time, from the right second.",
    ("MISSING", "(read) nothing exists."),
    "Walk a guest out of range and back within 30 s: it is silent while away and back in time (REQ-GRP-05's figures) within 5 s of returning; a late joiner starts mid-song in time.",
    "Demonstration.",
    why="People move around when out."))
b.append(req("REQ-GRP-11", "Phones keep in step by themselves; a microphone check when one sounds late", "MUST", "OWNER",
    "Each phone shall be put in step without anybody setting anything: the group's shared clock plus the delay the phone's own audio system reports for the output in use (its speaker, a cable, Bluetooth earbuds or a speaker, a car), read when a song starts and whenever the output changes; no delay setting shall be on the main page. "
    "When a person still hears a phone late (a Bluetooth speaker or a soundbar that reports its delay wrongly), that phone's page (guest) or its row's menu (host) shall offer <em>Check with the microphone</em>: the microphone permission is asked only at that tap, with the words <em>\u201cThe microphone listens for about 5 seconds to a short tone. Nothing is recorded or sent.\u201d</em>; the check measures how late that phone's sound arrives and corrects it; the result is kept for that phone and that output and said in words. "
    "<strong>For a whole group</strong> (five friends, five phones), the host’s page shall offer <em>Check every phone</em>: one phone listens (the host’s, or any phone the host picks, held where the people are) while every phone in turn plays a short tone of its own, about one second each, so five phones take about eight seconds; each phone’s lateness is measured against the listening phone and corrected; a phone the microphone could not hear (another room, too quiet) is named in a sentence and keeps its automatic figure. Sound itself takes about 3 ms per metre, so the phones are put in step <em>where the listening phone is</em>; the page says to hold it where people sit. A refusal of the microphone changes nothing else. A move of the sound by hand (minus 300 to plus 300 ms in 5 ms steps) stays only under Advanced, for earbuds no microphone can hear.",
    ("MISSING", "(read) nothing exists."),
    "Measurement M-21 on two real phones and one Bluetooth speaker: with no check the automatic figure alone keeps the phones within REQ-GRP-05's numbers for the built-in speakers; with the Bluetooth speaker the check brings the offset from its measured value back within 30 ms in one run; the permission is asked only at the tap; an inspection finds no audio file written and no network traffic during the check; with the permission refused the group plays on unchanged; with five phones in one room, one Check every phone run (about 8 s) brings every phone within 30 ms of the others at the listening point, and a sixth phone in another room is named as not heard.",
    "Test (M-21) + inspection.",
    source="The owner, 10 Dec 2026 (D-87): \"im not a fan of the out of step thingy, maybe use the microphone to calibrate it or think about something\".",
    why="Apple TV's Wireless Audio Sync measures wireless speakers with the iPhone's microphone once (<a href=\"08-research.html#R-72\">R-72</a>); Google's speaker groups only offer a hand slider under Advanced, with typical delays of 0 to 40 ms for speakers and 0 to 80 ms for soundbars (<a href=\"08-research.html#R-73\">R-73</a>); Snapcast keeps clients in step by a continuous clock exchange plus a fixed latency per sound card (<a href=\"08-research.html#R-75\">R-75</a>). Two copies of one sound are heard as one up to a few tens of milliseconds and as an echo from about 40 to 50 ms (<a href=\"08-research.html#R-74\">R-74</a>), which is why REQ-GRP-05 asks for 30 ms. How well each phone reports a Bluetooth delay varies and is measured, not assumed (M-21).",
    reuse="The shared clock of REQ-GRP-05; the Jam's clock exchange (docs/13 section 5)."))
b.append(req("REQ-GRP-12", "A call or another app does not break the group", "SHOULD", "CARRIED",
    "A phone call or another app taking the sound on a guest shall make that phone leave the group quietly and rejoin by itself afterwards; on the host it shall pause the group and offer Resume.",
    ("MISSING", "(read) nothing exists; the Jam has the same rule (REQ-JAM-16)."),
    "Call a guest: it drops, the group continues; the call ends: the guest is back in time without anyone pressing anything. Call the host: the group pauses; Resume restarts all phones together.",
    "Demonstration on two real phones.",
    source="The owner's voice-call evening of 4 Dec 2026 (US-66); REQ-JAM-16."))
b.append(req("REQ-GRP-13", "The group's size", "SHOULD", "PROPOSAL",
    "A group shall support the host and at least seven guests; beyond what the link can carry, the host shall say \"The speaker is full\" instead of degrading the others.",
    ("UNKNOWN", "not measured; Nearby Connections' own limit on simultaneous connections is not stated in the pages read."),
    "Eight phones play for 10 minutes inside REQ-GRP-05's figures; a ninth is refused with the sentence.",
    "Test on eight phones (M-7), or on the largest number available, reported as such.",
    why="Eight is the advisor's number for \"a group of friends out\"."))
b.append(req("REQ-GRP-14", "Say what is needed, in words", "MUST", "CARRIED",
    "Before starting or joining, the app shall explain in words which permissions it needs (nearby devices; location on older Android) and that Bluetooth and Wi-Fi must be on, and shall open the right system page when a person agrees or has refused once; it shall say it does not use mobile data.",
    ("MISSING", "(read) the pattern exists for other permissions (S-92)."),
    "On Android 10 and 16 emulators or phones: with each permission refused, the screen shows the matching sentence and a button to the setting, never a dead end.",
    "Walk on profiles A and B.",
    source="S-92 (\"A permission is needed\") and the design rule that every failure has a sentence and a way out."))
b.append(req("REQ-GRP-15", "Phones without Google's services are not left out", "COULD", "PROPOSAL",
    "A group shall also be possible over a shared Wi-Fi network or one phone's hotspot with the same behaviour, found the way the app finds a server today, so that a phone without Google Play services can take part.",
    ("MISSING", "(read) nothing exists; the first transport (Nearby Connections) needs Google Play services."),
    "On a test phone without Play services, or with the Play-based transport disabled, a group works over a hotspot with the figures of REQ-GRP-05.",
    "Demonstration.",
    why="Encore is free and open for everyone; a feature that works only with one company's services should say so and have a way round (principle 8 of <code>docs/03</code>)."))
b.append(req("REQ-GRP-16", "A stereo pair", "COULD", "PROPOSAL",
    "When exactly two phones are in a group, the host may set one to play the left channel and the other the right.",
    ("MISSING", "(read) nothing exists."),
    "Two phones play the left and the right channel of a test song and nothing else.",
    "Demonstration.",
    why="A natural use of two phones; not asked for, so COULD."))
b.append(req("REQ-GRP-17", "A running group does not drain or kill the phone", "SHOULD", "PROPOSAL",
    "While a group runs, each phone shall keep it alive with a visible notification (as a download or a Jam does), shall survive the screen turning off, and a ten-minute group shall use no more than 4 % of the battery on the host beyond ordinary playback.",
    ("UNKNOWN", "not measured."),
    "Ten minutes with the screen off on two real phones; battery before and after; the group is still in step.",
    "Test (M-7).",
    why="The 4 % is the advisor's guess for a figure to be replaced by a measurement."))

b.append(h2("6. Measurements owed, and the decisions taken"))
b.append(table(["#", "Measurement or decision", "How", "Decides"], [
    ["M-6", "How tightly can three real phones be kept in step, with the guests' clock offset measured over the nearby link?", "Spike build on the owner's phone and a second real phone; a recording of all phones at once; 20 points in 4 minutes; with and without Bluetooth earbuds", "REQ-GRP-05, 11: the 30 ms and 50 ms"],
    ["M-7", "File transfer rate between two phones for a 4 MB song, over Bluetooth only and after Wi-Fi is used; whether the host keeps its Wi-Fi internet while the group is running; how many guests the link carries", "The same spike; a stopwatch and the phones' own network state", "REQ-GRP-06, 08, 13, 17; the strategy (star or cluster)"],
    ["M-21", "Does the automatic figure keep built-in speakers in step, and does the microphone check bring a phone with a Bluetooth speaker back within 30 ms in one run?", "Two real phones and one Bluetooth speaker; a recording at 20 points before and after one check; the same with the microphone refused", "REQ-GRP-11: keep the check, or change the number with the evidence"],
    ["M-8", "Where a received file ends up and whether the app can keep it private", "Inspect the receiving phone's storage after a transfer", "REQ-GRP-07: file payload, stream payload or the other transport"],
    ["A-1 (decided)", "The radio and message layer", "<strong>Decided by the advisor, 10 Dec 2026 (D-88, under D-86/D-87); the owner may overrule.</strong> One transport interface in front of the radios: Google\u2019s Nearby Connections first, a local-network transport second (for phones without Google\u2019s services, REQ-GRP-15); songs travel as a stream, never as a file, so nothing lands in the Downloads folder whatever M-8 finds (REQ-GRP-07).", "REQ-GRP-07, 15 and the build plan"],
    ["A-2 (decided)", "The shared clock and the start-time rule", "<strong>Decided by the advisor, 10 Dec 2026 (D-88, under D-86/D-87); the owner may overrule.</strong> The Jam\u2019s clock exchange and correction rule (REQ-JAM-15) is reused unchanged over the nearby link, with the host\u2019s phone as the clock; the rule is written once for every client. The exact message is in the technical design (td-grp).", "REQ-GRP-05, 10"],
]))
b.append(p("A spike is an experiment, not the feature. It is built on a branch, measured, thrown away or kept as the start of the feature, and its results are stored in <code>docs/evidence</code>. It is analysis, so it is allowed under the coding freeze (D-77) once the owner has approved this page's direction; until then the measurements are only specified."))

import holes
b.append(holes.GRP)
b.append(h2("7. State table"))
b.append(states([
    ("Not started", "G-2", "REQ-GRP-02, 03", "G-2"),
    ("Needs a permission", "one sentence per permission and a button to the setting", "REQ-GRP-14", "G-5"),
    ("Bluetooth or Wi-Fi is off", "\"Turn on Bluetooth\" / \"Turn on Wi-Fi\" with a button", "REQ-GRP-14", "G-6"),
    ("This phone cannot do it (no Play services, no radio)", "\"This phone cannot start or join a nearby speaker\" and, if the second transport exists, the hotspot way", "REQ-GRP-15", "G-7"),
    ("Looking for hosts", "G-4 top; \"No phone found yet. Is the host's screen open?\" after 20 s", "REQ-GRP-03", "G-4"),
    ("Waiting to be let in", "\"Waiting for Sara…\", Cancel", "REQ-GRP-04", "G-8"),
    ("Refused", "\"Sara did not let you in\", once", "REQ-GRP-04", "G-9"),
    ("Receiving the first song", "\"Getting the song from Sara… 60 %\"", "REQ-GRP-08", "G-10"),
    ("Playing in a group (host)", "G-3", "REQ-GRP-05, 09", "G-3"),
    ("Playing in a group (guest)", "the ordinary player with the line \"Nearby speaker · Sara · 4 phones\"; G-4 for the delay", "REQ-GRP-05, 11", "G-4"),
    ("A phone dropped", "\"Karim's phone is out of reach\" on the host; silence and \"Trying to rejoin…\" on the guest", "REQ-GRP-10", "G-11"),
    ("The group is full", "\"The speaker is full\" for the ninth", "REQ-GRP-13", "G-12"),
    ("The host's internet is lost while a streamed song is next", "\"Sara has no internet: the next song is not downloaded\"; the group plays what it has", "REQ-GRP-06, 08", "G-13"),
    ("Ended", "everyone returns to S-55 not started; \"The speaker ended. The songs were removed from this phone.\"", "REQ-GRP-07", "G-14"),
]))

b.append(h2("8. Test cases owed"))
b.append(tests([
    ("TC-GRP-01", "REQ-GRP-01", "Inspection of Home and the player; walk"),
    ("TC-GRP-02 to 04", "REQ-GRP-02 to 04", "Three real phones; a stranger, a friend and the host; screenshots of each state"),
    ("TC-GRP-05", "REQ-GRP-05, 11", "M-6: recorded playback on three phones with and without earbuds; the figures stored in <code>docs/evidence</code>"),
    ("TC-GRP-06", "REQ-GRP-06", "Airplane-mode walk"),
    ("TC-GRP-07", "REQ-GRP-07", "M-8 inspection of every storage location on a guest after end and after leave"),
    ("TC-GRP-08, 13", "REQ-GRP-08, 13", "M-7 timing runs; eight-phone run or the largest available, stated"),
    ("TC-GRP-09, 10, 12", "REQ-GRP-09, 10, 12", "Two-phone walks: control, drop and return, call on a guest and on the host"),
    ("TC-GRP-14", "REQ-GRP-14", "Walks on profiles A and B with each permission refused"),
    ("TC-GRP-15, 16, 17", "REQ-GRP-15, 16, 17", "Later or after M-7; battery runs on two real phones"),
]))

page("req-grp.html", "Nearby speaker (REQ-GRP)", "Nearby speaker",
     "Nearby speaker: phones merged into one speaker",
     "Phones that are near each other play one song as one speaker, without internet, with one phone choosing the music. A niche feature: it is not on the home page. Written from the owner's words of 9 Dec 2026 and from what Android offers, with the unknowns (how tight the sound can be kept, and where the files land) stated as measurements owed.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-55</code> (new), a row in <code>S-70</code>, a line in <code>S-30</code>. <strong>Feasibility is not proven:</strong> sources were read on 9 Dec 2026 (section 2) and three measurements are owed (section 6). Nothing may be built before the owner approves this page.",
     "".join(b))
print("grp written")
