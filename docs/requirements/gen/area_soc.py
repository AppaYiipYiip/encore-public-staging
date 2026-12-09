from gen import *
import cards_new

Q3 = ("ok here is something better, lets have the possiblity to have friends on the app, same server or not, we can access their profile, add them as friends, "
      "friends can be invited into jam they either accept or decline but invite them without that stupid code, that can be left for none friends invite. "
      "i can access a prifile see what they listen to and shit like that, but also profiles can be private like you can still see them just private content, "
      "some playlists private others public,  friends even if they are in different servers . i can have a profile picture and shit like that. "
      "edit the image of a plyslits and things like that. maybe in the future we can have audiobooks or podcasts or idk")

b = []
b.append(decided([
    "<strong>What a friend is.</strong> A two-sided link: one asks, the other accepts, either can remove it at any time and everything stops at once. The same on this server and on another server. People on your own server are found in the list of people (S-51) and asked with one tap; people on another server are added with a QR code or link (S-58) and cannot be searched for (nobody can find you without your code).",
    "<strong>A private profile still shows.</strong> Your picture and name are shown to anyone who may reach you (people on your server, your friends). Everything else is content, and each kind of content has its own setting: <em>Only me</em>, <em>Friends</em> or <em>Everyone on this server</em>. <strong>Everything starts as Only me</strong>, so nothing is shared by accident; after the first friend is made the app asks once, in plain words, whether to let friends see what you are playing.",
    "<strong>Friends on other servers see the same profile as friends on yours</strong>: your picture, your name, and exactly the content you set to <em>Friends</em>. They never see a library, a listening history or a playlist you did not set to Friends. <strong>This amends <code>docs/13</code> section 4</strong>, which said a profile or a playlist never crosses by itself: the owner's words of 9 Dec 2026 overrule it, with the safeguards above (D-78).",
    "<strong>Playing a friend's playlist</strong> never copies their files. It opens read-only, marked \"by Sara\", and plays through your own server's sources like a Jam song does (a description of each song, never the file). \"Save a copy\" makes a playlist of your own with the same songs.",
    "<strong>A Jam invitation</strong> goes to friends inside the app, with Accept and Decline (REQ-JAM-18); the code stays for people who are not friends.",
    "<strong>Audiobooks and podcasts</strong> are Later (<code>docs/03</code>). They change nothing here except one rule, written into REQ-NFR-43: a profile, a playlist and a friend's activity must not assume that every item is a song.",
]))

b.append(h2("1. What the owner said, and what exists"))
b.append(callout('The owner, 9 Dec 2026 (third message): <em>"' + Q3 + '"</em>'))
b.append(table(["Wish", "Today (read in the code, not walked)"], [
    ["Friends on the app, same server or not", pill("s-partial", "PARTIAL") + " people of one server are listed for an owner (<code>people_screen.dart</code>: invite, make owner, remove); there is no friend link between two people, and nothing between servers (<code>docs/13</code> section 4 is a design, not code)."],
    ["Access a friend's profile", pill("s-missing", "MISSING") + " the screen S-26 does not exist; the Home shelf <code>friends_shelf.dart</code> shows a few names and whether they are playing."],
    ["See what they listen to", pill("s-partial", "PARTIAL") + " a menu item \"Share what I'm listening to\" and the Friends shelf exist on the phone, and they talk to the older <em>people service</em> (<code>app/lib/data/people</code>, <code>server/legacy/encore-people</code>), not to the Encore server's own routes. Whether that service is still run in an install is not established."],
    ["Private profiles, private and public playlists", pill("s-missing", "MISSING") + " no visibility setting anywhere; playlists belong to one person."],
    ["A profile picture; a picture for a playlist", pill("s-missing", "MISSING") + " no picture picker or camera package in <code>app/pubspec.yaml</code>; no route to store a picture."],
    ["Invite friends to a Jam, accept or decline", pill("s-missing", "MISSING") + " see REQ-JAM-18."],
    ["Year in Music", pill("s-exists", "EXISTS") + " <code>year_screen.dart</code> (top songs, artists, albums, genres, busiest day, streak, when you listen)."],
]))

b.append(h2("2. What the person sees (drawings)"))
# S-57 Friends
ph57 = phone(top("Friends", "‹", "＋"), find("Search your friends"),
    head("Requests · 1"),
    row("Nina", "wants to be your friend · on another server", "", "✓ ✕", pin(1, "left:-4px;top:-6px")),
    head("Friends · 3"),
    row("Sara", "Listening now: Sunflower", "cur", ""),
    row("Karim", "Last played 2 h ago", "", pin(2, "right:-2px;top:-6px") + "⋮"),
    row("Mia", "On another server · listening now", "", ""),
    '<div style="padding:10px 12px;font-size:11px;color:var(--e-on-muted)">Friends you have not given access to see nothing of yours. <span style="color:var(--e-accent)">Who can see what</span></div>',
    btn("Add a friend", False, pin(3, "left:-2px;top:-8px")),
    nav(2))
# S-26 profile
ph26 = phone(top("", "‹", "⋮"),
    '<div class="ph-hero">' + circle_avatar("S", 84, "#6b4b3b") + '<div class="ph-h1">Sara</div><div class="ph-sub">Friends since March · on this server</div></div>',
    '<div style="display:flex;gap:8px;padding:0 12px;justify-content:center"><span class="ph-chip on">Friends ✓</span><span class="ph-chip" style="position:relative">' + pin(4, "right:-6px;top:-12px") + 'Invite to a Jam</span></div>',
    head("Listening now"),
    row("Sunflower", "Post Malone · 2 min ago", "cur", ""),
    head("Playlists"),
    row("Road trip", "42 songs · Friends can see it", "", pin(5, "right:-2px;top:-6px")),
    row("Late night", "Only Sara can see it", "grey", "🔒"),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted);position:relative">' + pin(6, "right:-4px;top:-8px") + 'Sara keeps some things private. You see only what she shares with you.</div>',
    nav(2))
# S-58 add a friend
ph58 = phone(top("Add a friend", "‹", ""),
    '<div style="text-align:center;padding:10px 24px 4px;font-size:12px;color:var(--e-on-muted)">Show this to your friend, or send them the link. Both of you must accept.</div>',
    '<div style="margin:6px auto;width:150px;height:150px;background:#fff;border-radius:8px;display:grid;place-items:center;color:#000;font-size:12px;position:relative">QR' + pin(7, "right:-10px;top:-8px") + '</div>',
    '<div style="text-align:center;font-size:12px;color:var(--e-accent)">Copy link · Share link</div>',
    btn("Scan a friend's code", False, pin(8, "left:-2px;top:-8px")),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted);position:relative">' + pin(9, "right:-4px;top:-8px") + 'A friend on another server needs both servers to allow it. If one does not, this says so in words.</div>')
# privacy settings (S-28 part)
ph28 = phone(top("Edit profile", "‹", ""),
    '<div class="ph-hero">' + circle_avatar("M", 70, "#3b4f6b") + '<div class="ph-sub" style="color:var(--e-accent);position:relative">' + pin(10, "right:-34px;top:-30px") + 'Change picture · Remove</div></div>',
    head("Who can see"),
    row("What I am listening to", "Friends", "", "›", pin(11, "right:-2px;top:-6px")),
    row("What I played recently", "Only me", "", "›"),
    row("My top artists", "Only me", "", "›"),
    row("My playlists", "Each one says", "", "›"),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted)">Your name and picture are always shown to people who can reach you. People on other servers can connect with you: <span style="color:var(--e-accent)">on</span></div>',
    nav(0))
b.append(frames([
    figure(ph57, "<b>Drawing F-1 · Friends (S-57).</b> One list for friends on this server and on others.", [
        (1, "A request waiting: Accept or Decline, with where the person is. <em>REQ-SOC-04</em>"),
        (2, "A friend's menu: Remove, Block. <em>REQ-SOC-11</em>"),
        (3, "Add a friend opens S-58. <em>REQ-SOC-03</em>")]),
    figure(ph26, "<b>Drawing F-2 · A friend's profile (S-26).</b> What Sara shares with friends; the rest is shown as private, not hidden.", [
        (4, "Invite to a Jam (REQ-JAM-18). <em>REQ-SOC-05</em>"),
        (5, "A playlist Sara shared: opens read-only. <em>REQ-SOC-09</em>"),
        (6, "Private content is named as private. <em>REQ-SOC-06</em>")]),
    figure(ph58, "<b>Drawing F-3 · Add a friend (S-58).</b>", [
        (7, "Your own code: one-time, valid until used or one day. <em>REQ-SOC-03</em>"),
        (8, "Scan theirs. <em>REQ-SOC-03</em>"),
        (9, "The honest sentence when a server does not allow it. <em>REQ-SOC-03</em>")]),
    figure(ph28, "<b>Drawing F-4 · Your profile and who can see what (part of S-28; the screen belongs to ACC).</b>", [
        (10, "Picture from the gallery or camera, or remove. <em>REQ-SOC-10</em>"),
        (11, "One setting per kind of content: Only me, Friends, Everyone on this server. <em>REQ-SOC-06</em>")]),
]))
b.append(p("Existing drawings of S-26, S-51 to S-54 are in <code>docs/design/directions/screens-player-together-and-more.html</code>; they are history until the owner approves these (D-77)."))

b.append(h2("3. Every control of every screen"))
b.append(h3("S-57 Friends (new)"))
b.append(controls([
    ("＋ (top right) and \"Add a friend\"", "Opens Add a friend", "S-58", "REQ-SOC-03", "MISSING"),
    ("A request: ✓ and ✕", "Accept or decline; accepting makes the link on both servers", "The friend moves to the list; the sender is told", "REQ-SOC-04", "MISSING"),
    ("Search your friends", "Narrows the list as the person types (names only; works offline)", "The list", "REQ-SOC-04", "MISSING"),
    ("A friend's row", "Opens the friend's profile", "S-26", "REQ-SOC-05", "MISSING"),
    ("A friend's ⋮", "Remove friend; Block; Mute (5 minutes, an hour, for good)", "A question before Remove; Block hides them and refuses requests; Mute opens a sheet of three durations and keeps their invitations quiet", "REQ-SOC-11, 18, 19", "MISSING"),
    ("\"Who can see what\"", "Opens the profile's visibility settings", "S-28 (privacy rows)", "REQ-SOC-06", "MISSING"),
]))
b.append(h3("S-58 Add a friend (new)"))
b.append(controls([
    ("The QR code", "Shows a one-time code for a friend to scan", "Valid until used or one day (advisor's number)", "REQ-SOC-03", "MISSING"),
    ("Copy link / Share link", "Gives the same code as a link a friend opens on their phone (the app, or a page that says how to get it)", "Android share sheet", "REQ-SOC-03", "MISSING"),
    ("Scan a friend's code", "Opens the camera; on success shows \"Ask Nina?\" then sends the request", "A waiting state on S-57", "REQ-SOC-03", "MISSING"),
    ("The sentence about servers", "Says in words when a friend's server does not allow connections or cannot be reached", "—", "REQ-SOC-03, 12", "MISSING"),
]))
b.append(h3("S-26 A person's profile (new)"))
b.append(controls([
    ("Picture and name", "Shown always to people who can reach you", "Tapping the picture shows it larger", "REQ-SOC-05", "MISSING"),
    ("\"Friends ✓\" / \"Add friend\"", "A friend shows ✓ and a menu; a person on this server who is not a friend shows Add friend", "S-57 / a request", "REQ-SOC-02", "MISSING"),
    ("Invite to a Jam", "Only while the viewer is in a Jam: invites this friend", "S-59", "REQ-JAM-18", "MISSING"),
    ("Listening now", "The song, or nothing when it is private or they are not playing; a tap plays that song for the viewer", "The player", "REQ-SOC-08", "MISSING"),
    ("A shared playlist", "Opens it read-only, marked \"by Sara\": Play, Shuffle, Save a copy", "S-17 (read-only)", "REQ-SOC-09", "MISSING"),
    ("A private playlist", "Shown as \"Only Sara can see it\" with a lock, or not listed (decided: listed with a lock, so the viewer knows it exists)", "—", "REQ-SOC-06", "MISSING"),
    ("⋮", "Remove friend, Block, Report to the Host (a person on this server only)", "Questions before each", "REQ-SOC-11", "MISSING"),
]))
b.append(h3("S-28 Your account / edit profile: the picture and privacy rows (the screen belongs to ACC)"))
b.append(controls([
    ("Change picture", "Gallery or camera; the picture is cropped square, shrunk and kept by your server", "The avatar updates on every device and for friends", "REQ-SOC-10", "MISSING"),
    ("Remove picture", "Back to the letter in a circle", "—", "REQ-SOC-10", "MISSING"),
    ("What I am listening to / What I played recently / My top artists / My playlists", "One setting each: Only me, Friends, Everyone on this server", "Applied within one sync everywhere", "REQ-SOC-06", "MISSING"),
    ("People on other Encore servers can connect with me", "On by default if the Host allows it; off refuses all codes and requests", "docs/13 section 4 level 2", "REQ-SOC-12", "MISSING"),
]))
b.append(h3("S-51 People on this server (built; an owner's screen today)"))
b.append(controls([
    ("The list of people", "Shows every person on the server to an owner; for everyone else, names and pictures only", "A person's profile S-26", "REQ-SOC-02", "PARTIAL"),
    ("Invite someone (menu and dialog)", "Makes a one-use link: a guest, another owner, or someone who can invite; shows a QR; works only at home unless the server has an internet address", "Android share sheet", "REQ-SOC-13", "EXISTS"),
    ("Make owner / Remove from server (with questions)", "Owners only", "Kept as is", "REQ-SOC-13", "EXISTS"),
    ("Invitations: Revoke, Copy link, Share, Close", "Cancels or reuses a pending invitation", "Kept as is", "REQ-SOC-13", "EXISTS"),
    ("Change (a person's role)", "Owners only", "Kept as is", "REQ-SOC-13", "EXISTS"),
]))
b.append(h3("S-53 Friend activity, S-52 Year in Music, S-54 Taste match"))
b.append(controls([
    ("The Friends shelf on Home", "Shows friends who share, with what they are playing; a tap opens the profile", "S-26", "REQ-SOC-08", "PARTIAL"),
    ("Share what I'm listening to (menu item)", "Becomes the setting \"What I am listening to\" (REQ-SOC-06); the menu item stays as a shortcut", "—", "REQ-SOC-08", "EXISTS"),
    ("Year in Music: Top songs, artists, albums, genres, busiest day, longest streak, when you listen, new to you, first and latest", "Kept as is; the person's own only", "—", "REQ-SOC-14", "EXISTS"),
    ("Taste match (later)", "Opt-in on both sides; what two people both like", "—", "REQ-SOC-15", "MISSING"),
]))

b.append(h2("4. Requirements"))
b.append(req("REQ-SOC-01", "Friends are a two-sided link", "MUST", "OWNER",
    "Two people shall become friends only when one asks and the other accepts; either shall be able to end it at any time, and ending it shall stop everything shared between them at once.",
    ("PARTIAL", "(read) the design exists (<code>docs/13</code> section 4, US-72); there is no friend link in the server or the app."),
    "Ask, accept: both lists show the other; remove on one side: the other's list loses the person and their profile content disappears on the next sync.",
    "Test (server rules) + two-account walk.",
    source="The owner, 9 Dec 2026: \"add them as friends\"; <code>docs/13</code> section 4: \"nothing happens until two people <em>both</em> agree\"."))
b.append(req("REQ-SOC-02", "People on my server can be asked in one tap", "SHOULD", "PROPOSAL",
    "A person shall see the other people of their server (name and picture only) and shall be able to ask any of them to be a friend with one tap.",
    ("PARTIAL", "(read) the list of people exists for owners only (S-51)."),
    "A non-owner opens People: sees names and pictures of everyone, nothing else; taps Add friend; the other gets the request within 5 s. The 5 s is the advisor's.",
    "Test + two-phone walk.",
    why="The owner's wish is \"friends on the app, same server or not\". Showing everyone on a server to each other is the advisor's rule, because the people of one server are people the Host chose to invite; it can be switched off by the Host (REQ-SOC-12).",
    reuse="S-51 already lists people; it gains a row action, no new screen."))
b.append(req("REQ-SOC-03", "A friend on another server is added with a code", "MUST", "PROPOSAL",
    "A person shall be able to add a friend on another Encore server by showing a one-time QR code or link and scanning or opening the other's; both shall accept; nobody shall be able to find a person on another server by name, and when a server does not allow it or cannot be reached the screen shall say so in words.",
    ("MISSING", "(read) no code between servers exists."),
    "Two test servers: scan, both accept, both lists show the friend within 10 s; with one server's setting off the screen says \"Your friend's server is not connected to other servers\"; a code used twice or after a day is refused. The one day is the advisor's.",
    "Test (two-server rig) + walk.",
    why="The need is the owner's, 9 Dec 2026: \"friends even if they are in different servers\". The code and its one-day life are the advisor's, from <code>docs/13</code> section 4 (consent at three levels, keys pinned, no directory) and US-72."))
b.append(req("REQ-SOC-04", "The Friends list", "MUST", "PROPOSAL",
    "S-57 shall list requests waiting (with where the person is), then friends (picture, name, and what they are playing only if they share it), shall be searchable by name, and shall open from the local database without waiting for the network.",
    ("MISSING", "(read) the screen does not exist."),
    "With the server stopped, the list opens in under 1 s from the last sync (REQ-NFR-03) and shows a friend of another server as last known; a new request shows within 5 s online.",
    "Test + demonstration.",
    why="Needed for the owner's \"add them as friends\". The layout is Drawing F-1; the numbers are the advisor's."))
b.append(req("REQ-SOC-05", "A person's profile", "MUST", "OWNER",
    "A person's profile shall show their picture and name, how the viewer relates to them (friend, on this server, on another server), and only the content they allow the viewer to see.",
    ("MISSING", "(read) S-26 does not exist."),
    "Open a friend's profile: header and the content set to Friends show; open a person on the same server who is not a friend: header and content set to Everyone on this server show; a stranger on another server is never shown.",
    "Test + walk with three accounts.",
    source="The owner, 9 Dec 2026: \"we can access their profile\", \"i can access a prifile see what they listen to and shit like that\"."))
b.append(req("REQ-SOC-06", "Private content, still visible profile", "MUST", "PROPOSAL",
    "Each person shall have one setting for each of: what I am listening to, what I played recently, my top artists, and, per playlist, who can see it; each shall be Only me, Friends, or Everyone on this server; everything shall start as Only me; the profile's picture and name shall always be shown to people who can reach the person; private content shall be shown as private (a lock), never as if it were absent.",
    ("MISSING", "(read) no visibility setting exists."),
    "A new account: a friend sees picture and name and \"keeps this private\" for every section. Set playlists to Friends: the friend sees them within one sync; set one back: it goes. Never visible to a non-friend in any state. A playlist set to Only me is not returned by any route to anyone but its owner: the test lists every route that can return a playlist, its entries, its picture or its name, and asks each one as a non-friend, a friend and a person on another server.",
    "Test (every route that returns profile content, per role) + walk.",
    why="The owner, 9 Dec 2026: \"profiles can be private like you can still see them just private content, some playlists private others public\". The three levels and the default (Only me) are the advisor's, because a person must never find out afterwards that something was shared."))
b.append(req("REQ-SOC-07", "A friend on another server sees the same as a friend on mine", "MUST", "PROPOSAL",
    "A friend on another server shall see exactly the content set to Friends and nothing else; the content shall be asked of the owner's server with a signed request and shall never include a library, a history or any playlist not set to Friends.",
    ("MISSING", "(read) no server-to-server call exists."),
    "On two test servers: set one playlist to Friends and one to Only me; the friend lists exactly one; remove the friend: the list is refused by the server at once.",
    "Test (two-server rig; route tests).",
    why="The owner wants friends' profiles across servers; <code>docs/13</code> section 4 had said a profile never crosses by itself. D-78 amends that with this rule.",
    reuse="Same signed server-to-server channel as Jam (<code>docs/13</code> section 5); no new channel."))
b.append(req("REQ-SOC-08", "What a friend is listening to", "SHOULD", "PROPOSAL",
    "A friend's profile and the Friends shelf shall show the song a friend is playing now, or played last, only when that friend set \"What I am listening to\" to Friends and has not switched on private listening (REQ-ACC-06); a tap on the song shall play it for the viewer.",
    ("PARTIAL", "(read) the Friends shelf and the share menu item exist and use the older people service; they do not follow the new setting."),
    "A friend with the setting on is shown within 10 s of a song starting; switching it off removes them within 10 s; a friend with it off never appears. The 10 s is the advisor's.",
    "Test + two-phone walk.",
    why="The owner, 9 Dec 2026: \"see what they listen to\". The 10 s is the advisor's.",
    reuse="The Friends shelf (<code>friends_shelf.dart</code>) is kept and re-pointed at the new setting."))
b.append(req("REQ-SOC-09", "Playing a friend's playlist", "SHOULD", "PROPOSAL",
    "A playlist a friend shares shall open read-only as \"by &lt;name&gt;\" with Play, Shuffle and Save a copy; its songs shall play through the viewer's own server and sources; no file shall pass from the friend's server to the viewer's except as the song of a live Jam.",
    ("MISSING", "(read) not built."),
    "Open Sara's Road trip from a phone on another server and press Play: the songs play from the viewer's own server or its sources, with Sara's server switched off; no audio file is requested from Sara's server (its log shows none); \"Save a copy\" creates a playlist of the viewer's own.",
    "Test + walk across two servers.",
    why="<code>docs/13</code> section 5 and decision D-16 already forbid copying files between servers; the read-only page and Save a copy are the advisor's.",
    reuse="S-17 (the playlist screen) in a read-only mode, not a new screen."))
b.append(req("REQ-SOC-10", "A profile picture", "SHOULD", "PROPOSAL",
    "A person shall be able to choose a profile picture from the gallery or the camera and remove it; the server shall keep a square version no larger than 256 px and 100 KB; it shall show on every device and to people who can reach them.",
    ("MISSING", "(read) no picture picker package and no route."),
    "Choose a 12 MB photo: the app shrinks it first, the server stores at most 256 px and 100 KB, it shows on a second phone after the next sync and on a friend's phone within 10 s.",
    "Test + demonstration.",
    why="The need is the owner's (\"i can have a profile picture\"); the numbers are the advisor's. The avatar is a server item of P3-01 (S-28 row).",
    reuse="S-28 already draws the picture row; the circle with a letter stays as the fallback."))
b.append(req("REQ-SOC-11", "Remove and block", "SHOULD", "PROPOSAL",
    "A person shall be able to remove a friend, block a person (who is then hidden and cannot ask again), and, for a person on their own server, report them to the Host.",
    ("MISSING", "(read) not built."),
    "Block a person: their requests are refused silently; they disappear from People; unblocking is in Settings.",
    "Test + walk.",
    why="A friends feature without a way to say no is a risk to the people on a Host's server; the advisor adds it as a SHOULD."))
b.append(req("REQ-SOC-12", "Three levels of consent are kept", "MUST", "CARRIED",
    "Connections between servers shall exist only when the Host has allowed them (off by default, D-69), the person has allowed them for themselves (a setting in the account), and the two people have both agreed to be friends.",
    ("MISSING", "(read) none of the three exists."),
    "With the Host's setting off, no outgoing or incoming server request is made (checked in the server log); with the person's setting off, their codes are refused; with both on, the friend link works.",
    "Test (server) + inspection.",
    source="<code>docs/13</code> section 4, D-69."))
b.append(req("REQ-SOC-13", "Inviting people to a server and managing them is kept", "MUST", "CARRIED",
    "The invitation link and QR for a person who has no account, and the owners' controls to make an owner, change a role, remove a person and revoke an invitation, shall stay as they are built.",
    ("EXISTS", "(read) <code>invite_dialog.dart</code> and <code>people_screen.dart</code>."),
    "The existing tests stay green and the same journeys are walked once on the release candidate.",
    "Walk + existing tests.",
    source="Built in #60 and later; carried unchanged."))
b.append(req("REQ-SOC-14", "Year in Music is kept", "SHOULD", "CARRIED",
    "Year in Music shall stay as built: a person's own listening only, from their own history, including songs played from YouTube.",
    ("EXISTS", "(read) <code>year_screen.dart</code>."),
    "The existing screen with a real year of history; empty, loading and failed states as built.",
    "Walk.",
    source="US-64."))
b.append(req("REQ-SOC-15", "Taste match", "COULD", "CARRIED",
    "Two people who both opt in shall be able to see what they both like; either shall be able to withdraw, and then nothing is shown at once.",
    ("MISSING", "(read) not built."),
    "Both opt in: a shared page shows; one withdraws: both pages go at once; one never opted in: nothing is shown to anyone.",
    "Test + walk.",
    source="US-65; later by the plan."))
b.append(req("REQ-SOC-16", "Not every item is a song", "SHOULD", "OWNER",
    "A profile, a shared playlist and a friend's activity shall not assume that every item is a song, so that audiobooks and podcasts can be added later without redesign.",
    ("UNKNOWN", "not audited (AN-1)."),
    "Inspection of the profile and playlist data shapes against a podcast episode fixture: it can be listed and shown with a different label.",
    "Inspection.",
    source="The owner, 9 Dec 2026: \"maybe in the future we can have audiobooks or podcasts or idk\". The same rule is in REQ-NFR-43."))

import asbuilt
b.append(cards_new.soc_cards())
b.append(asbuilt.kept_card("SOC", 17, "friends, profile and social screens"))
import holes
b.append(holes.SOC)
b.append(h2("5. State table"))
b.append(states([
    ("Friends: empty", "\"Add a friend\" with one sentence on what friends can do", "REQ-SOC-04", "F-5"),
    ("Friends: loaded", "F-1", "REQ-SOC-04", "F-1"),
    ("Friends: offline", "the last known list; a note that it is from the last sync", "REQ-SOC-04, REQ-NFR-15", "F-6"),
    ("A friend's server cannot be reached", "the friend stays in the list; \"Mia's server cannot be reached\" on their profile; nothing is lost", "REQ-SOC-07", "F-7"),
    ("Add a friend: waiting, accepted, refused, expired", "one line each, with what to do next", "REQ-SOC-03", "F-8"),
    ("Profile: a friend", "F-2", "REQ-SOC-05, 06", "F-2"),
    ("Profile: someone on this server who is not a friend", "picture, name, Add friend, and content set to Everyone", "REQ-SOC-02, 06", "F-9"),
    ("Profile: everything private", "picture, name, locks, the sentence of F-2 pin 6", "REQ-SOC-06", "F-2"),
    ("Profile: loading / failed", "header from the local database at once; sections as grey rows; one sentence and Retry on failure", "REQ-SOC-05", "F-10"),
    ("The Host switched connections between servers off", "\"This server only\" in Add a friend, with who can change that", "REQ-SOC-12", "F-11"),
    ("Mute a friend: the sheet; the list of muted friends", "three durations; who is muted and until when, with Unmute; invitations from a muted friend wait quietly", "REQ-SOC-18, 19", "F-12, F-13"),
]))

b.append(h2("6. Test cases owed"))
b.append(tests([
    ("TC-SOC-01 to 04", "REQ-SOC-01 to 04", "Server rules tests; two-account walk on one server; a two-server rig with two test servers"),
    ("TC-SOC-05, 06", "REQ-SOC-05, 06", "Route tests of every profile route per role (owner, friend, same-server person, stranger); three-account walk"),
    ("TC-SOC-07", "REQ-SOC-07", "Two-server rig: signed requests, the refused list after removal, the log shows no request when the setting is off"),
    ("TC-SOC-08, 09", "REQ-SOC-08, 09", "Two-phone walk; songs played through the viewer's own server"),
    ("TC-SOC-10", "REQ-SOC-10", "Widget test of the picker, server test of the size limits, walk with a 12 MB photo"),
    ("TC-SOC-11, 12", "REQ-SOC-11, 12", "Walk; server log inspection"),
    ("TC-SOC-13, 14", "REQ-SOC-13, 14", "Existing tests plus one walk on the release candidate"),
    ("TC-SOC-15, 16", "REQ-SOC-15, 16", "Later; inspection against a podcast fixture"),
    ("TC-SOC-18, 19", "REQ-SOC-18, 19", "Server rules test of the mute clock and of its being per person on every device + two-phone walk"),
    ("TC-SOC-20", "REQ-SOC-20", "Two-server rig plus a third server"),
]))

b.append(asbuilt.appendix("SOC", "".join(b), "REQ-SOC-17"))
page("req-soc.html", "Friends, profiles and social (REQ-SOC)", "Friends and social",
     "Friends, profiles and what is private",
     "Friends on this server and on other servers, a person's profile, what is public and what is private, a profile picture, what friends are listening to, and the invitations that use them. Written from the owner's words of 9 Dec 2026 and the existing design of friends across servers (<code>docs/13</code>).",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Screens: <code>S-26</code> profile, <code>S-51</code> people, <code>S-52</code> Year in Music, <code>S-53</code> friend activity, <code>S-54</code> taste match, <code>S-57</code> friends, <code>S-58</code> add a friend, and the privacy rows of <code>S-28</code> (owned by ACC). Code read on <code>main</code> 935cef1a; \"Today\" means read in the code, not walked.",
     "".join(b))
print("soc written")
