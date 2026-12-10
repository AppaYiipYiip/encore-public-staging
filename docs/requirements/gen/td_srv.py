"""td-srv.html: the technical design of the server's shared rules (REQ-SRV): one key per phone, the request id, a filing rule that can be
undone, the news kinds a friend or a Jam invitation needs, profile visibility and pictures, waking a closed app, and the channel between servers.
python td_srv.py (from gen/); exit 1 on a lint hole."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
D13 = "docs/13-devices-jam-and-friends-across-servers.md"
D17 = "docs/17-api-and-sync-contract.md"
D21 = "docs/21-security-privacy-and-roles.md"
D23 = "docs/23-downloads-formats-lyrics-notifications.md"

# ------------------------------------------------------------------------------------------------ known faults
faults = []
faults.append('<div class="td-fault" id="f-key">' + h3("F1 · The phone still keeps the person’s password (" + rq("REQ-SRV-15") + ", UNKNOWN on its card; read: half built)") + p(
    "<b>What exists on the server:</b> signing in turns the password into a music-server token, checks it and drops it (" + cite(S + "routes/session.py", 47, "Signs in with the music server's login, once") +
    "); the device gets its own key, <code>ed_</code> plus 32 random bytes (" + cite(S + "auth.py", 294, 'return "ed_" + secrets.token_urlsafe(32)') + "), of which only a SHA-256 is kept (" +
    cite(S + "auth.py", 298, "hashlib.sha256(token.encode()).hexdigest()") + ", " + cite(S + "auth.py", 309, "INSERT INTO device") + "). A key is cancelled by the person (" +
    cite(S + "routes/session.py", 151, '@router.delete("/me/devices/{device_id}")') + "), by signing out (" + cite(S + "routes/session.py", 100, "UPDATE device SET revoked_at") +
    ") and, for every other device, by a change of password (" + cite(S + "routes/people.py", 183, "UPDATE device SET revoked_at = ? WHERE person = ? AND id IS NOT ?") + "); one definition says whether a device is signed in (" +
    cite(S + "auth.py", 371, "def signed_out(row: Any, now: int)") + "). <b>What the phone still does:</b> it keeps the password in the phone’s secure storage (" +
    cite(A + "data/auth/credential_store.dart", 26, "Future<String?> readPassword(int serverId)") + "), reads it at every start (" + cite(A + "app/providers.dart", 119, "readPassword(server.id)") +
    "), and signs its ordinary Encore calls with the music-server login in the address (" + cite(A + "data/encore/encore_api.dart", 49, "..._auth()") + ", the token being an MD5 of the password and a salt: " +
    cite(A + "data/api/opensubsonic/opensubsonic_client.dart", 71, "md5.convert(utf8.encode('${_credentials.password}$_salt'))") + "). Only the live channel and a few routes use the key. " +
    "<b>The card’s “gateway’s trusted-header path” does not exist:</b> the gateway passes the client’s own login on and adds nothing (" + cite(S + "gateway.py", 5, "Navidrome checks its") + ").") + "</div>")
faults.append('<div class="td-fault" id="f-rid">' + h3("F2 · The request id stops at the server (" + rq("REQ-SRV-14") + ", MISSING)") + p(
    "The server half is built: it reads <code>X-Request-Id</code> and <code>X-Device-Id</code> when they are plain, makes an id otherwise, answers every request with it, writes it in its one line per failed or slow "
    "request with the route’s pattern only (" + cite(S + "request_id.py", 6, "route=/encore/api/v1/...") + "), passes it to the music server (" + cite(S + "gateway.py", 266, 'headers["x-request-id"] = rid') +
    ") and names it in every error body (" + cite(S + "errors.py", 55, "def body(self, request_id") + "). The app half is not: a search of <code>app/lib</code> finds no request id sent or read, so a failure on the phone cannot be "
    "found in <code>encore logs</code>. The server’s own module says so (" + cite(S + "request_id.py", 27, "before the app's half of P1-19 exists") + "), although its first line says the phone sends it (" +
    cite(S + "request_id.py", 3, "The phone sends `X-Request-Id`") + ").") + "</div>")
faults.append('<div class="td-fault" id="f-filing">' + h3("F3 · A filing by a rule cannot be undone (" + rq("REQ-SRV-13") + ", UNKNOWN on its card; read: the undo is missing)") + p(
    "The album pass fills only an empty album or the music server’s placeholder, never a filing someone made, and re-reads the row inside its write (" + cite(S + "album_pass.py", 7, "Only a ref whose album is still empty or the") +
    "); a dry run reads a copy and writes nothing (" + cite(S + "album_dryrun.py", 1, "N-34 slice 1: the DRY RUN") + "); the Host can switch both the pass and the keeper’s album question off (" +
    cite(S + "config.py", 97, "album_pass: bool = True") + "). What the pass decided is kept on the song (" + cite(S + "migrations/0019_album_identity.sql", 11, "identity_tried_at") +
    " to " + cite(S + "migrations/0019_album_identity.sql", 14, "identity_reason") + "), but <b>what the song held before is not</b>, and the keeper writes the album into a new keep’s folder and tags. "
    "The switch’s own test says it: “a stamp is permanent” (" + cite(T + "test_album_pass_switch.py", 6, "a stamp is permanent") + "). The repair that moves existing files (slice 5, its journal <code>refile_log</code>) is not built. "
    "<b>Design:</b> every filing by a rule is written with its before-value in one journal, and an undo replays it backwards (section 3, step M2).") + "</div>")
faults.append('<div class="td-fault" id="f-xff">' + h3("F4 · The gateway hands each caller’s address to the music server (privacy, " + rq("REQ-NFR-30") + ")") + p(
    "Encore itself stores only a class of the way a request came (" + cite(S + "routes/common.py", 165, "never the address (P3-34)") + "), but every call it passes on carries the caller’s address in "
    "<code>X-Forwarded-For</code> (" + cite(S + "gateway.py", 262, 'headers["x-forwarded-for"] = request.client.host') + "). Whether the music server keeps it (its own list of players) was not read for this page: risk R4. "
    "The P3-34 rule is Encore’s, so the design sends the music server what it needs for its own login throttle and nothing it can keep (section 7).") + "</div>")

# ------------------------------------------------------------------------------------------------ section 1
s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. Every requirement of this area that is not EXISTS has a row; the EXISTS ones this design touches follow (REQ-SRV-01, 03, 04). "
        "Two cards (REQ-SRV-13 and 15) were written from older documents; their Today is read here, and the difference is in the table at the end.")]
s1.append(covered_table([
    ("REQ-SRV-15", cite(S + "auth.py", 301, "def issue_device(") + ", " + cite(A + "data/auth/credential_store.dart", 26, "readPassword"), links(("f-key", "F1"), ("c-key", "2.2"), ("q-key", "5.1"), ("m-key", "6.1"), ("o-srv", "11"))),
    ("REQ-SRV-14", cite(S + "request_id.py", 86, "headers.get(DEVICE_HEADER)") + "; nothing in the app", links(("f-rid", "F2"), ("c-rid", "2.3"), ("q-rid", "5.2"))),
    ("REQ-SRV-13", cite(S + "album_pass.py", 1, "Which album is a song on"), links(("f-filing", "F3"), ("c-filing", "2.4"), ("d-srv", "3"), ("q-filing", "5.3"), ("m-filing", "6.2"))),
    ("REQ-SRV-05", "nothing (no visibility setting)", links(("c-vis", "2.5"), ("t-srv", "10"))),
    ("REQ-SRV-09", cite(S + "notifications.py", 21, "KINDS = frozenset"), links(("c-news", "2.6"), ("d-srv", "3"), ("i-srv", "4"))),
    ("REQ-SRV-10", cite(S + "addons/federation.py", 12, "default=OFF") + " (a switch with nothing behind it)", links(("c-fed", "2.7"), ("i-srv", "4"), ("q-fed", "5.4"))),
    ("REQ-SRV-11", "nothing (no route; the image has ffmpeg: " + cite("server/encore_server/Dockerfile", 11, "ffmpeg") + ")", links(("c-pic", "2.8"), ("d-srv", "3"))),
    ("REQ-SRV-12", cite(S + "notifications.py", 61, '"notification.new"') + " reaches only an open app", links(("c-wake", "2.9"), ("d-srv", "3"), ("r-srv", "12"))),
    ("REQ-SRV-01", cite(S + "errors.py", 13, "CODES"), links(("c-rid", "2.3"))),
    ("REQ-SRV-03", cite(S + "db.py", 135, "made by a newer version of Encore"), links(("d-srv", "3"))),
    ("REQ-SRV-04", cite(S + "routes/common.py", 120, "def get_principal"), links(("c-vis", "2.5"), ("s7-srv", "7"))),
]))

# ------------------------------------------------------------------------------------------------ section 2
s2 = [fig("dg-srv-components", "Diagram S-1 · The server’s shared pieces", comp("tds1", "The server's shared pieces", [
    ("The phone", 10, 230, [("api", "EncoreApi", "today: login in the address", "b b-warn"), ("store", "CredentialStore", "today: the password", "b b-bad"),
                            ("ring", "Log ring + Diagnostics", "proposed: request ids", "b b-dash"), ("wakeapp", "Waking (proposed)", "periodic check; UnifiedPush opt-in", "b b-dash")]),
    ("The Encore server", 270, 420, [("session", "routes/session.py + auth.py", "device keys, hashed; sign-out", "b b-acc"), ("rid", "request_id.py", "read, make, log, answer the id", "b b-acc"),
                                     ("gw", "gateway.py", "/rest/ on; adds the caller's address", "b b-warn"), ("news", "notifications.py", "four kinds; notification.new", "b b-acc"),
                                     ("vis", "visibility (proposed)", "one function for every profile route", "b b-dash"), ("pass", "album_pass.py", "fills empty albums; no undo yet", "b b-warn"),
                                     ("fed", "federation (proposed)", "signed, pinned keys, off by default", "b b-dash")]),
    ("Outside", 720, 210, [("nd", "Music server", "its own logins", "b"), ("peer", "Another Encore", "a friend's server", "b b-dash"), ("dist", "UnifiedPush distributor", "opt-in, the person’s own", "b b-dash")]),
], [("api", "session"), ("api", "gw"), ("ring", "rid", {"dashed": True}), ("gw", "nd"), ("news", "wakeapp", {"dashed": True}), ("fed", "peer", {"dashed": True}), ("news", "dist", {"dashed": True})],
    foot="dashed: proposed · orange and red: where the faults are"),
    "The phone talks to the Encore server; the server passes music-server calls on and, later, would talk to a friend’s server and, for a person who opted in, to their UnifiedPush distributor. The faults: the phone holds the password and signs with it, "
    "the gateway adds the caller’s address, the album pass cannot undo, and the request id never starts on the phone.")]
s2.append(anchor("c-key", "2.2 One key per phone (" + rq("REQ-SRV-15") + ")"))
s2.append(ul([
    "<b>Every Encore route takes the key.</b> The server already accepts it on every route (" + cite(S + "routes/common.py", 123, "bearer_token(") + "); the app’s ordinary calls move from the login in the address to "
    + cite(A + "data/encore/encore_api.dart", 206, "asDevice(", label="asDevice") + " (the Bearer form it already has). One switch in the API class, not a change per route.",
    "<b>What still goes to the music server</b> (the library’s <code>/rest/</code> calls through the gateway) goes with the key too: the gateway checks the key, finds the person’s music-server name, and passes the call on with "
    + prop("the music server’s trusted-user header") + " set by the gateway alone (any such header coming from outside is removed first). The music server is configured to believe that header only from the Encore container’s own network. "
    "Whether the music server accepts it on <code>/rest/</code> calls is risk R1; if not, each such call moves to an Encore route instead (the thin-client rule, ADR-R38), which is the long-term shape anyway.",
    "<b>The password leaves the phone</b> once the server lists the feature word " + prop("device-key-only") + ": the next start deletes it from secure storage (" + cite(A + "data/auth/credential_store.dart", 17, "class SecureCredentialStore") +
    "). A phone on a plain music server (no Encore) keeps it: the Subsonic protocol has no other way, and the card is about Encore mode.",
    "<b>Pairing without a password</b> follows Quick Connect as " + doc("docs/32-accounts-joining-and-devices.md", "AC-8") + " already designs it (ADR-R40 D5, not built): the new device (a television, a browser, a second phone) asks " + prop("POST devices/pair") + " and shows a 6-digit code; a signed-in device of the person approves it (" + prop("POST devices/pair/{code}/approve") + "); the new device, which polls " + prop("GET devices/pair/{pairId}") + ", receives its own key once. A code lives 10 minutes, is stored hashed, and wrong approvals are counted like wrong passwords.",
    "<b>Cut off a lost phone:</b> already one call (" + cite(S + "routes/session.py", 151, "/me/devices/{device_id}") + "); the admin’s People page uses the same; the phone’s next request is refused with “This device is not signed in any more. Sign in again.”",
]))
s2.append(anchor("c-rid", "2.3 The request id from the phone (" + rq("REQ-SRV-14") + ")"))
s2.append(p("One Dio interceptor, " + prop(A + "data/net/request_id_interceptor.dart") + ", on every client the session builds (Encore calls and the gateway’s): a new ULID per request in <code>X-Request-Id</code>, the device id in "
            "<code>X-Device-Id</code> (today the server reads <code>X-Encore-Device</code> for the same purpose: " + cite(S + "request_id.py", 28, 'DEVICE_HEADER_TODAY = "x-encore-device"') + "). A failure keeps the id the server answered "
            "(the header, else the error body’s <code>requestId</code>) in the log ring, and Diagnostics shows it next to the sentence with a Copy button. No new server work; the server test that pins the log fields exists (" +
            cite(T + "test_request_id.py") + ")."))
s2.append(anchor("c-filing", "2.4 A filing by a rule, with its undo (" + rq("REQ-SRV-13") + ")"))
s2.append(ul([
    "<b>A journal:</b> " + prop("filing_log") + " (section 3): one row per field a rule changes on a song or a file, with the value before and after, the rule and its revision, and the run it belongs to.",
    "<b>Who writes it:</b> the album pass (" + cite(S + "album_pass.py", 1, "Which album is a song on") + "), the keeper when it tags and files a new keep, and the future repair (slice 5). All three call one function, " + prop("filing.apply(run, changes)") + ", which refuses a change to a field a person set (section 3: a song’s field set by a person is marked).",
    "<b>Dry run first:</b> a rule that would change more than " + prop("FILING_REVIEW_AT = 20") + " songs in one run writes its list as a run in state <code>proposed</code> and stops; the Host (or the advisor, on a copy) reads it on the admin site and applies it. The existing dry-run tool keeps its job on copies.",
    "<b>Undo:</b> " + prop("POST /encore/api/v1/admin/filing/runs/{run}/undo") + " replays the run’s rows backwards, but only where the field still holds the run’s “after” value (somebody may have changed it since); the rest is listed, not overwritten.",
]))
s2.append(anchor("c-vis", "2.5 Profile content only as its owner allows (" + rq("REQ-SRV-05") + ")"))
s2.append(p("One function, " + prop("visibility.allowed(conn, owner, viewer, part)") + ", answers for each part of a profile (" + rq("REQ-SOC-06") + ": the profile, the listening, the top artists, each playlist) and each relation: "
            "the person, a friend, someone on this server, a friend on another server, a stranger. Every route that returns a part asks it, and a route-table test lists those routes so that a new one cannot forget it. "
            "Today no setting exists; the default of every part is the owner’s choice in SOC (until then: nothing beyond what is shared today)."))
s2.append(anchor("c-news", "2.6 News for friends and invitations (" + rq("REQ-SRV-09") + ")"))
s2.append(p("Four kinds join the four of " + cite(S + "notifications.py", 21, "KINDS = frozenset") + ": " + prop("friend_request") + ", " + prop("friend_accepted") + ", " + prop("jam_invite") + ", " + prop("jam_invite_answer") +
            ". They go through the same <code>add</code> (" + cite(S + "notifications.py", 49, "if kind not in KINDS") + "), so “to that person only” and “once” (the <code>dedupe</code> key) hold already, and the live event "
            "<code>notification.new</code> is the one there is (" + cite(S + "notifications.py", 61, '"notification.new"') + "). The table’s CHECK lists the kinds (" + cite(S + "migrations/0008_notifications.sql", 6, "CHECK (kind IN") +
            "), so step M3 rebuilds the table."))
s2.append(anchor("c-fed", "2.7 The channel between servers (" + rq("REQ-SRV-10") + ")"))
s2.append(ul([
    "<b>Off by default</b>, as the add-on already says (" + cite(S + "addons/federation.py", 12, "default=OFF") + "); off means no route of " + prop("/encore/federation/v1/") + " answers (404, like an unknown route) and nothing is sent.",
    "<b>Who a server is:</b> its Ed25519 key, made once (" + cite(S + "identity.py", 1, "an Ed25519 key made once") + "); a friendship pins the other server’s public key in " + prop("peer_server") + " when both Hosts allowed it.",
    "<b>Every request is signed</b> over the method, the path, a time and a hash of the body; a request older than 5 minutes, a nonce seen before, or a key that is not pinned is refused. Cutting a friendship deletes the pin: the next request is refused at once.",
    "<b>What may cross:</b> a profile’s parts as " + prop("visibility.allowed") + " says for “a friend on another server”, a Jam’s clock and song descriptions. <b>Never a file:</b> no route of the channel answers audio or a picture; a test lists them.",
]))
s2.append(anchor("c-pic", "2.8 Profile pictures (" + rq("REQ-SRV-11") + ")"))
s2.append(p(prop("PUT /encore/api/v1/me/picture") + " takes an image of at most 15 MB (refused before it is read further), converts it with the ffmpeg the image already carries (" + cite("server/encore_server/Dockerfile", 11, "ffmpeg") +
            ") into a square WebP of at most 256 pixels, lowering the quality until it is at most 100 KB, and keeps it under the data folder by a random name. No new dependency. It is served by " +
            prop("GET /encore/picture/{person}/{version}") + " with <code>Cache-Control: public, max-age=31536000, immutable</code> (a new picture is a new version); deleting the account deletes the file in the same transaction’s after-step."))
s2.append(anchor("c-wake", "2.9 Waking a closed app (" + rq("REQ-SRV-12") + ")"))
s2.append(p("Decision A-4 (the advisor, 10 Dec 2026, under D-86 and D-87; the owner may overrule): <b>no relay run by the project and no Firebase key inside a Host’s server</b> (no central service, " + doc(D23, "§4") + "; nothing bought). Three paths, in this order:"))
s2.append(ul([
    "<b>The share link, instant.</b> The person who invites sends the invitation’s link through any messenger; tapping it opens the app on the invitation (the link itself is the Jam’s, " + rq("REQ-JAM-22") + "). Nothing on the server wakes anything.",
    "<b>The app’s periodic check, the safety net, minutes late.</b> The background job the app already registers (" + cite(A + "app/background_sync.dart", 45, "Future<bool> runBackgroundSync({") + ") also asks <code>GET notifications</code> and posts, as a phone notification, only the kinds the person switched on (ADR-R44: Jam invitations, new releases). Android’s minimum period for such a job is 15 minutes and Doze can defer it further: every word says “a few minutes”, never “at once”.",
    "<b>UnifiedPush, an opt-in</b> for a person who runs a distributor (ntfy and the like) on their phone: the phone hands the server " + prop("device_wake") + " (the distributor’s address for this registration, never the phone’s network address), and when news of a waking kind is added the server sends that address a message with <b>no content at all</b> (a fixed body); the phone wakes, signs in with its key, fetches <code>GET notifications</code>. A Host switch, " + prop("wake") + " (off by default), stops every such message.",
]))

# ------------------------------------------------------------------------------------------------ section 3
s3 = [anchor("d-srv", "3.1 Tables")]
s3.append(tbl(["Table", "Columns (types, keys)", "Written by", "Read by", "Change"], [
    ("<code>device</code> (" + cite(S + "migrations/0001_initial.sql", 15, "CREATE TABLE device") + ")", "id PK; person → person; name; kind; token_hash (SHA-256); created_at; last_seen; revoked_at; last_seen_peer_class (" + cite(S + "migrations/0026_device_last_seen_peer_class.sql", 1, "") + ")", "sign-in, sign-out, password change", "every request", "none"),
    (prop("pair_request"), "id TEXT PK; code_hash TEXT; device_name; device_kind; expires_at INT; approved_by_device TEXT NULL; person TEXT NULL; token_given_at INT NULL", "the new device, then the approving device", "the pairing routes", "NEW (M1)"),
    (prop("filing_log"), "seq INTEGER PK; run TEXT; ref TEXT (no foreign key, like file_log); field TEXT (album, album_artist, artist, folder, tag:…); before TEXT; after TEXT; rule TEXT; rule_rev INT; at INT", "filing.apply", "the undo, the admin's run page", "NEW (M2)"),
    (prop("filing_run"), "id TEXT PK; rule TEXT; state proposed | applied | undone; songs INT; made_at; applied_at; undone_at", "filing.apply", "the admin's run page", "NEW (M2)"),
    (prop("song_ref.album_set_by"), "TEXT NULL: <code>person</code> when a person filed it; NULL otherwise", "a person's edit (none exists yet), the import", "filing.apply (refuses)", "NEW column (M2)"),
    ("<code>notification</code> (" + cite(S + "migrations/0008_notifications.sql", 3, "CREATE TABLE notification") + ")", "id; person → person CASCADE; kind CHECK (four kinds); title; body; route; dedupe; created_at; read_at", "notifications.add", "GET notifications", "M3: rebuilt with eight kinds"),
    (prop("profile_visibility"), "person TEXT → person CASCADE; part TEXT; relation TEXT; allowed INT; PK (person, part, relation)", "the person's settings", "visibility.allowed", "NEW (M4, with SOC)"),
    (prop("person_picture"), "person TEXT PK → person CASCADE; file TEXT; version INT; bytes INT; at INT", "PUT me/picture", "GET picture", "NEW (M4)"),
    (prop("device_wake"), "device TEXT PK → device ON DELETE CASCADE; method TEXT; endpoint TEXT; created_at; last_ok_at; failures INT", "the phone, once per registration", "the waker (UnifiedPush only)", "NEW (M5)"),
    (prop("peer_server"), "server_id TEXT PK; public_key BLOB; name TEXT; allowed_at INT; cut_at INT NULL", "both Hosts' consent", "every federation request", "NEW (M6, with P4-09)"),
]))
s3.append(h3("3.2 Migration steps"))
s3.append(tbl(["Step", "What", "Rollback", "An older app"], [
    ("M1", prop(S + "migrations/0031_pair_request.sql") + " (the number is the next free one at merge; 0030 is the player’s lyrics)", "the image back with the backup (an older server refuses newer data: " + cite(S + "db.py", 138, "encore restore FILE") + ")", "sees nothing"),
    ("M2", "the journal, the runs, <code>album_set_by</code>; the album pass and the keeper write through it", "as M1; the journal is only added to", "nothing"),
    ("M3", "rebuild <code>notification</code> with eight kinds (create the new table, copy, drop, rename, re-create the two indexes, in one transaction): SQLite cannot change a CHECK in place", "as M1", "an older app shows an unknown kind as a plain notice (title and body are text)"),
    ("M4", "profile visibility and pictures (with the SOC area)", "as M1", "sees no picture"),
    ("M5", "UnifiedPush registrations", "as M1", "never registers; the periodic check still works"),
    ("M6", "peer servers (with P4-09)", "as M1", "nothing"),
]))
s3.append(p("<b>Never stored:</b> a phone’s, a visitor’s or a public address, a prefix or a hash of one (P3-34); <code>device_wake.endpoint</code> is the distributor’s address for the registration, which the person chose, not the phone’s network address."))

# ------------------------------------------------------------------------------------------------ section 4
s4 = [anchor("i-srv", "4.1 Routes")]
s4.append(tbl(["Route", "Request → answer", "Errors (code: sentence)", "Who", "Repeat safe"], [
    ("<code>POST auth/login</code> (" + cite(S + "routes/session.py", 45, '@router.post("/auth/login")') + ")", "<code>{username, password, deviceName, deviceKind}</code> → <code>{deviceToken, device, person}</code>", "400: “Enter your username and password.” · 401: “The username or the password was not accepted.” · 503 server_busy when the music server does not answer", "anyone", "no (a new device each time)"),
    ("<code>DELETE me/devices/{dv}</code> (" + cite(S + "routes/session.py", 151, "/me/devices/{device_id}") + ")", "→ 204", "404: the device is not the person’s", "the person", "yes"),
    (prop("POST devices/pair"), "<code>{deviceName, deviceKind}</code> → <code>{pairId, code, expiresAt}</code> (6 digits, 10 min)", "429 rate_limited", "anyone (the new device)", "no (a new code each time)"),
    (prop("POST devices/pair/{code}/approve"), "→ <code>{device}</code>", "400 validation: “That code is not right or has expired.” · 429 rate_limited", "a signed-in device of the person", "yes (a second approval is the same answer)"),
    (prop("GET devices/pair/{pairId}"), "→ <code>{state: waiting|approved|expired, deviceToken?}</code>; the key is given once", "404 when unknown", "the new device", "yes"),
    (prop("GET|POST admin/filing/runs[/{run}/apply|undo]"), "the list of runs; apply a proposed run; undo an applied one → <code>{changed, skipped}</code>", "404 · 409 conflict: “This run was already applied or undone.”", "the Host", "apply and undo: yes (a second call is the 409)"),
    ("<code>GET notifications</code> (" + cite(S + "routes/people.py", 60, '@router.get("/notifications")') + ")", "→ the person’s news, the four new kinds included", "401", "the person", "yes"),
    (prop("PUT me/picture") + " · " + prop("DELETE me/picture") + " · " + prop("GET /encore/picture/{person}/{version}"), "an image body → <code>{version}</code>", "413: “That picture is too large (15 MB at most).” · 400: “That is not a picture Encore can read.”", "the person; GET: whoever the profile’s visibility allows", "yes"),
    (prop("PUT me/wake") + " · " + prop("DELETE me/wake"), "<code>{method: unifiedpush, endpoint}</code> → 204", "400: “That is not a way of waking this server knows.”", "a signed-in device", "yes"),
    (prop("/encore/federation/v1/…"), "signed requests (well-known, friend requests, Jam join and clock, profile parts) as " + doc(D13, "§4") + " and " + doc(D17, "§3") + " list", "404 when the switch is off · 401: a bad or unpinned signature", "a pinned server", "reads yes; requests once (a nonce)"),
]))
s4.append(h3("4.2 Live channel"))
s4.append(p("No new message: the four new kinds arrive as <code>notification.new {unread}</code>, the one there is (" + cite(S + "notifications.py", 61, '"notification.new"') + ")."))
s4.append(h3("4.3 Outside calls (server only)"))
s4.append(tbl(["Service", "What leaves", "When"], [
    ("The music server", "the call, the person’s name in the trusted header (proposed), the request id; <b>no caller address</b> (proposed: X-Forwarded-For replaced by the class or nothing, R4)", "every /rest/ call"),
    ("A friend’s Encore", "signed requests, the parts the person allowed", "only with federation on"),
    ("A UnifiedPush distributor (opt-in)", "a fixed, empty message to the registration’s address", "a news item of a waking kind, with wake on and a registration made"),
]))

# ------------------------------------------------------------------------------------------------ section 5
q_key = seq2("tds2", "One key per phone: sign in, use, cut off", ["Phone", "Encore server", "Music server"], [
    ("m", 0, 1, "POST auth/login {username, password} (once)"),
    ("m", 1, 2, "ping as that person (token + salt)"),
    ("alt", "the music server accepts"),
    ("m", 2, 1, "ok", True),
    ("self", 1, "make ed_ key; keep its SHA-256; drop the password"),
    ("m", 1, 0, "{deviceToken}", True),
    ("self", 0, "keep the key; (proposed) delete the password"),
    ("else", "a wrong password"),
    ("m", 1, 0, "401 The username or the password was not accepted.", True),
    ("else", "the music server does not answer"),
    ("m", 1, 0, "503 server_busy (never counted as a wrong guess)", True),
    ("end",),
    ("m", 0, 1, "any call, Authorization: Bearer ed_…"),
    ("m", 1, 2, "/rest/ calls: trusted-user header set by the gateway (proposed)"),
    ("alt", "the key was cancelled (lost phone)"),
    ("m", 1, 0, "401 This device is not signed in any more.", True),
    ("end",),
])
q_rid = seq2("tds3", "A failure followed from the phone to the log", ["Phone", "Encore server", "Music server"], [
    ("self", 0, "interceptor: X-Request-Id = new ULID, X-Device-Id (proposed)"),
    ("m", 0, 1, "GET … X-Request-Id: 01J…"),
    ("m", 1, 2, "passed on with x-request-id: 01J…"),
    ("alt", "it fails"),
    ("m", 2, 1, "error", True),
    ("self", 1, "one line: route pattern, status, ms, device, id"),
    ("m", 1, 0, "{error: {…, requestId: 01J…}}", True),
    ("self", 0, "log ring: the sentence + the id; Diagnostics shows it"),
    ("else", "the phone sent no id (an older app)"),
    ("self", 1, "makes one, answers it in the header and the body"),
    ("end",),
])
q_filing = seq2("tds4", "A filing rule with a dry run and an undo", ["Album pass / keeper", "filing.apply", "Host (admin site)"], [
    ("m", 0, 1, "changes for this run (song, field, after)"),
    ("self", 1, "drop every change to a field a person set"),
    ("alt", "more than 20 songs"),
    ("self", 1, "run = proposed; nothing written"),
    ("m", 1, 2, "the list waits on the admin site", True),
    ("m", 2, 1, "Apply (after reading it)"),
    ("end",),
    ("self", 1, "write each change with its before-value, one transaction"),
    ("m", 2, 1, "later: Undo this run"),
    ("self", 1, "restore where the field still holds the after-value;|list the rest as changed since"),
])
q_fed = seq2("tds5", "A request from a friend's server", ["Friend's Encore", "This Encore", "visibility"], [
    ("alt", "the Host has federation off"),
    ("m", 0, 1, "POST /encore/federation/v1/…"),
    ("m", 1, 0, "404 (as an unknown route)", True),
    ("else", "on"),
    ("m", 0, 1, "signed: method, path, time, body hash, nonce"),
    ("self", 1, "key pinned? within 5 min? nonce new?"),
    ("alt", "no"),
    ("m", 1, 0, "401", True),
    ("else", "yes"),
    ("m", 1, 2, "allowed(owner, friend-on-another-server, part)?"),
    ("m", 1, 0, "only the parts allowed; never a file", True),
    ("end",),
    ("end",),
])
s5 = [anchor("q-key", "5.1 One key per phone"), fig("dg-srv-key", "Diagram S-2 · One key per phone", q_key,
      "The password is used once, by the server, and dropped; the phone keeps a key and (proposed) forgets the password. Every later call carries the key; a cancelled key is refused in words. A music server that does not answer is never mistaken for a wrong password.")]
s5 += [anchor("q-rid", "5.2 A request id"), fig("dg-srv-rid", "Diagram S-3 · A failure followed from the phone to the log", q_rid,
       "The phone names each request; the server writes that name in its line and the error, and passes it to the music server. An older app still gets an id made by the server.")]
s5 += [anchor("q-filing", "5.3 A filing rule"), fig("dg-srv-filing", "Diagram S-4 · A filing rule with a dry run and an undo", q_filing,
       "A rule never touches what a person filed; a large change waits for a reader; every change keeps its before-value, so an undo puts back exactly what the rule changed and leaves alone what somebody changed since.")]
s5 += [anchor("q-fed", "5.4 A friend’s server"), fig("dg-srv-fed", "Diagram S-5 · A request from a friend’s server", q_fed,
       "With the switch off the channel does not exist. With it on, only a pinned, fresh, never-seen signature is answered, and only with what the person allowed.")]

# ------------------------------------------------------------------------------------------------ section 6
m_key = sm("tds6", "A device key", 940, 260, {
    "none": (30, 100, 130, 46, "no key", "", "b"),
    "active": (280, 100, 170, 46, "active", "last_seen updated", "b b-acc"),
    "revoked": (620, 30, 180, 46, "revoked", "signed out, cancelled, locked", "b b-bad"),
    "expired": (620, 170, 180, 46, "expired", "a browser past 12 h idle / 7 days", "b b-warn"),
}, [
    ("none", "r", "active", "l", "sign in, or Quick Connect", {"at": (220, 116)}),
    ("active", "r-10", "revoked", "l", "cancel, sign out, password changed", {"via": [(540, 113), (540, 53)], "at": (540, 46)}),
    ("active", "r+10", "expired", "l", "kind web only", {"via": [(540, 133), (540, 193)], "at": (540, 210)}),
    ("revoked", "r", "none", "b", "sign in again: a NEW key", {"via": [(880, 53), (880, 240), (95, 240)], "at": (400, 234), "dashed": True}),
], [(470, 20, "auth.signed_out() is the one definition (signing in, the live channel and a Jam ask it)")])
m_filing = sm("tds7", "A filing run (proposed)", 940, 230, {
    "proposed": (40, 90, 150, 46, "proposed", "a list, nothing written", "b b-info"),
    "applied": (380, 90, 150, 46, "applied", "journal written", "b b-acc"),
    "undone": (720, 90, 150, 46, "undone", "before-values restored", "b"),
}, [
    ("proposed", "r", "applied", "l", "the Host applies (after reading)", {"at": (285, 84)}),
    ("applied", "r", "undone", "l", "the Host undoes", {"at": (625, 84)}),
    ("proposed", "b", "applied", "b", "20 songs or fewer: applied at once", {"via": [(115, 180), (455, 180)], "at": (285, 196), "dashed": True}),
], [(470, 30, "A run is never re-applied after an undo: the rule makes a new run, read again.")])
s6 = [anchor("m-key", "6.1 A device key"), fig("dg-srv-sm-key", "Diagram S-6 · A device key", m_key,
      "A key is made at sign-in or pairing, used until it is cancelled (or, for a browser, until it expires), and never comes back: signing in again makes a new one. These are the rows DV-1 to DV-5 of " + doc("docs/32-accounts-joining-and-devices.md", "§ devices") + "; DV-6 (unused for 180 days) is designed there and not built.")]
s6 += [anchor("m-filing", "6.2 A filing run"), fig("dg-srv-sm-filing", "Diagram S-7 · A filing run", m_filing,
       "A run is proposed and read before it is applied when it is large; an applied run can be undone once. A song’s own album states (asked, matched, none, held) stay those of the album pass.")]

# ------------------------------------------------------------------------------------------------ section 7
s7 = [anchor("s7-srv", "7.1 Roles, keys, addresses, logs"), tbl(["Question", "Answer"], [
    ("Roles (" + rq("REQ-SRV-04") + ")", "Every route asks who is calling through one dependency (" + cite(S + "routes/common.py", 120, "def get_principal") + "); the filing runs are the Host’s only; a pairing code is approved only by a signed-in device of the person it joins; federation answers a pinned server, never a person."),
    ("Device keys", "Stored as SHA-256 only (" + cite(S + "auth.py", 298, "hashlib.sha256") + "), shown once; a pairing code is stored hashed too and used once. The phone keeps no password in Encore mode after the switch."),
    ("Addresses (P3-34, " + rq("REQ-NFR-30") + ")", "Nothing in this area stores a phone’s, a visitor’s or a public address, a prefix or a hash of one; a device keeps only its class (" + cite(S + "migrations/0026_device_last_seen_peer_class.sql", 1, "") + "). The gateway stops handing the caller’s address to the music server (F4): it sends what the music server’s own login throttle needs, decided by R4’s measurement."),
    ("What is logged", "The request line (route pattern, status, time, device, request id: " + cite(S + "request_id.py", 6, "route=/encore/api/v1/...") + "); a filing run logs its id and counts, never titles; a federation refusal logs the peer’s server id, never a person; the wake logs the device id and the outcome. Never a password, key, code or signed address (" + rq("REQ-NFR-34") + ")."),
    ("Waking (" + rq("REQ-SRV-12") + ")", "The message carries no name, no title, no kind: the distributor learns only that a registration was woken. The periodic check sends nothing out."),
])]

# ------------------------------------------------------------------------------------------------ section 8
s8 = [tbl(["Operation", "Class and budget (" + rq("REQ-NFR-18") + ")", "Where the time goes", "Measured"], [
    ("Sign in", "S · 2 s home, 4 s away", "one music-server ping, one write", "not measured"),
    ("A call with a key", "adds nothing measurable", "one SHA-256 and an indexed read (today’s path for the live channel)", "—"),
    ("The request id", "adds nothing measurable", "a ULID made on the phone", "—"),
    ("A filing run of 1,000 songs", "J · a long job with progress", "one transaction per page of songs; the journal is one insert per changed field", "not measured"),
    ("A picture upload", "S, then J for a large photo", "ffmpeg scaling (well under a second for 12 MB on a PC; a Raspberry Pi is R5)", "not measured"),
    ("A wake", "periodic check: “minutes late” (15 minutes at best, Doze may defer it); UnifiedPush: no figure before measurement M-12", "Android’s scheduling; the distributor’s own delay", "—"),
])]

# ------------------------------------------------------------------------------------------------ section 9
s9 = [ul([
    "A browser is a device with a key (kind <code>web</code>, 12 hours idle, 7 days in all: " + cite(S + "auth.py", 356, "WEB_SESSION_IDLE_MS") + "); it cannot hold a music-server password at all, which is why the key path must cover every call (" + rq("REQ-CLT-02") + ").",
    "The request id is a header a browser sets the same way; the error body carries it back.",
    "Pairing: the browser (or a television) shows the 6-digit code, a phone approves it; the same three routes.",
    "Pictures: an <code>&lt;img&gt;</code> on the immutable address. Waking: none for a closed browser in decision A-4 (no central service); an open tab gets <code>notification.new</code>.",
])]

# ------------------------------------------------------------------------------------------------ section 10
s10 = [anchor("t-srv", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-SRV-15", rq("REQ-SRV-15"), "server: key hashing, cancelling, a Quick Connect code approved once and its key given once; app: no password stored after the switch; walk: a traffic capture shows no login in any request", cite(T + "test_accounts.py") + ", " + cite(T + "test_gateway.py") + ", " + prop("app/test/app/device_key_only_test.dart")),
    ("TC-SRV-14", rq("REQ-SRV-14"), "server (exists); app: every client sends a plain id and Diagnostics shows the id of a failure; walk", cite(T + "test_request_id.py") + ", " + prop("app/test/data/net/request_id_interceptor_test.dart") + ", " + cite("app/test/features/diagnostics_test.dart")),
    ("TC-SRV-13", rq("REQ-SRV-13"), "a run on a copy with the incident’s five songs: proposed, applied, undone; a hand filing never in the list; an undo that meets a later change skips it", cite(T + "test_album_pass.py") + ", " + cite(T + "test_album_pass_switch.py") + ", " + prop(T + "test_filing_journal.py")),
    ("TC-SRV-05", rq("REQ-SRV-05"), "a route test per relation and part; a route-table test that every profile route asks visibility", prop(T + "test_visibility.py")),
    ("TC-SRV-09", rq("REQ-SRV-09"), "each new kind reaches its person once and nobody else; the rebuilt table keeps old rows", cite(T + "test_notifications.py") + " (new cases), " + cite(T + "test_migration.py")),
    ("TC-SRV-10", rq("REQ-SRV-10"), "two-server rig: switch off → nothing in or out; a bad, old or repeated signature refused; no route answers a file", prop(T + "test_federation.py")),
    ("TC-SRV-11", rq("REQ-SRV-11"), "a 12 MB photo becomes ≤ 100 KB and ≤ 256 px; deleting the account deletes it", prop(T + "test_person_picture.py")),
    ("TC-SRV-12", rq("REQ-SRV-12"), "server: the wake message is a fixed body; the switch stops it; the periodic job posts only switched-on kinds; a two-phone walk with one closed, once with the periodic check, once with a distributor", prop(T + "test_wake.py")),
])]

# ------------------------------------------------------------------------------------------------ section 11
s11 = [anchor("o-srv", "11.1 Slices, in order"), tbl(["#", "Slice", "Compatibility", "Undo"], [
    ("1", "The request id from the app (no server change)", "any server", "the previous build"),
    ("2", "Every Encore call with the key (the app’s API class)", "every server since the key exists", "the previous build"),
    ("3", "The gateway’s trusted header (after R1 is measured) and the feature word <code>device-key-only</code>; the app forgets the password when it sees the word", "an older server: the app keeps the password", "the image back; the phone signs in again once (its password is gone): the stop-gap’s cost, said in the release note"),
    ("4", "The filing journal (M2) under the album pass and the keeper; the runs page", "—", "the switch " + cite(S + "config.py", 97, "album_pass: bool = True") + " stops new runs; the image back with the backup"),
    ("5", "Quick Connect (M1), as docs/32 AC-8", "an older app never asks", "as above"),
    ("6", "News kinds (M3), with SOC and JAM", "older app: plain notices", "as above"),
    ("7+", "Visibility and pictures (SOC), the periodic check, then UnifiedPush, federation (P4-09)", "feature words", "each its own switch"),
]), p("Every server step is rehearsed on a copy with a backup and a snapshot first (" + rq("REQ-REL-07") + "); never on VM 108.")]

# ------------------------------------------------------------------------------------------------ section 12
s12 = [anchor("r-srv", "12.1 Risks"), tbl(["#", "Risk", "What would prove it"], [
    ("R1", "The music server may not believe a trusted-user header on <code>/rest/</code> calls (only on its web page).", "A measurement on the rig’s music server version with the header set from the gateway’s network and from another; if refused, the library calls move to Encore routes (slice 3 waits)."),
    ("R2", "A phone that forgot its password cannot sign in again without the person typing it.", "That is the intended trade (a lost key is cut off alone); the sign-in screen says so; measured in a walk."),
    ("R3", "The journal grows with every keep.", "Count rows on a copy of the owner’s data after a month of keeps; prune rows of runs older than a year whose songs were changed since."),
    ("R4", "The music server may keep the caller’s address the gateway sends today (its list of players).", "Read the music server’s own tables on the rig after a call through the gateway; if it keeps it, send no address (its login throttle then counts by name, which Encore’s own guard already does)."),
    ("R5", "Scaling a large photo may be slow on a small server.", "Time ffmpeg on a 12 MB photo on the slowest supported machine."),
    ("R6", "The periodic check may be later than 15 minutes on a phone that defers it (Doze, a maker’s battery saver), and UnifiedPush needs a second app few people run.", "Measurement M-12 on the old and the new emulator and one phone: the delay of the periodic check over a night; the words never promise “at once”."),
])]

disagree = [
    disagreement_row("Card " + rq("REQ-SRV-15") + " (Today, Reuse check)", "Today UNKNOWN; “the gateway can forward requests with a trusted header so that the phone need not”.",
                     cite(S + "gateway.py", 5, "Navidrome checks its") + ": the gateway adds no login; the key exists server-side (" + cite(S + "auth.py", 301, "def issue_device(") + ") and the phone still keeps the password (" + cite(A + "app/providers.dart", 119, "readPassword(server.id)") + ")",
                     "MUST: no password on the phone", "The code; the card’s Today should read WRONG (the phone holds and uses the password) with these lines; the trusted header is a proposal (2.2), not a reuse."),
    disagreement_row("Card " + rq("REQ-SRV-14") + " (Today)", "“the server logs none”.", cite(S + "request_id.py", 6, "route=/encore/api/v1/...") + ": the server reads, makes, logs and answers the id; only the app half is missing",
                     "MISSING", "The code; the card stays MISSING for the app half, with its Today sentence corrected."),
    disagreement_row("Card " + rq("REQ-SRV-01") + " (Acceptance, EXISTS)", "“A request from the phone is found in the server’s log by its id.”", "The phone sends and keeps no id (a search of <code>app/lib</code>); the server makes one the phone never sees",
                     "EXISTS", "The code: the acceptance holds only with REQ-SRV-14’s app half; EXISTS is true of the one API, not of this acceptance."),
    disagreement_row("Card " + rq("REQ-SRV-13") + " (Today)", "UNKNOWN, written from board items.", cite(S + "album_pass.py", 7, "Only a ref whose album is still empty or the") + "; " + cite(T + "test_album_pass_switch.py", 6, "a stamp is permanent"),
                     "a rule’s filing is undoable", "The code: PARTIAL (fill-only, a dry run, an off switch; no undo, no journal)."),
    disagreement_row(doc(D17, "§1 (Errors)"), "The app may send <code>X-Request-Id</code> and a failure is followed from the phone’s Diagnostics.", "See the cross-area row on the index; the app half is designed here (2.3)", rq("REQ-SRV-14"), "The baseline."),
    disagreement_row(doc(D23, "§4"), "No push service, by design; an invitation waits until the app is opened.", "Nothing wakes a closed app (" + cite(S + "notifications.py", 61, '"notification.new"') + " reaches an open one)", rq("REQ-SRV-12") + " (the owner’s request of 9 Dec 2026)", "Both: decision A-4 keeps docs/23’s rule (no service run by the project) and adds the share link, the periodic check and opt-in UnifiedPush; docs/23 is amended to say so."),
]

decided = [
    "<b>Every Encore call moves to the device key</b>; the phone forgets the password once its server lists <code>device-key-only</code>. A phone on a plain music server keeps it (no other way exists there).",
    "<b>The music server’s calls go with a trusted-user header the gateway alone sets</b>, if the music server believes it on <code>/rest/</code> (R1); otherwise those calls move to Encore routes. No call keeps a password in the address.",
    "<b>The request id is the app’s half only</b>: the server half is kept as built.",
    "<b>Every filing by a rule goes through one journal with its before-values</b>, and a run that changes more than 20 songs waits for a reader; the undo never overwrites a later change.",
    "<b>Four new news kinds rebuild the notification table</b> (SQLite cannot change a CHECK): one transaction, old rows kept.",
    "<b>Profile pictures use the ffmpeg the image already has</b>: no new dependency, WebP, 256 px, ≤ 100 KB, an immutable address.",
    "<b>Waking follows decision A-4</b> (the advisor’s, the owner may overrule): the share link, the periodic check as the safety net (“minutes late”), UnifiedPush as an opt-in with a message of no content and a Host switch off by default; no relay, no Firebase key.",
    "<b>Federation answers 404 when off</b>, signs every request over method, path, time and body, pins keys at the friendship, and has no route that answers a file.",
    "<b>The gateway stops handing the caller’s address to the music server</b> once R4 says what the music server keeps.",
]

plain = ("<p>This page is about the server’s rules that every part of Encore leans on. Three things are wrong or missing today: <b>your phone still keeps your password</b> and uses it on most requests "
         "(the server already gives each phone its own key, but the app does not rely on it yet); <b>a problem on the phone cannot be traced in the server’s log</b> (the server is ready, the app does not label its requests); "
         "and <b>when Encore files a song under an album by itself, there is no button to take it back</b>.</p><p>The design: each phone uses only its own key, and the password is forgotten; every request carries a label "
         "you can find in the log; every automatic filing is written down with what was there before, a large one waits for someone to read it, and any of them can be undone. It also sketches what new features need from "
         "the server (news for friend requests and Jam invitations, private parts of a profile, small profile pictures, waking a closed app, and talking to a friend’s server), each off or empty until its area is approved.</p>")

sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {
    "REQ-SRV-15": ["f-key", "c-key", "q-key", "m-key", "o-srv"], "REQ-SRV-14": ["f-rid", "c-rid", "q-rid"], "REQ-SRV-13": ["f-filing", "c-filing", "d-srv", "q-filing", "m-filing"],
    "REQ-SRV-05": ["c-vis", "t-srv"], "REQ-SRV-09": ["c-news", "d-srv", "i-srv"], "REQ-SRV-10": ["c-fed", "i-srv", "q-fed"], "REQ-SRV-11": ["c-pic", "d-srv"],
    "REQ-SRV-12": ["c-wake", "d-srv", "r-srv"], "REQ-SRV-01": ["c-rid"], "REQ-SRV-03": ["d-srv"], "REQ-SRV-04": ["c-vis", "s7-srv"],
}
rc = write_td_page(area="SRV", fname="td-srv.html", title="the server’s shared rules", lead="One key per phone, the request id, filings that can be undone, and what new features need from the server: "
                   "news kinds, profile visibility and pictures, waking a closed app, the channel between servers.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree,
                   touched_exists=["REQ-SRV-01", "REQ-SRV-03", "REQ-SRV-04"])
sys.exit(rc)
