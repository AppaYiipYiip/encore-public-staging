"""td-dld.html: the technical design of downloads (REQ-DLD): one notice with a reason and none at a start, the songs that cannot be had,
plain words, an optional YouTube sign-in, downloads that go on with the app closed, right files that are replaced safely. python td_dld.py."""
import sys

from td_common import *  # noqa: F401,F403


def ol(items):
    return "<ol>" + "".join("<li>" + i + "</li>" for i in items) + "</ol>"

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"

faults = []
faults.append('<div class="td-fault" id="f-notices">' + h3("F1 · A notice per playlist at every start (" + rq("REQ-DLD-01") + ", " + rq("REQ-DLD-02") + ", WRONG on the owner’s word)") + p(
    "What the code says, read on 10 Dec 2026 (the cause is a <b>reading, not yet proven</b>; the proof test of slice 0 must fail on the code before any change, as the card asks):") + ol([
    "Each job that is over becomes a result, and a look’s results become ONE notice on one fixed id (" + cite(A + "domain/download_card.dart", 149, "const int kResultCardId = 7499;") + "): five playlists that end in one look are one notice, and a later result is added to it while it is on screen (" + cite(A + "features/downloads/download_card_presenter.dart", 14, "What is over is ONE result card") + ").",
    "A job is “over” for the presenter when it was <code>running</code> at the previous look and is not any more (" + cite(A + "domain/download_card.dart", 450, "List<CardResult> resultsBetween(") + ").",
    "A playlist with a song the server cannot get is <code>running</code> unless its line is <code>stuck</code> (" + cite(A + "features/downloads/download_card_jobs.dart", 138, "phase: line.complete", 144) + "), and its line is stuck only when it is “settled”. Before the server’s numbers have arrived, “settled” is the phone’s own count of queued rows (" +
    cite(A + "domain/download_line.dart", 293, "final settled = s == null", 294) + "), which the code itself says never reaches zero for a song the server has not got (" + cite(A + "domain/download_line.dart", 291, "PB-35") + ").",
    "So at a start: the first look with the server’s numbers missing says <code>running</code>; the server answers; the next look says <code>partly</code>; the presenter sees an end and posts one notice per playlist. The presenter is built by the app widget (" +
    cite(A + "app/app.dart", 65, "ref.watch(downloadCardProvider);") + "), so every start of the app’s code with a screen does this; the background job does not build it.",
]) + p("<b>Design:</b> three layers that are each right on their own (2.2): a job whose state is not known yet is not running; an end already told is not told again; and all the songs that cannot be had are one notice.") + "</div>")
faults.append('<div class="td-fault" id="f-background">' + h3("F2 · A download stops when the app is swiped away (" + rq("REQ-DLD-15") + ", PARTIAL)") + p(
    "The manager hands the system at most four files at a time (" + cite(A + "data/downloads/download_manager.dart", 45, "this.maxInFlight = 4") + ") and feeds the next one from the app’s own process; the only background entry point syncs and posts alerts, never the manager (" +
    cite(A + "app/background_sync.dart", 45, "Future<bool> runBackgroundSync({") + "). The four files in flight finish (the library runs them natively); the rest wait for the app. A file cut halfway restarts from zero: pausing is off (" +
    cite(A + "data/downloads/background_downloader_transport.dart", 116, "allowPause: false") + ").") + "</div>")

faults.append('<div class="td-fault" id="f-stall">' + h3("F3 · A download that stopped coming says nothing and has no Stop (" + rq("REQ-DLD-04") + "; walk F-18)") + p(
    "The walk (finding F-18 of 10 Dec 2026, in the walker’s findings file on the walk branch) left a playlist at “Downloading 4 of 23” for over five minutes with no cause anywhere and no Stop. <b>The causes, read.</b> "
    "The line under a playlist, with its cause and its Stop, is drawn only for a download in two stages, the server keeping songs first (" + cite(A + "features/downloads/download_status.dart", 161, "if (line == null || !line.twoStages || line.complete) {") +
    "); a playlist whose songs are all on the server already is a one-stage download, and its line is only a count (" + cite(A + "domain/download_line.dart", 335, "DownloadLine _legacy(DownloadFacts f) {") + "). The sheet shows its cause and Stop only for two stages too (" +
    cite(A + "features/common/download_button.dart", 332, "line!.twoStages && !line!.complete") + "). Neither kind has a state for a song that stopped arriving: “stuck” means songs failed and nothing more is on the way (" +
    cite(A + "domain/download_line.dart", 293, "final settled = s == null") + "), not a song in flight that never ends. On the rig the music server cut a converted song short of its declared length and the Encore server logged the cut body 14 times; "
    "whether the rig’s conversion or Encore’s pass-through is at fault is not settled by the walk (R5); the silence is a fault either way.") + "</div>")

faults.append('<div class="td-fault" id="f-names">' + h3("F4 · The songs that did not come are named nowhere, and a wait is shown only by the ring (" + rq("REQ-DLD-04") + ", " + rq("REQ-DLD-07") + "; walk F-25)") + p(
    "The walk (finding F-25 of 10-11 Dec 2026, on the rig, build 183) left Road trip at 22 of 23: the 23rd song could not come. The sheet said “Some songs could not be downloaded” and Your Library said “22 of 23 downloaded • some did not come”, but no screen named the song or said why; while the phone waited for Wi-Fi only the Library row, the sheet and the shade’s card said so, and the playlist page showed the ring alone. <b>The causes, read.</b>") + ol([
    "The names, the reasons and “and N more” are drawn in one place, the status widget, and only for a two-stage download (" + cite(A + "features/downloads/download_status.dart", 161, "if (line == null || !line.twoStages || line.complete) {") + "; “and N more” is at " + cite(A + "features/downloads/download_status.dart", 235, "Text('and ${line.failed - namedFailures} more',") + ").",
    "A download whose songs are all on the server already is a one-stage download; its line is built by " + cite(A + "domain/download_line.dart", 335, "DownloadLine _legacy(DownloadFacts f) {") + ", which carries a count and the fixed words “some did not come” (" + cite(A + "domain/download_line.dart", 351, "'$done of $total downloaded • some did not come'") + ") and no list of songs, so nothing could be named even if the widget drew it.",
    "The sheet’s heading for the same state is a fixed phrase for the stage (" + cite(A + "features/common/download_button.dart", 338, "PinPhase.attention => 'Some songs could not be downloaded'") + "), with no song and no reason.",
    "The playlist page draws the ring only: the line under a playlist is drawn from the same two-stage test as the names, so “waiting for Wi-Fi” reaches the Library row, the sheet and the shade, not the page.",
]) + p("<b>Design:</b> the line of a one-stage download carries the songs that did not come, each with its reason (the server’s when it has one, the phone’s otherwise: “the music server had no file for this song”), through the same fields the two-stage line has; the status widget draws names, reasons and “and N more” for every line with a failed song, on the Library row and on the playlist page, and shows the one waiting cause under the playlist’s line (2.4). The phone’s own words come from the words file of 2.4. Tests: TC-DLD-04 and TC-DLD-07 (section 10). Rollout: slice 5, with F3; nothing is stored, so the previous build can simply be put back.") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>.")]
s1.append(covered_table([
    ("REQ-DLD-01", cite(A + "domain/download_card.dart", 149, "const int kResultCardId = 7499;"), links(("f-notices", "F1"), ("c-notice", "2.2"), ("q-start", "5.1"), ("m-notice", "6.1"))),
    ("REQ-DLD-02", cite(A + "domain/download_line.dart", 293, "final settled = s == null"), links(("f-notices", "F1"), ("c-notice", "2.2"), ("d-dld", "3"), ("q-start", "5.1"), ("t-dld", "10"))),
    ("REQ-DLD-03", cite(S + "missing.py", 32, 'REASONS = ("not_found", "removed", "age_restricted")'), links(("c-list", "2.3"), ("i-dld", "4"))),
    ("REQ-DLD-04", cite(S + "sources/youtube/stream.py", 58, "MESSAGES = {") + "; " + cite(A + "features/downloads/download_status.dart", 161, "!line.twoStages"), links(("f-stall", "F3"), ("c-words", "2.4"), ("t-dld", "10"))),
    ("REQ-DLD-05", cite(S + "sources/youtube/lean.py", 299, "def _extractor(self, cookiefile"), links(("c-signin", "2.5"), ("d-dld", "3"), ("i-dld", "4"))),
    ("REQ-DLD-13", cite(A + "features/settings/settings_controller.dart", 114, "final bool alertsImports;") + " (the switches that exist; none for this notice)", links(("c-notice", "2.2"), ("m-notice", "6.1"))),
    ("REQ-DLD-15", cite(A + "data/downloads/download_manager.dart", 45, "this.maxInFlight = 4"), links(("f-background", "F2"), ("c-bg", "2.6"), ("q-bg", "5.2"))),
    ("REQ-DLD-16", cite(A + "data/downloads/download_manager.dart", 802, "_transport.rename(absolute, finalPath)") + ", " + cite(A + "data/sync/fingerprint.dart", 156, "download it again"), links(("c-files", "2.7"), ("m-file", "6.2"))),
    ("REQ-DLD-07", cite(A + "domain/download_line.dart", 335, "DownloadLine _legacy(DownloadFacts f) {") + "; " + cite(A + "features/downloads/download_status.dart", 235, "Text('and ${line.failed - namedFailures} more',"), links(("f-stall", "F3"), ("f-names", "F4"), ("t-dld", "10"))),
    ("REQ-DLD-08", cite(A + "domain/download_card.dart", 148, "const int kRunningCardId = 7410;"), links(("c-notice", "2.2"))),
    ("REQ-DLD-06", cite(S + "missing.py", 14, "the only retry"), links(("c-list", "2.3"))),
    ("REQ-DLD-17", cite(A + "data/downloads/background_downloader_transport.dart", 116, "allowPause: false"), links(("c-sync", "2.8"), ("o-dld", "11.1"))),
    ("REQ-DLD-18", cite(A + "data/downloads/download_planner.dart", 59, "Downloaded copy is stale"), links(("c-sync", "2.8"), ("m-file", "6.2"))),
    ("REQ-DLD-19", cite(A + "data/repos/downloads_repository.dart", 11, "enum PinTargetType"), links(("c-sync", "2.8"), ("q-bg", "5.2"))),
]))

s2 = [fig("dg-dld-components", "Diagram D-1 · Downloads", comp("tdd1", "Downloads", [
    ("The phone", 10, 350, [("mgr", "download_manager.dart", "plans, 4 in flight, verifies, renames", "b b-warn"), ("jobs", "download_card_jobs + download_line", "a job's phase", "b b-bad"),
                            ("pres", "DownloadCardPresenter", "running card; result per job", "b b-bad"), ("told", "told ledger (proposed)", "the last end told", "b b-dash"),
                            ("list", "Downloaded: Could not download (proposed)", "by reason, with playlists", "b b-dash")]),
    ("The Encore server", 400, 300, [("keep", "routes/keep.py", "progress per group", "b b-acc"), ("miss", "missing.py", "3 reasons, 7 days", "b b-acc"),
                                     ("yt", "sources/youtube", "extractor; cookies hook", "b b-acc"), ("signin", "YouTube sign-in (INS-21)", "off by default", "b b-dash")]),
    ("Outside", 740, 190, [("youtube", "YouTube", "audio", "b"), ("android", "Android", "WorkManager, the downloader", "b")]),
], [("jobs", "pres"), ("pres", "told", {"dashed": True}), ("mgr", "keep"), ("keep", "miss"), ("yt", "youtube"), ("signin", "yt", {"dashed": True}), ("list", "miss", {"dashed": True})],
    foot="dashed: proposed · red: where the repeated notices come from · the manager hands its files to Android’s downloader"),
    "The phone plans downloads and shows one card; the server keeps what it could not get and why. The repeated notices come from how a job’s phase is read at a start.")]
s2.append(anchor("c-notice", "2.2 One notice, never at a start, and a switch (" + rq("REQ-DLD-01") + ", " + rq("REQ-DLD-02") + ", " + rq("REQ-DLD-13") + ")"))
s2.append(ol([
    "<b>Not known is not running.</b> A job gets " + prop("CardPhase.unknown") + " while the server’s numbers have not arrived since this start and the phone’s own count cannot tell (the case of " + cite(A + "domain/download_line.dart", 293, "final settled = s == null") +
    "). " + cite(A + "domain/download_card.dart", 450, "resultsBetween(") + " counts an end only from <code>running</code>, so <code>unknown → partly</code> is no end. This is the root fix.",
    "<b>An end is told once.</b> " + prop("download_told") + " (phone, section 3) keeps per job key the signature of the last end told (the phase and the sorted ids of the songs that did not come). A result whose signature equals the stored one is not posted, whatever made the presenter think it ended. This is the second layer, and it stays right after the first.",
    "<b>One notice for all songs that cannot be had.</b> The part of a result about songs that did not come leaves the per-job card and goes to one notice on " + prop("kUnavailableCardId") + " (beside " + cite(A + "domain/download_card.dart", 148, "kRunningCardId = 7410") +
    "): “3 songs in 2 playlists could not be downloaded: 2 need an age check, 1 is gone.” It opens Downloaded at “Could not download”. A job that ended with every song keeps its own short card, as built.",
    "<b>A switch.</b> Settings › Downloads & storage gets " + prop("unavailableNotice") + ": <code>firstOnly</code> (the default: the first such notice is posted, then the setting reads Off), <code>on</code>, <code>off</code>. It is not a notification category (D-48 d untouched). With it off the list still shows the songs.",
]))
s2.append(anchor("c-list", "2.3 The songs that cannot be had, listed and left alone (" + rq("REQ-DLD-03") + ")"))
s2.append(p("The server already keeps each song’s reason for seven days (" + cite(S + "missing.py", 32, "REASONS") + ") and answers it for songs a phone holds no ref for (" + cite(S + "routes/refs.py", 1, "") + ", <code>POST refs/unavailable</code>). "
            "The phone stores the reason on the download row (" + prop("Downloads.missingReason") + ", " + prop("Downloads.missingUntil") + "), and Downloaded gets a group “Could not download” with three sub-lists (needs an age check, gone, not found), each song with the playlists it is in. "
            "The phone never asks the server about these songs on its own until <code>missingUntil</code> has passed and a person taps or presses Retry (" + rq("REQ-DLD-06") + "); the progress poll asks only for groups that still have something waiting."))
s2.append(anchor("c-words", "2.4 The words (" + rq("REQ-DLD-04") + ")"))
s2.append(tbl(["Reason (server)", "Sentence on the phone", "What can be done"], [
    ("<code>age_restricted</code>", "“YouTube asks for an age check for this song, and this server has no YouTube sign-in.”", "“Ask the Host.” (Retry is offered once the Host switched the sign-in on)"),
    ("<code>removed</code>", "“The upload this song came from is gone, and no other copy was found.”", "Nothing now; Retry after a week (the server tries again then)"),
    ("<code>not_found</code>", "“Nothing on YouTube matched this song well enough.”", "Retry after a week, or ask the Host to add the file"),
]))
s2.append(p("The server keeps its own sentences for a tap (" + cite(S + "sources/youtube/stream.py", 58, "MESSAGES = {") + "); these three are the list’s and live in the phone’s one words file (" + cite(A + "domain/download_stop_words.dart", 1, "") + "). A copy review signs them off."))
s2.append(p("<b>A download that stopped coming</b> (F3): one line for both kinds of download. The status under a playlist and the sheet draw every line that is not complete, not only two-stage ones; a one-stage line gets the same states as a two-stage one. "
            "A new state, " + prop("stalled") + ": a song is in flight and no byte has arrived for 60 s (the downloader’s own progress, kept as " + prop("DownloadFacts.stalledSince") + "). It says “Waiting: a song stopped halfway. Encore tries again.” or the downloader’s own cause when it has one (“There is no room on this phone.”), "
            "and it has <b>Stop</b>, which keeps what is on the phone (PB-44 of docs/33: Stop is the phone copy only). A cut song is tried again; a song cut three times in a row is listed under “Could not download” with “Your server stopped sending this song halfway.” (2.3)."))
s2.append(anchor("c-signin", "2.5 An optional YouTube sign-in (" + rq("REQ-DLD-05") + ")"))
s2.append(p("How the sign-in is made is owned by " + rq("REQ-INS-21") + " (decision A-3 closed by D-84). This page fixes only what the server does with it: it is kept only on the server, in " + prop("secrets/youtube-signin") +
            " under the data folder (mode 600), <b>never in a backup</b> (the backup skips <code>secrets/</code>), so switching it off deletes the file and nothing of it remains; the extractor takes it through its existing hook (" + cite(S + "sources/youtube/lean.py", 299, "def _extractor(self, cookiefile") +
            "). Switching it on clears only the <code>age_restricted</code> memories (one UPDATE on " + cite(S + "migrations/0013_ref_missing.sql", 8, "missing_reason") + "), so the next tap or download tries them; there is no background retry (" + rq("REQ-SRV-06") + "). The Host’s page shows the risk in words before any field."))
s2.append(anchor("c-bg", "2.6 A download goes on with the app closed (" + rq("REQ-DLD-15") + ")"))
s2.append(ul([
    "The manager hands Android’s downloader the <b>whole plan</b> at once instead of four at a time, and the downloader’s own native holding queue keeps four in flight (" + prop("Config.holdingQueue") + " of the downloader library, to be confirmed on the version the app pins: R1). The files then arrive with the app swiped away; the app’s process is needed only to record each finished file, which the downloader hands back at the next start (" +
    cite(A + "data/downloads/background_downloader_transport.dart", 81, "resumeFromBackground()") + ").",
    "Each task’s address is already a signed address of the song made by the server, not a login (" + cite(A + "features/downloads/download_providers.dart", 321, "The server's signed address of the song") + "), valid 6 hours (" + cite(S + "auth.py", 382, "STREAM_URL_TTL_S = 6 * 3600") + "). A task that waits longer gets a 401; the next start re-plans it with a fresh address. Nothing lasting is stored in the downloader’s own database.",
    "When Android stops the work, the next start counts what did not arrive and says it once: “Android stopped the downloads while Encore was closed. 12 songs are left; they continue now.”",
]))
s2.append(anchor("c-files", "2.7 The right file, replaced safely (" + rq("REQ-DLD-16") + ")"))
s2.append(tbl(["Part of the card", "As built (read)", "Design"], [
    ("a temporary file, checked, renamed", cite(A + "data/downloads/download_manager.dart", 802, "_transport.rename(absolute, finalPath)") + "; the check " + cite(A + "data/downloads/download_verify.dart", 1, "Is a finished download really the audio") , "kept"),
    ("a killed download resumes", "restarts: " + cite(A + "data/downloads/background_downloader_transport.dart", 116, "allowPause: false"), "<code>allowPause: true</code>; at original quality the stream route answers ranges (" + cite(S + "routes/media.py", 77, "with Range") + "); at a lower quality the file is a transcode made as it is sent (" + cite(A + "features/downloads/download_providers.dart", 324, "return withQuality(") + "), which cannot resume: R4. A resumed file is checked like any other"),
    ("a fixed song is replaced on Wi-Fi", cite(A + "data/sync/fingerprint.dart", 156, "download it again") + " (the sound changed)", "the new copy is downloaded under a temporary name and renamed over the old one only after the check, so the song is never unplayable"),
    ("the format fits the phone and the quality", "the server makes the file at the quality the task carries", "kept; " + rq("REQ-DLD-09") + " owns the quality"),
]))

s3 = [anchor("d-dld", "3.1 Tables"), tbl(["Store", "Table", "Columns", "Change"], [
    ("phone", prop("download_told"), "jobKey TEXT PK; signature TEXT; toldAtMs INT", "NEW (drift step)"),
    ("phone", "<code>Downloads</code> (" + cite(A + "data/db/tables.dart", 256, "class Downloads extends Table") + ")", "+ " + prop("missingReason TEXT NULL") + ", " + prop("missingUntilMs INT NULL"), "drift step"),
    ("phone settings", prop("unavailableNotice"), "firstOnly | on | off", "new key"),
    ("server disk", prop("secrets/youtube-signin"), "the sign-in, mode 600, not in backups", "NEW file"),
]), h3("3.2 Steps"), tbl(["Step", "What", "Rollback", "An older app"], [
    ("M1 · phone", "<code>download_told</code> and the two columns (one drift step, v13 or the next free)", "the previous build ignores them", "—"),
    ("M2 · server", "the backup skips <code>secrets/</code>; nothing in the database", "the image back", "—"),
]), p("Nothing here stores a phone’s or a visitor’s address (P3-34).")]

s4 = [anchor("i-dld", "4.1 Routes"), tbl(["Route", "Request → answer", "Errors", "Who", "Repeat safe"], [
    ("<code>POST refs/unavailable</code> (" + cite(S + "routes/refs.py", 1, "") + ")", "song keys → the ones remembered, with <code>reason</code> and <code>until</code>", "401", "a signed-in person", "yes"),
    ("<code>POST keep/progress</code>", "groups → their counts", "401", "a signed-in person", "yes"),
    (prop("PUT|DELETE admin/youtube-signin"), "the sign-in (form of " + rq("REQ-INS-21") + ") → <code>{on, cleared}</code> (age-restricted memories cleared)", "400: “That sign-in could not be read.”", "the Host", "yes"),
    ("<code>GET /encore/stream/{ref}</code> (" + cite(S + "routes/media.py", 76, "def stream(") + ")", "the signed address → the audio, Range at original quality", "401 when the signature expired (6 h): the phone re-plans", "the address’s holder", "yes"),
]), h3("4.2 Live channel"), p("None new."), h3("4.3 Outside calls"), p("YouTube, from the server only, with the sign-in when it is on.")]

q_start = seq2("tdd2", "Opening the app with five playlists that each miss a song", ["Android", "App (jobs)", "Presenter", "told ledger"], [
    ("m", 0, 1, "start (screen, or the media service)"),
    ("self", 1, "server numbers not here yet: phase unknown"),
    ("m", 1, 2, "look 1: five unknown jobs"),
    ("self", 2, "no end: nothing was running"),
    ("m", 1, 2, "look 2: server answered, five partly", True),
    ("self", 2, "unknown → partly is no end"),
    ("alt", "a download really ran and ended"),
    ("m", 2, 3, "signature told before?"),
    ("m", 3, 2, "no: post ONE notice for all, then store", True),
    ("end",),
])
q_bg = seq2("tdd3", "A long download with the app swiped away", ["Person", "App", "Android downloader", "Encore server"], [
    ("m", 0, 1, "Download 40 songs"),
    ("m", 1, 2, "enqueue 40 tasks (holding queue: 4 at a time)"),
    ("m", 0, 1, "swipes the app away", True),
    ("m", 2, 3, "GET /encore/stream/{ref} signed, 6 h (4 at a time)"),
    ("m", 3, 2, "the audio (Range at original quality)", True),
    ("alt", "Android stops the work"),
    ("self", 2, "tasks left waiting"),
    ("m", 1, 0, "next start: one sentence, the rest continue", True),
    ("end",),
    ("m", 1, 2, "next start: resumeFromBackground, record files"),
])
s5 = [anchor("q-start", "5.1 A start posts nothing about the past"), fig("dg-dld-start", "Diagram D-2 · Opening the app with five playlists that each miss a song", q_start, "A job whose state is not known yet cannot end; a real end is told once, in one notice for all."),
      anchor("q-bg", "5.2 A download with the app closed"), fig("dg-dld-bg", "Diagram D-3 · A long download with the app swiped away", q_bg, "Android’s downloader holds the whole plan and keeps four in flight; the app records the files when it next starts.")]

m_notice = sm("tdd4", "The notice about songs that cannot be had", 940, 200, {
    "first": (40, 70, 190, 50, "firstOnly (default)", "", "b b-info"),
    "off": (380, 70, 170, 50, "off", "list only", "b"),
    "on": (720, 70, 170, 50, "on", "one notice per new end", "b b-acc"),
}, [
    ("first", "r", "off", "l", "the first notice posted", {"at": (305, 64)}),
    ("off", "r", "on", "l", "the person switches it on", {"at": (635, 64)}),
    ("on", "b", "off", "b", "the person switches it off", {"via": [(805, 160), (465, 160)], "at": (635, 154), "dashed": True}),
])
m_file = sm("tdd5", "A downloaded song", 940, 200, {
    "none": (20, 70, 130, 50, "not on phone", "", "b"),
    "tmp": (220, 70, 160, 50, "downloading", "temporary name", "b b-info"),
    "ok": (460, 70, 160, 50, "on the phone", "checked, renamed", "b b-acc"),
    "new": (720, 70, 190, 50, "new copy coming", "old one still plays", "b b-info"),
}, [
    ("none", "r", "tmp", "l", "planned", {"at": (185, 64)}),
    ("tmp", "r", "ok", "l", "the check passes", {"at": (420, 64)}),
    ("ok", "r", "new", "l", "the sound changed", {"at": (670, 64)}),
    ("new", "b", "ok", "b", "check passes: rename over the old", {"via": [(815, 165), (540, 165)], "at": (677, 158)}),
    ("tmp", "b", "none", "b", "the check fails", {"via": [(300, 165), (85, 165)], "at": (192, 158), "dashed": True}),
])
s6 = [anchor("m-notice", "6.1 The notice’s switch"), fig("dg-dld-sm-notice", "Diagram D-4 · The notice about songs that cannot be had", m_notice, "After the first notice the default reads Off; the person can turn it on or off at any time."),
      anchor("m-file", "6.2 A downloaded song"), fig("dg-dld-sm-file", "Diagram D-5 · A downloaded song", m_file, "A copy is replaced only by a checked copy; the song is never unplayable in between.")]

s7 = [tbl(["Question", "Answer"], [
    ("The YouTube sign-in", "Kept only on the server, mode 600, never in a backup or a log; the Host alone sets it; switching it off deletes the file."),
    ("Signed addresses", "Signed by the server for one song and 6 hours (" + cite(S + "auth.py", 382, "STREAM_URL_TTL_S") + "); a leaked address opens one song for hours, not the account."),
    ("Privacy (P3-34)", "No phone, visitor or public address, prefix or hash is stored; the told ledger holds job keys and song ids on the phone only."),
])]

s8 = [tbl(["Operation", "Budget", "Where the time goes", "Measured"], [
    ("A start", "no extra work: the told ledger is one small table read once", "—", "—"),
    ("Enqueueing 2,000 tasks", "J · under 5 s, with the card", "the downloader’s database", "to measure (R1)"),
])]

s9 = [ul(["A browser downloads nothing for offline use (" + rq("REQ-CLT-01") + "); the words of 2.4 and the Host’s sign-in page are the same in the admin site."])]

s10 = [anchor("t-dld", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-DLD-01", rq("REQ-DLD-01"), "five playlists, one notice for all", prop("app/test/features/download_notice_group_test.dart")),
    ("TC-DLD-02", rq("REQ-DLD-02"), "ten cold starts post nothing after the first; <b>fails on the code before the change</b>", prop("app/test/features/download_card_cold_start_test.dart")),
    ("TC-DLD-03", rq("REQ-DLD-03"), "three sub-lists; no request for those songs in 10 minutes", prop("app/test/features/could_not_download_test.dart")),
    ("TC-DLD-04", rq("REQ-DLD-04"), "a one-stage download whose song stalls for 60 s shows the stalled line and Stop; Stop keeps what is on the phone; a walk of F-18 again", prop("app/test/features/download_stalled_line_test.dart")),
    ("TC-DLD-07", rq("REQ-DLD-07"), "a one-stage download with one song that cannot come: the Library row and the playlist page name the song with a reason, and “and N more” counts the rest; while the phone waits for Wi-Fi the playlist page says so; a walk of F-25 again", prop("app/test/features/download_names_one_stage_test.dart")),
    ("TC-DLD-05", rq("REQ-DLD-05"), "off as today; on clears age memories only; off deletes the file, absent from a backup", prop(T + "test_youtube_signin.py")),
    ("TC-DLD-13", rq("REQ-DLD-13"), "the three settings", prop("app/test/features/download_notice_switch_test.dart")),
    ("TC-DLD-15", rq("REQ-DLD-15"), "a walk on the old and the new emulator and one phone", "walk"),
    ("TC-DLD-16", rq("REQ-DLD-16"), "a resumed file; a replaced file never missing", cite("app/test/data/downloads/download_manager_test.dart")),
])]

s11 = [anchor("o-dld", "11.1 Slices"), tbl(["#", "Slice", "Undo"], [
    ("0", "The cold-start proof test, shown failing", "—"),
    ("1", "Unknown is not running; the told ledger; one notice; the switch", "the previous build"),
    ("2", "Could not download, with the words", "the previous build"),
    ("3", "The whole plan to Android’s queue; resume; safe replace", "the previous build"),
    ("4", "The YouTube sign-in’s server side (with INS-21)", "switch off"),
    ("5", "One line for both kinds of download: the stalled state and Stop (F3), and the named songs, their reasons and the waiting cause on the page (F4)", "the previous build"),
])]

s12 = [anchor("r-dld", "12.1 Risks"), tbl(["#", "Risk", "What would prove it"], [
    ("R1", "The downloader version the app pins may lack a native holding queue.", "Read its changelog and source at build time; otherwise the manager keeps four and a WorkManager job feeds the rest every 15 minutes."),
    ("R2", "The reading of F1 may not be the only cause.", "The proof test fails before; the told ledger stops a repeat whatever the cause."),
    ("R3", "A spare YouTube account can be closed by YouTube.", "Said in words on the Host’s page (the card)."),
    ("R4", "A download at a lower quality is a transcode made as it is sent, so a cut one restarts from zero.", "Kill one at 50 % at each quality; if it matters, the server writes the transcode to a cached file first and serves ranges from it."),
    ("R5", "The rig’s stalled song may come from Encore’s pass-through of a converted song, not the music server alone.", "Download the same song through the gateway with and without conversion and compare the bytes with the declared length (the walk’s log lines are the start)."),
])]

disagree = []

decided = [
    "<b>The root cause of repeated notices is fixed where a job’s phase is read</b> (unknown is not running); the told ledger is a second layer; one notice for all is the shape.",
    "<b>The switch defaults to “first only”</b>, as the card says, stored as three values.",
    "<b>The sign-in file is never in a backup</b>, so switching it off really removes it.",
    "<b>Android’s downloader holds the whole plan</b>; each address is the server’s signed song address (6 hours), re-planned when it expires.",
]

plain = ("<p>This page is about downloads. The app shows one notice per playlist every time it starts, because at a start it cannot yet tell a finished playlist from a running one, then sees it “finish”. "
         "The design fixes that reading, remembers what it already told, and puts every song that could not be downloaded in one notice and one list with a reason in plain words. "
         "It also lets downloads continue with the app closed, resume a half-done file, replace a fixed song without a gap, and lets the Host add a YouTube sign-in for age-checked songs (off by default).</p>")

s2.append(anchor("c-sync", "2.8 The lists kept in step, and a download that resumes (" + rq("REQ-DLD-17") + ", 18, 19)"))
s2.append(ul([
    "<b>A killed download keeps every finished song</b>: a finished song is never fetched again, and continuing inside one file is Later (the advisor, 22 Dec 2026). Today the downloader is not allowed to pause (" + cite(A + "data/downloads/background_downloader_transport.dart", 116, "allowPause: false") + ") and a first download is retried from scratch (" + cite(A + "data/downloads/download_manager.dart", 717, "a first download is retried from scratch") + ").",
    "<b>An out-of-date copy is refreshed on Wi-Fi</b> and the old one stays playable until the new one is ready (" + cite(A + "data/downloads/download_planner.dart", 59, "Downloaded copy is stale") + "; " + cite(A + "data/downloads/download_manager.dart", 585, "requiresWifi: policy.wifiOnly || upgrade") + ").",
    "<b>Liked Songs and a pinned playlist stay in step</b> with the server: their members are read from the synced tables (" + cite(A + "data/repos/downloads_repository.dart", 167, "static String _membersSql") + "), a liked pin gains songs by itself (" + cite(A + "data/repos/downloads_repository.dart", 245, "PinTargetType.liked => true") + "), and a finished sync reconciles the queue (" + cite(A + "features/downloads/download_providers.dart", 360, "manager.requestReconcile()") + ").",
]))
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-DLD-01": ["f-notices", "c-notice", "q-start", "m-notice"], "REQ-DLD-02": ["f-notices", "c-notice", "d-dld", "q-start", "t-dld"],
           "REQ-DLD-03": ["c-list", "i-dld"], "REQ-DLD-04": ["f-stall", "f-names", "c-words", "t-dld"], "REQ-DLD-07": ["f-stall", "f-names", "t-dld"], "REQ-DLD-05": ["c-signin", "d-dld", "i-dld"], "REQ-DLD-13": ["c-notice", "m-notice"],
           "REQ-DLD-15": ["f-background", "c-bg", "q-bg"], "REQ-DLD-16": ["c-files", "m-file"], "REQ-DLD-08": ["c-notice"], "REQ-DLD-06": ["c-list"],
           "REQ-DLD-17": ["c-sync", "o-dld"], "REQ-DLD-18": ["c-sync", "m-file"], "REQ-DLD-19": ["c-sync", "q-bg"]}
rc = write_td_page(area="DLD", fname="td-dld.html", title="downloads", lead="One notice and none at a start, the songs that cannot be had with their reason, downloads that go on with the app closed, and files replaced safely.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree,
                   touched_exists=["REQ-DLD-08", "REQ-DLD-06"])
sys.exit(rc)
