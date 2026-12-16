"""td-grp.html: the technical design of the nearby speaker (REQ-GRP): one transport interface (Nearby Connections first, the local
network second, songs as stream payloads), the Jam's clock exchange reused over the link with the host as clock, the exact message
format, keeping in step by itself and the microphone checks, privacy, permissions and the measurements. python td_grp.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
AT = "app/test/"
JC = A + "data/jam/jam_clock.dart"
JM = A + "data/jam/jam_models.dart"
MF = "app/android/app/src/main/AndroidManifest.xml"
KT = "app/android/app/src/main/kotlin/app/encore/player/"

faults = []
faults.append('<div class="td-fault" id="f-rule">' + h3("F1 · The Jam’s correction rule, reused as it is, cannot reach 30 ms (" + rq("REQ-GRP-05") + ")") + p(
    "The rule the group reuses (decided, A-2, D-88) seeks above 250 ms, changes speed only above 40 ms and returns to normal speed below 15 ms (" + cite(JC, 255, "this.seekAboveMs = 250,", 257) +
    "). A phone that sits 35 ms off is therefore left alone, while REQ-GRP-05 asks for 30 ms for 95 % of a song. The rule takes these numbers as parameters, so the group keeps the exchange, the estimator and the rule unchanged and sets only the parameters the class already takes, for the nearby link: speed change above 20 ms, back to normal below 10 ms, seek above 250 ms. M-6 is the proof; if 20 ms makes phones hunt, M-6 says so and the number changes with the evidence.") + "</div>")
faults.append('<div class="td-fault" id="f-none">' + h3("F2 · Nothing of the nearby speaker exists, and the app holds none of its permissions") + p(
    "The app has no nearby transport (no package in " + cite("app/pubspec.yaml", 38, "just_audio: ^0.9.46") + "’s list), its Android side is two files (" + cite(KT + "MainActivity.kt") + ", " + cite(KT + "EncoreApplication.kt") +
    ") and its manifest asks for none of the permissions a group needs (" + cite(MF, 4, "android.permission.INTERNET", 16) + "). Every name below is proposed.") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. Decided (A-1, D-88): one transport interface, Nearby Connections first and the local network second, songs sent as a stream, never as a file. Decided (A-2, D-88): the Jam’s clock exchange and correction rule reused over the link, the host’s phone as the clock.")]
s1.append(covered_table([
    ("REQ-GRP-01", cite(A + "features/settings/settings_screens.dart", 35, "class SettingsScreen"), links(("c-entry", "2.2"))),
    ("REQ-GRP-02", na("nothing of the nearby speaker exists yet"), links(("c-link", "2.3"), ("c-find", "2.4"))),
    ("REQ-GRP-03", na("nothing of the nearby speaker exists yet"), links(("c-find", "2.4"))),
    ("REQ-GRP-04", na("nothing of the nearby speaker exists yet"), links(("c-find", "2.4"), ("q-join", "5.1"))),
    ("REQ-GRP-05", cite(JC, 255, "this.seekAboveMs = 250,"), links(("f-rule", "F1"), ("c-clock", "2.5"), ("i-grp", "4"))),
    ("REQ-GRP-06", na("nothing of the nearby speaker exists yet"), links(("c-link", "2.3"))),
    ("REQ-GRP-07", na("no transport exists; with stream payloads no file is ever written by the transport"), links(("c-songs", "2.6"), ("m-song", "6.2"))),
    ("REQ-GRP-08", na("no transport exists to send songs ahead"), links(("c-songs", "2.6"))),
    ("REQ-GRP-09", na("nothing of the nearby speaker exists yet"), links(("c-control", "2.8"))),
    ("REQ-GRP-10", na("nothing of the nearby speaker exists yet"), links(("c-control", "2.8"), ("m-guest", "6.1"))),
    ("REQ-GRP-11", na("no output delay is read and no microphone is used today"), links(("c-step", "2.7"), ("q-check", "5.2"))),
    ("REQ-GRP-12", cite("app/pubspec.yaml", 39, "audio_session: ^0.1.25"), links(("c-control", "2.8"))),
    ("REQ-GRP-13", na("not measured (M-7); no transport exists"), links(("c-link", "2.3"))),
    ("REQ-GRP-14", cite(MF, 16, "POST_NOTIFICATIONS"), links(("c-perm", "2.9"))),
    ("REQ-GRP-15", na("no local-network transport for a group exists"), links(("c-link", "2.3"))),
    ("REQ-GRP-16", na("no channel selection exists in the player"), links(("c-control", "2.8"))),
    ("REQ-GRP-17", cite(MF, 11, "FOREGROUND_SERVICE_MEDIA_PLAYBACK"), links(("c-perm", "2.9"))),
]))

s2 = [fig("dg-grp-components", "Diagram GR-1 · The nearby speaker", comp("tdgr1", "The nearby speaker", [
    ("Host phone", 10, 330, [("hl", "NearbyLink (proposed)", "one interface, two transports", "b b-dash"), ("hs", "GroupHost (proposed)", "the clock; the queue; admits", "b b-dash"),
                             ("hp", "player (just_audio)", "plays its own copy", "b b-acc")]),
    ("Guest phone", 380, 330, [("gl", "NearbyLink", "Nearby Connections or LAN", "b b-dash"), ("gc", "ClockEstimator + DriftController", "reused, parameters set", "b b-warn"),
                               ("gp", "player + private cache", "deleted at end, leave, start", "b b-dash")]),
    ("Only for the host", 750, 180, [("srv", "the Encore server", "songs not downloaded", "b")]),
], [("hl", "gl")], foot="the host alone asks its Encore server, for songs not downloaded; a guest needs no server and no internet · dashed: proposed · orange: reused code with new parameters"),
    "A star: the host is the clock and the source; guests need nothing but the link.")]
s2.append(anchor("c-entry", "2.2 Where it lives (" + rq("REQ-GRP-01") + ")"))
s2.append(p("One row “Nearby speaker” in " + cite(A + "features/settings/settings_screens.dart", 35, "class SettingsScreen") + " opens S-55; nothing on Home. While a group runs, " + cite(A + "features/player/mini_player.dart", 18, "class MiniPlayer") + " shows one line, “Speaker with 3 phones”, which opens S-55."))
s2.append(anchor("c-link", "2.3 One transport interface (" + rq("REQ-GRP-02") + ", 06, 13, 15)"))
s2.append(tbl(["Member of " + prop(A + "group/nearby_link.dart"), "What"], [
    ("<code>advertise(info)</code> · <code>stopAdvertising()</code>", "only while S-55 is open on the host"),
    ("<code>discover()</code> → stream of hosts", "the looking phone advertises nothing"),
    ("<code>connect(host)</code> · <code>accept(peer)</code> · <code>refuse(peer)</code>", "the transport link; admission is a message (2.4)"),
    ("<code>send(peer, frame)</code>", "small JSON frames, at most 4 KB"),
    ("<code>sendSong(peer, songId, Stream&lt;List&lt;int&gt;&gt;)</code>", "a <b>stream payload</b>, never a file payload (A-1)"),
    ("<code>frames</code> · <code>songs</code> · <code>peers</code>", "what arrives"),
]))
s2.append(ul([
    "<b>First transport:</b> " + prop(A + "group/nearby_connections_link.dart") + " over Google’s Nearby Connections in a star (one host, many guests) through a proposed plugin; it uses Bluetooth and Wi-Fi without mobile data, so guests need no internet (" + rq("REQ-GRP-06") + "). The host keeps its own internet for streamed songs; whether it keeps Wi-Fi while the link is up is measured (M-7).",
    "<b>Second transport</b> (" + rq("REQ-GRP-15") + "): " + prop(A + "group/lan_link.dart") + " over a shared Wi-Fi or a phone’s hotspot, found the way the ONB page finds a server (its UDP and mDNS discovery, a separate service name " + prop("_encore-speaker._tcp") + "), frames and songs over one TCP connection per guest. A phone without Google Play services uses it.",
    "<b>Size</b> (" + rq("REQ-GRP-13") + "): the host refuses a ninth phone with “The speaker is full”; the number the link carries is M-7’s measurement, and the refusal never degrades the phones already in.",
]))
s2.append(anchor("c-find", "2.4 Finding, the friend mark, letting in (" + rq("REQ-GRP-02") + ", 03, 04)"))
s2.append(ul([
    "The host advertises the session name (its profile name by default) and an 8-byte <b>friend tag</b> that changes every 10 minutes: HMAC-SHA-256 of the 10-minute period under the host’s " + prop("beacon_key") + ", a key each friend received with the friendship (a proposed column of the SOC page’s <code>friend_link</code>). A looking phone computes the tag of each of its friends for the current period and marks a match. A stranger sees a tag that changes and links to nobody.",
    "A connection opens into a <b>waiting room</b>: the only frames allowed are <code>grp.hello</code>, <code>grp.admit</code> and <code>grp.refuse</code>; nothing about the music (not even the song’s name) is sent before <code>grp.admit</code>. The host sees the name and picture and says yes; “Let my friends in without asking” admits a friend at once.",
    "No endpoint id, Bluetooth address or IP address is kept after the group ends (P3-34).",
]))
s2.append(anchor("c-clock", "2.5 The clock: the Jam’s, over the link (" + rq("REQ-GRP-05") + ")"))
s2.append(p("The host’s phone is the clock. Each guest runs the Jam’s estimator unchanged: a sample is <code>offset = hostMs + roundTrip / 2 − received</code> (" + cite(JC, 28, "int get offsetMs => serverMs + roundTripMs ~/ 2 - receivedMs;") +
            "), the last 5 samples are kept and 3 are needed before sound may start (" + cite(JC, 34, "ClockEstimator({this.window = 5, this.minSamples = 3});") + "), the median after dropping slow round trips; one sample every 300 ms until ready and every 10 s while playing (" + cite(JC, 80, "this.quickEvery = const Duration(milliseconds: 300),", 81) +
            "). The correction is the Jam’s rule with the parameters of F1. A song starts at <code>anchor.hostMs</code> = now + 600 ms (the JAM page’s lead); each guest computes its own local moment."))
s2.append(anchor("c-songs", "2.6 Songs over the link, never kept (" + rq("REQ-GRP-07") + ", " + rq("REQ-GRP-08") + ")"))
s2.append(ul([
    "The host reads the song’s bytes (its download, or the server’s stream for one not downloaded) and sends the encoded file as a stream payload with a <code>grp.song</code> frame first (id, size, type, SHA-256).",
    "A guest writes the stream only into " + prop("cacheDir/speaker/&lt;session&gt;/") + ": the app’s private cache, never the library tables, never the media store, never a folder the person can open, never offered to Share. It is deleted when the group ends, when the guest leaves, and at the next start of the app. Because the transport never makes a file (A-1), the card’s worry about the Downloads folder does not arise; M-8 inspects that nothing was written elsewhere.",
    "While a song plays the host sends the next two. A guest that lacks the next song when it is due: the group waits at most 5 s with “Waiting for Karim’s phone”, then starts without it; that guest joins at the right second when its copy arrives.",
]))
s2.append(anchor("c-step", "2.7 In step by itself, and the microphone checks (" + rq("REQ-GRP-11") + ")"))
s2.append(h3("Without anybody doing anything"))
s2.append(p("Each phone reads the delay its own output reports, through a proposed platform channel " + prop(KT + "OutputLatency.kt") + " (the candidate is the playing track’s presentation timestamps compared with the frames written; M-21 confirms it on real phones), when a song starts and whenever the output changes (an audio-device callback: earbuds connected, a cable, a car). The phone plays that much earlier. No delay setting is on the main page."))
s2.append(h3("Check with the microphone (one phone that sounds late)"))
s2.append(ul([
    "Offered on that phone’s page (guest) or its row’s menu (host). The microphone permission is asked only at this tap, after the sentence “The microphone listens for about 5 seconds to a short tone. Nothing is recorded or sent.”",
    "<b>Method:</b> the listening phone is the host (or the phone the person holds). The host’s built-in speaker plays a reference tone at a scheduled moment, then the late phone plays its own tone 1 s later by the shared clock. Each tone is a distinct 100 ms sweep; the listener finds each onset by cross-correlation in memory. Lateness = (onset of the late phone − its scheduled moment) − (onset of the reference − its scheduled moment). The listener’s own input delay is in both terms and cancels; M-21 proves that it does.",
    "The result (a number of milliseconds) is kept on that phone for that output (its type and product name, never a hardware address), said in words (“This speaker was 120 ms late; it is in step now.”), and used whenever that output is in use again.",
]))
s2.append(h3("Check every phone (a group)"))
s2.append(ul([
    "On the host’s page. The host picks the listening phone (its own by default) and the page says: “Hold it where people sit.”",
    "<b>Before the window</b> the host sends one <code>grp.tones</code> frame: the start moment, a 1,000 ms slot per phone, the order, and the tone of each. <b>During the window nothing crosses any link</b>: each phone plays its tone in its slot by the shared clock; the listener records into memory only. Five phones take about 8 s (a 2 s lead, five slots, 1 s to decide).",
    "<b>After the window</b> the listener measures each phone’s lateness against the median of all and sends each phone its correction in a <code>grp.tuned</code> frame. Sound travels about 3 ms per metre, so the phones are in step <b>where the listening phone is</b>. A phone whose tone was not found (peak too weak against the rest of the recording) is named in a sentence and keeps its automatic figure.",
]))
s2.append(h3("Privacy of both checks"))
s2.append(p("The recording is a buffer in memory, cleared as soon as the onsets are found; no audio file is written; nothing is sent to the internet or to the Encore server at any time, and nothing at all crosses the link while the microphone is open. A refusal of the permission changes nothing else. The hand nudge (−300 to +300 ms, 5 ms steps) is only under Advanced, for earbuds the microphone cannot hear."))
s2.append(anchor("c-control", "2.8 Control, drops, calls, stereo (" + rq("REQ-GRP-09") + ", 10, 12, 16)"))
s2.append(ul([
    "Only the host plays, pauses, skips, seeks and changes the queue; a guest mutes itself or leaves; a guest’s lock-screen pause pauses only that phone and says “Only Sara controls the speaker”. The host’s pause reaches every phone within 0.3 s.",
    "A guest that loses the link tries again for 60 s, takes three clock samples, and joins at the group’s second; a late joiner does the same.",
    "Audio focus through " + cite("app/pubspec.yaml", 39, "audio_session") + ": a call or another app on a guest makes it leave quietly and rejoin afterwards; on the host it pauses the group and offers Resume (the JAM page’s rule).",
    "Stereo pair (COULD): with exactly two phones the host sets left and right; the player gets a proposed channel processor on the Android side.",
]))
s2.append(anchor("c-perm", "2.9 Permissions and staying alive (" + rq("REQ-GRP-14") + ", " + rq("REQ-GRP-17") + ")"))
s2.append(tbl(["Permission (all proposed in the manifest)", "Android", "Asked when"], [
    ("BLUETOOTH_SCAN, BLUETOOTH_ADVERTISE, BLUETOOTH_CONNECT", "12 and later", "Start or Find, after the S-92 sentence"),
    ("NEARBY_WIFI_DEVICES", "13 and later", "the same"),
    ("ACCESS_FINE_LOCATION (and BLUETOOTH, BLUETOOTH_ADMIN)", "11 and earlier", "the same, with the sentence that location is not used"),
    ("RECORD_AUDIO", "all", "only at a microphone check"),
    ("FOREGROUND_SERVICE_CONNECTED_DEVICE", "14 and later", "a running group keeps a visible notification"),
]))
s2.append(p("Each refusal shows the S-92 sentence and a button to the right system page; the page says the speaker uses no mobile data. Battery: ten minutes with the screen off cost at most 4 % beyond playback on the host (M-7)."))

s3 = [anchor("d-grp", "3.1 Data"), tbl(["Where", "What", "Change"], [
    ("phone (drift)", prop("output_offset") + ": output type, product name, automatic ms, checked ms, hand ms, checked_at", "NEW, schema +1"),
    ("phone (cache)", prop("cacheDir/speaker/"), "deleted at end, leave, start"),
    ("encore.db", "<code>friend_link</code> + " + prop("beacon_key"), "a column on the SOC page’s table"),
]), p("Nothing of a group reaches the Encore server. No endpoint id, Bluetooth hardware address, phone or IP address is stored (P3-34). Rollback: the drift table is dropped; an older app has no speaker.")]
s4 = [anchor("i-grp", "4.1 The frames (version 1)"), p("JSON frames over the link, each with <code>\"v\": 1</code>; the clock frame and the anchor keep the Jam’s field shapes (" + cite(JM, 402, "case 'jam.clock':", 406) + ", " + cite(JM, 247, "final at = readInt(anchor?['serverMs']);", 248) + ") with <code>hostMs</code> in place of <code>serverMs</code>."),
      tbl(["Frame", "Direction", "Fields"], [
          ("<code>grp.hello</code>", "guest → host", "name, picture (64 px), friend proof"),
          ("<code>grp.admit</code> · <code>grp.refuse</code>", "host → guest", "refuse: reason (<code>declined</code> | <code>full</code>)"),
          ("<code>grp.clock</code>", "guest → host → guest", "<code>t0</code>; the answer adds <code>hostMs</code>"),
          ("<code>grp.state</code>", "host → all", "<code>rev</code>, <code>transportRev</code>, <code>songId</code>, <code>anchor {hostMs, posMs}</code>, <code>playing</code>, <code>next [songId, songId]</code>"),
          ("<code>grp.song</code>", "host → guest, then the stream", "<code>songId</code>, <code>size</code>, <code>type</code>, <code>sha256</code>"),
          ("<code>grp.have</code>", "guest → host", "<code>songId</code>, <code>ready</code>"),
          ("<code>grp.wait</code>", "host → all", "<code>waitingFor</code> (a name), <code>untilHostMs</code>"),
          ("<code>grp.tones</code>", "host → all, before the window", "<code>listener</code>, <code>startHostMs</code>, <code>slotMs</code> 1000, <code>order</code>, a tone per phone"),
          ("<code>grp.tuned</code>", "listener → each, after the window", "<code>correctionMs</code> or <code>notHeard</code>"),
          ("<code>grp.leave</code> · <code>grp.end</code>", "either", "—"),
      ]), h3("Outside calls"), p("None from a guest. The host asks its own Encore server for songs not downloaded.")]
q_join = seq2("tdgr2", "Joining a speaker", ["Guest", "NearbyLink", "Host"], [
    ("m", 0, 1, "discover (advertises nothing)"),
    ("m", 1, 0, "Sara's phone · friend mark if the tag matches", True),
    ("m", 0, 2, "connect; grp.hello"),
    ("alt", "the host says no"),
    ("m", 2, 0, "grp.refuse: told once, nothing else sent", True),
    ("else", "yes, or a friend with let in"),
    ("m", 2, 0, "grp.admit", True),
    ("m", 0, 2, "grp.clock × 3 (300 ms apart)"),
    ("m", 2, 0, "grp.state + grp.song (stream)", True),
    ("self", 0, "start at anchor, in step"),
    ("end",),
])
q_check = seq2("tdgr3", "Check every phone", ["Host", "Listener", "Phone 2", "Phone 3"], [
    ("m", 0, 1, "grp.tones (start, 1 s slots, order)"),
    ("m", 0, 2, "grp.tones"),
    ("m", 0, 3, "grp.tones"),
    ("note", 1, "window: microphone in memory; nothing on any link"),
    ("self", 2, "tone in slot 2"),
    ("self", 3, "tone in slot 3"),
    ("self", 1, "onsets by correlation; clear the buffer"),
    ("alt", "a tone not found"),
    ("m", 1, 0, "Phone 3 was not heard: it keeps its automatic figure", True),
    ("end",),
    ("m", 1, 2, "grp.tuned (correctionMs)"),
])
s5 = [anchor("q-join", "5.1 Joining"), fig("dg-grp-join", "Diagram GR-2 · Joining a speaker", q_join, "Nothing about the music reaches a phone before the host lets it in."),
      anchor("q-check", "5.2 Check every phone"), fig("dg-grp-check", "Diagram GR-3 · Check every phone", q_check, "The plan goes before the window and the results after it; nothing crosses a link while the microphone listens.")]
m_guest = sm("tdgr4", "A guest", 940, 210, {
    "look": (30, 70, 140, 50, "looking", "invisible", "b"),
    "wait": (220, 70, 150, 50, "waiting room", "no music data", "b b-info"),
    "sync": (420, 70, 140, 50, "syncing", "3 clock samples", "b b-info"),
    "play": (610, 70, 140, 50, "in the group", "in step", "b b-acc"),
    "lost": (800, 70, 120, 50, "link lost", "60 s retry", "b b-warn"),
}, [
    ("look", "r", "wait", "l", "connect", {"at": (195, 64)}),
    ("wait", "r", "sync", "l", "admitted", {"at": (395, 64)}),
    ("sync", "r", "play", "l", "ready", {"at": (585, 64)}),
    ("play", "r", "lost", "l", "drop", {"at": (775, 64)}),
    ("lost", "b", "sync", "b", "back within 60 s", {"via": [(860, 175), (490, 175)], "at": (675, 168), "dashed": True}),
])
m_song = sm("tdgr5", "A song on a guest", 940, 180, {
    "rx": (40, 60, 170, 50, "receiving", "private cache only", "b b-info"),
    "ok": (380, 60, 170, 50, "ready", "hash checked", "b b-acc"),
    "del": (720, 60, 170, 50, "deleted", "end, leave, next start", "b"),
}, [
    ("rx", "r", "ok", "l", "all bytes", {"at": (295, 54)}),
    ("ok", "r", "del", "l", "group over", {"at": (635, 54)}),
])
s6 = [anchor("m-guest", "6.1 A guest"), fig("dg-grp-sm-guest", "Diagram GR-4 · A guest", m_guest, "A dropped guest resynchronises and comes back at the group’s second."),
      anchor("m-song", "6.2 A song"), fig("dg-grp-sm-song", "Diagram GR-5 · A song on a guest", m_song, "A received song never leaves the private cache and is always deleted.")]
s7 = [tbl(["Question", "Answer"], [
    ("Who sees a host", "Phones nearby while S-55 is open on it; the friend tag changes every 10 minutes."),
    ("Who receives music", "Only admitted phones; refused phones receive nothing."),
    ("Songs on a guest", "Private cache, never kept, never shared (D-16)."),
    ("The microphone", "Asked at the tap only; memory only; no file; nothing sent while it listens; numbers only afterwards."),
    ("Privacy (P3-34)", "No endpoint id, hardware address, phone or IP address is stored; calibration is keyed by output type and product name on the phone."),
])]
s8 = [tbl(["Operation", "Budget", "Measured"], [("Phones in step", "≤ 30 ms for 95 %, never > 50 ms", "M-6"), ("Next song after a skip", "≤ 1 s", "M-7"), ("Check every phone, five phones", "about 8 s", "M-21"), ("Battery, ten minutes", "≤ 4 % beyond playback", "M-7")])]
s9 = [na("a browser cannot advertise or listen over Bluetooth or Nearby Connections, so a browser client takes no part in a nearby speaker")]
s10 = [anchor("t-grp", "10.1 Tests and measurements"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-GRP-05", rq("REQ-GRP-05"), "the rule with the nearby parameters settles a 35 ms offset", cite(AT + "data/jam/jam_clock_test.dart")),
    ("TC-GRP-04", rq("REQ-GRP-04"), "no music frame before grp.admit", prop(AT + "group/waiting_room_test.dart")),
    ("TC-GRP-07", rq("REQ-GRP-07"), "the cache is empty after end, leave and start", prop(AT + "group/speaker_cache_test.dart")),
    ("TC-GRP-11", rq("REQ-GRP-11"), "onset found in a synthetic recording; the input delay cancels", prop(AT + "group/tone_onset_test.dart")),
    ("M-6", rq("REQ-GRP-05"), "three real phones recorded at 20 points", "measurement"),
    ("M-7", rq("REQ-GRP-08") + ", 13, 17", "transfer rate, guests carried, battery, host Wi-Fi", "measurement"),
    ("M-8", rq("REQ-GRP-07"), "no audio file anywhere after a group", "inspection"),
    ("M-21", rq("REQ-GRP-11"), "see below", "measurement"),
])]
s10.append(h3("What M-21 must prove"))
s10.append(ul([
    "On two real phones with built-in speakers and no check, the automatic figure alone keeps them within REQ-GRP-05’s numbers.",
    "With a Bluetooth speaker on one phone, one Check with the microphone brings it from its measured lateness to within 30 ms; the listener’s input delay cancels (the same result with two different listening phones).",
    "The output-delay channel reports a plausible figure on each phone tried, and is re-read when the output changes.",
    "From a fresh install, the microphone permission is asked only at the tap; with it refused, the group plays on unchanged.",
    "During a check, the app’s private and shared storage gains no audio file, and the phone’s traffic counters for the app do not move while the microphone listens.",
    "Five phones in one room: one Check every phone run of about 8 s brings each within 30 ms of the others at the listening point; a sixth phone in another room is named as not heard.",
]))
s11 = [tbl(["#", "Slice", "Undo"], [("1", "Spike for M-6 and M-7 on two real phones", "a branch only"), ("2", "NearbyLink, Nearby Connections, waiting room, clock, songs", "the Settings row hidden"),
                                   ("3", "Output delay and the two checks (M-21)", "the hand nudge stays"), ("4", "The LAN transport", "Nearby Connections only"), ("5", "Stereo pair", "off")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [
    ("R1", "A Bluetooth round trip is long and lopsided, so the half-trip assumption is the clock’s error.", "M-6: the offset error against the recording, with the slow-trip filter on."),
    ("R2", "Nudging above 20 ms makes phones hunt.", "M-6: speed changes per minute; the number changes with the evidence."),
    ("R3", "Some phones report their output delay wrongly.", "M-21 per phone; the microphone check is the answer."),
    ("R4", "The link carries fewer than eight phones.", "M-7; the page says “The speaker is full” at the measured number."),
])]
disagreements = [disagreement_row("D-88 A-2", "the Jam’s correction rule reused unchanged", "the rule changes speed only above 40 ms (jam_clock.dart:256)", "REQ-GRP-05: at most 30 ms for 95 % of a song", "the baseline: the rule unchanged, its parameters set for the nearby link (F1), proven by M-6")]
decided = ["<b>The clock exchange, the estimator and the rule are the Jam’s unchanged</b>; only the parameters the class already takes are set for the nearby link (decided, A-2, D-88; F1).",
           "<b>Songs travel as stream payloads into the private cache</b>, never as files (decided, A-1, D-88).",
           "<b>The group check sends its plan before and its results after the window</b>; nothing crosses a link while the microphone listens.",
           "<b>The single-phone check measures against the host’s built-in speaker</b> so the listener’s input delay cancels.",
           "<b>The friend mark is a tag that changes every 10 minutes</b>, so a stranger cannot follow a host."]
plain = ("<p>This page is about the nearby speaker: phones in one room playing one song together, with no internet on the guests. The host’s phone is the clock and sends the songs over Bluetooth and Wi-Fi; guests never keep them. "
         "Phones keep in step by themselves using the delay their own speaker or earbuds report. When one still sounds late, a short microphone check fixes it; for a group, one phone listens while each phone beeps in turn. Nothing is recorded or sent.</p>")
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
E = {"01": ["c-entry"], "02": ["c-link", "c-find"], "03": ["c-find"], "04": ["c-find", "q-join"], "05": ["f-rule", "c-clock", "i-grp"], "06": ["c-link"], "07": ["c-songs", "m-song"], "08": ["c-songs"],
     "09": ["c-control"], "10": ["c-control", "m-guest"], "11": ["c-step", "q-check"], "12": ["c-control"], "13": ["c-link"], "14": ["c-perm"], "15": ["c-link"], "16": ["c-control"], "17": ["c-perm"]}
entries = {"REQ-GRP-" + k: v for k, v in E.items()}
rc = write_td_page(area="GRP", fname="td-grp.html", title="the nearby speaker", lead="One transport interface, the Jam’s clock over the link, the exact frames, keeping in step by itself and the microphone checks.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagreements, touched_exists=[])
sys.exit(rc)
