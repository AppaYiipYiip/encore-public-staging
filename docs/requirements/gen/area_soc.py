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
b.append(table(["Wish", "As built (read in the code, not walked)"], [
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
    K("＋ (top right)", "Z3", "Opens Add a friend (drawing F-1)", "I", "S-58", "REQ-SOC-03", "MISSING"),
    K("\"Add a friend\"", "Z4", "A button at the foot of the list (drawing F-1); opens Add a friend", "I", "S-58", "REQ-SOC-03", "MISSING"),
    K("A request: ✓ and ✕", "Z5", "The two marks at the end of a request's row (F-1): accept or decline; accepting makes the link on both servers", "S", "The friend moves to the list; the sender is told", "REQ-SOC-04", "MISSING"),
    K("Search your friends", "Z4", "A field under the title (F-1); narrows the list as the person types (names only; works offline)", "L", "The list", "REQ-SOC-04", "MISSING"),
    K("A friend's row", "Z4", "Opens the friend's profile", "I", "S-26", "REQ-SOC-05", "MISSING"),
    K("A friend's ⋮", "Z5", "The three dots at the end of a friend's row (F-1): Remove friend; Block; Mute (5 minutes, an hour, for good)", "I", "A question before Remove; Block hides them and refuses requests; Mute opens a sheet of three durations and keeps their invitations quiet", "REQ-SOC-11, 18, 19", "MISSING"),
    K("\"Who can see what\"", "Z4", "A text link under the list (F-1); opens the profile's visibility settings", "I", "S-28 (privacy rows)", "REQ-SOC-06", "MISSING"),
]))
b.append(h3("S-58 Add a friend (new)"))
b.append(controls([
    K("The QR code", "Z4", "A code in the middle of the page (drawing F-3): shows a one-time code for a friend to scan", "S", "Valid until used or one day (advisor's number)", "REQ-SOC-03", "MISSING"),
    K("Copy link / Share link", "Z4", "Two text actions under the code (F-3): the same code as a link a friend opens on their phone (the app, or a page that says how to get it)", "I", "Android share sheet", "REQ-SOC-03", "MISSING"),
    K("Scan a friend's code", "Z4", "A button under the actions (F-3); opens the camera; on success shows \"Ask Nina?\" then sends the request", "L the camera; S the request", "A waiting state on S-57", "REQ-SOC-03", "MISSING"),
    K("The sentence about servers", "Z4", "A card at the foot of the page (F-3); says in words when a friend's server does not allow connections or cannot be reached; it is not a control", "I", "—", "REQ-SOC-03, 12", "MISSING"),
]))
b.append(h3("S-26 A person's profile (new)"))
b.append(controls([
    K("Picture and name", "Z4", "The hero of the page (drawing F-2): shown always to people who can reach you", "I", "Tapping the picture shows it larger", "REQ-SOC-05", "MISSING"),
    K("\"Friends ✓\" / \"Add friend\"", "Z4", "A chip under the name (F-2): a friend shows ✓ and a menu; a person on this server who is not a friend shows Add friend", "S", "S-57 / a request", "REQ-SOC-02", "MISSING"),
    K("Invite to a Jam", "Z4", "A chip beside the first one (F-2); only while the viewer is in a Jam: invites this friend", "S", "S-59", "REQ-JAM-18", "MISSING"),
    K("Listening now", "Z4", "A row under the heading (F-2): the song, or nothing when it is private or they are not playing; a tap plays that song for the viewer", "S within 2 s at home", "The player", "REQ-SOC-08", "MISSING"),
    K("A shared playlist", "Z4", "A row under Playlists (F-2): opens it read-only, marked \"by Sara\": Play, Shuffle, Save a copy", "I", "S-17 (read-only)", "REQ-SOC-09", "MISSING"),
    K("A private playlist", "Z4", "A greyed row with a lock (F-2): \"Only Sara can see it\"; nothing to open (decided: listed with a lock, so the viewer knows it exists)", "I", "—", "REQ-SOC-06", "MISSING"),
    K("⋮", "Z3", "The three dots at the top right of the page (F-2): Remove friend, Block, Report to the Host (a person on this server only)", "I", "Questions before each", "REQ-SOC-11", "MISSING"),
]))
b.append(h3("S-28 Your account / edit profile: the picture and privacy rows (the screen belongs to ACC)"))
b.append(controls([
    K("Change picture", "Z4", "A text action under the avatar (drawing F-4): gallery or camera; the picture is cropped square, shrunk and kept by your server", "L the picker opens on the phone; the upload then asks the server", "The avatar updates on every device and for friends", "REQ-SOC-10", "MISSING"),
    K("Remove picture", "Z4", "A text action beside it (F-4): back to the letter in a circle", "S", "—", "REQ-SOC-10", "MISSING"),
    K("What I am listening to / What I played recently / My top artists / My playlists", "Z4", "Four rows with their value at the end (F-4); each opens a choice of Only me, Friends, Everyone on this server", "S", "Applied within one sync everywhere", "REQ-SOC-06", "MISSING"),
    K("People on other Encore servers can connect with me", "Z4", "A card at the foot of the page (F-4) with an on or off setting; on by default if the Host allows it; off refuses all codes and requests", "S", "docs/13 section 4 level 2", "REQ-SOC-12", "MISSING"),
]))
b.append(h3("S-51 People on this server (built; an owner's screen today)"))
b.append(controls([
    K("The list of people", "Z4", "(read from the code) shows every person on the server to an owner; for everyone else, names and pictures only", "S", "A person's profile S-26", "REQ-SOC-02", "PARTIAL"),
    K("Invite someone (menu and dialog)", "Z4", "(read from the code) the first row of the page opens a dialog: makes a one-use link for a guest, another owner, or someone who can invite; shows a QR; works only at home unless the server has an internet address. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: People, Invite someone, A guest, Create invitation link gave a dialog with the roles, the choice shown was A guest or Another owner (the row’s third role, someone who can invite, was not offered in this dialog), the link valid until 18 Dec for one person, a home-Wi-Fi-only warning with the Tailscale hint, Close, Copy link and Share (<code>design-captures/S-51/invite-choose-role.png</code>, <code>design-captures/S-51/invite-made.png</code>).", "S", "Android share sheet", "REQ-SOC-13", "PARTIAL"),
    K("Make owner / Remove from server (with questions)", "Z5", "(read from the code) items of the menu at the end of a person's row; each asks a question first (dialogs); owners only. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the menu at the end of sara’s row lists Owner, Can invite, Guest and Remove from server, but choosing a role does nothing (the phone’s PUT is answered 404, see Change (a person’s role) and F-19); Remove from server was not pressed, because it would remove the rig’s second account (<code>design-captures/S-73/person-menu.png</code>, <code>design-captures/S-73/change-role-result.png</code>).", "S", "Kept as is", "REQ-SOC-13", "PARTIAL"),
    K("Invitations: Revoke, Copy link, Share, Close", "Z11", "(read from the code) buttons of the invitation dialog; cancels or reuses a pending invitation. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the link opened in a desktop browser as “Join Maple Street, Invited by Riley Park”; after Revoke the row said Revoked at once and the same link showed “This invitation did not open” (<code>design-captures/S-51/invite-made.png</code>, <code>design-captures/S-51/revoked-at-once.png</code>, <code>design-captures/W-05/valid-360.png</code>, <code>design-captures/W-05/revoked-360.png</code>).", "S", "Kept as is", "REQ-SOC-13", "EXISTS"),
    K("Change (a person's role)", "Z5", "(read from the code) the checked role items of the same menu (\"Change <name>\"); owners only. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: Can invite did nothing and said nothing, twice, and sara stayed Guest: the phone sends PUT /people/sara and the server answers 404 “That does not exist (any more)” because it has only PATCH and two roles (F-19; <code>design-captures/S-73/person-menu.png</code>, <code>design-captures/S-73/change-role-result.png</code>, <code>gen/rig/api.py</code>); the 404 for the phone’s own tap is the server log line quoted in F-19, and the rig’s own API call gave the same answer.", "S", "Kept as is", "REQ-SOC-13", "WRONG"),
]))
b.append(h3("S-53 Friend activity, S-52 Year in Music, S-54 Taste match"))
b.append(controls([
    K("The Friends shelf on Home", "Z4", "Shows friends who share, with what they are playing; a tap opens the profile; drawing B-1", "S", "S-26", "REQ-SOC-08", "PARTIAL"),
    K("Share what I'm listening to (menu item)", "Z4", "(read from the code) a switch on the page Privacy &amp; your music, not a menu item, and shown only when the server can show it to friends; picture S-72 of an Encore server has no such switch. Becomes the setting \"What I am listening to\" (REQ-SOC-06)", "S", "—", "REQ-SOC-08", "PARTIAL"),
    K("Year in Music: Top songs, artists, albums, genres, busiest day, longest streak, when you listen, new to you, first and latest", "Z4", "The period chips under the title and the lists below them (picture S-52 is a plain list); counted on the phone from the history. The figures stay the person's own; their look becomes the cards of REQ-SOC-22", "L", "—", "REQ-SOC-14, 21, 22", "PARTIAL"),
]))
import holes
b.append(h3("Year in Music as built, a friend's card and Taste match, drawn (10 Dec 2026)"))
b.append(p("<strong>Year in Music as built (S-52)</strong> is drawn from the picture of the app and <code>year_screen.dart</code>: four states (YM-1 to YM-4), none walked here. <strong>Friend activity (S-53) as a page and Taste match (S-54) have no screen in the app</strong>; the friend's card on the shelf is read from the code (FA-1) and Taste match is the old drawing's words drawn again as PROPOSAL, later and COULD (REQ-SOC-15). The old drawings stay as history until the owner approves this page (D-77)."))
b.append(holes.YM_FRAMES)
b.append(holes.FA_FRAMES)
b.append(holes.TM_FRAMES)
b.append(holes.SOC_P3_CONTROLS)


# ---------------------------------------------------------------- Year in Music as cards (D-82)
def _segs(n, on, pinhtml=""):
    return ('<div style="display:flex;gap:3px;position:relative">' + pinhtml + "".join(
        f'<div style="flex:1;height:3px;border-radius:2px;background:{"#fff" if i < on else "rgba(255,255,255,.3)"}"></div>' for i in range(n)) + '</div>')


def _top(pinhtml=""):
    return ('<div style="display:flex;justify-content:space-between;align-items:center;margin-top:12px">'
            '<span style="font-size:11px;font-weight:600;letter-spacing:.22em;opacity:.7">2026</span>'
            f'<span style="font-size:15px;line-height:1;position:relative">{pinhtml}×</span></div>')


def _card(i, a, b, inner, segpin="", xpin=""):
    """One full-bleed card: the same grid on all ten, one hue each, white text."""
    return ('<div style="height:640px;background:linear-gradient(168deg,' + a + ',' + b + ');color:#fff;'
            'padding:14px 24px 24px;box-sizing:border-box;position:relative;overflow:hidden">'
            + _segs(10, i, segpin) + _top(xpin) + "".join(inner) + '</div>')


def _body(mt, *inner):
    return f'<div style="margin-top:{mt}px">' + "".join(inner) + '</div>'


def _label(t):
    return f'<div style="font-size:11px;font-weight:700;letter-spacing:.2em;text-transform:uppercase;opacity:.7">{t}</div>'


def _hero(t, size=96):
    return f'<div style="font-size:{size}px;font-weight:900;line-height:.95;letter-spacing:-.03em;margin-top:8px">{t}</div>'


def _sub(t):
    return f'<div style="font-size:15px;font-weight:500;line-height:1.35;opacity:.8;margin-top:8px">{t}</div>'


def _tile(size, tint=.22, radius=14):
    return f'<div style="width:{size}px;height:{size}px;border-radius:{radius}px;background:rgba(255,255,255,{tint});flex:none"></div>'


def _lrow(rank, name, sub, tint=.22, last=False):
    return ('<div style="display:flex;align-items:center;gap:10px;padding:8px 0;'
            + ('' if last else 'border-bottom:1px solid rgba(255,255,255,.15)') + '">'
            f'<span style="width:24px;flex:none;font-size:22px;font-weight:300;opacity:.75;text-align:right">{rank}</span>'
            + _tile(30, tint, 6) +
            '<span style="flex:1;min-width:0">'
            f'<span style="display:block;font-size:18px;font-weight:700;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{name}</span>'
            f'<span style="display:block;font-size:13px;opacity:.65;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{sub}</span>'
            '</span></div>')


def _songrow(when, name, sub, tint=.22, last=False):
    return ('<div style="display:flex;align-items:center;gap:10px;padding:10px 0;'
            + ('' if last else 'border-bottom:1px solid rgba(255,255,255,.15)') + '">'
            + _tile(30, tint, 6) +
            '<span style="flex:1;min-width:0">'
            f'<span style="display:block;font-size:10px;letter-spacing:.16em;text-transform:uppercase;opacity:.6">{when}</span>'
            f'<span style="display:block;font-size:18px;font-weight:700;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{name}</span>'
            f'<span style="display:block;font-size:13px;opacity:.65;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{sub}</span>'
            '</span></div>')


def _bars(vals, height=96, gap=3, full=None):
    full = full or (lambda i: True)
    return ('<div style="display:flex;align-items:flex-end;gap:' + str(gap) + 'px;height:' + str(height) + 'px">'
            + "".join(f'<div style="flex:1;height:{v}px;border-radius:2px 2px 0 0;background:rgba(255,255,255,{".9" if full(i) else ".35"})"></div>' for i, v in enumerate(vals))
            + '</div>')


def _pill(txt, solid=True, pinhtml=""):
    st = 'background:#fff;color:#181818' if solid else 'border:1px solid #fff;color:#fff'
    return f'<span style="display:inline-flex;align-items:center;{st};border-radius:999px;padding:10px 18px;font-size:14px;font-weight:800;position:relative">{pinhtml}{txt}</span>'


def _actions(*inner):
    return '<div style="position:absolute;left:24px;right:24px;bottom:24px">' + "".join(inner) + '</div>'


# Ten cards, in the order of REQ-SOC-22, one hue each as if taken from a cover.
y1 = phone(_card(1, "#0c3527", "#175842", [
    '<div style="display:flex;gap:6px;margin-top:12px;position:relative">'
    + '<span style="background:#fff;color:#0c3527;border-radius:999px;padding:5px 9px;font-size:10px;font-weight:800;white-space:nowrap">This month</span>'
    + '<span style="border:1px solid rgba(255,255,255,.45);border-radius:999px;padding:5px 9px;font-size:10px;font-weight:700;white-space:nowrap">This year</span>'
    + '<span style="border:1px solid rgba(255,255,255,.45);border-radius:999px;padding:5px 9px;font-size:10px;font-weight:700;white-space:nowrap;position:relative">All time' + pin(3, "right:-24px;top:-2px") + '</span></div>',
    _body(128,
        _label("You listened for"),
        _hero('42<span style="font-size:24px;font-weight:800;letter-spacing:0;margin-left:6px;opacity:.85">min</span>'),
        _sub("12 plays · 3 songs · 3 artists"),
        '<div style="display:flex;gap:8px;margin-top:32px">' + "".join(_tile(55, .14 + i * .05, 12) for i in range(4)) + '</div>'),
    '<div style="position:absolute;left:24px;right:24px;bottom:24px;font-size:12px;font-weight:600;opacity:.7">Tap the right side to begin →</div>',
], segpin=pin(1, "right:0;top:-14px"), xpin=pin(2, "right:16px;top:-6px")))
y2 = phone(_card(2, "#2a1650", "#4a2a80", [
    _body(168,
        _label("Your top song"),
        '<div style="margin-top:16px">' + _tile(96, .2) + '</div>',
        _hero("Dawn Signal", 36),
        _sub("Marlow Park · 6 plays")),
    _actions('<div style="display:flex;gap:10px">' + _pill("Play", pinhtml=pin(4, "right:-10px;top:-10px")) + '</div>'),
]))
y3 = phone(_card(3, "#4a2a08", "#7a4a12", [
    _body(168,
        _label("Your top artist"),
        '<div style="margin-top:16px">' + _tile(96, .2) + '</div>',
        _hero("Marlow Park", 38),
        _sub("22 minutes · 6 plays")),
]))
albums = [("Slow Light", "Marlow Park · 9 plays"), ("Paper Moon", "Nina · 7 plays"),
          ("Salt Wind", "Sara · 6 plays"), ("Riverbend", "Karim · 5 plays"), ("A Small Hour", "Mia · 4 plays")]
y4 = phone(_card(4, "#0e2a4d", "#1d4a7a", [
    _body(168,
        _label("Your top five albums"),
        '<div style="margin-top:12px">' + "".join(_lrow(i + 1, n, s, .14 + i * .04, last=(i == 4)) for i, (n, s) in enumerate(albums)) + '</div>'),
]))
y5 = phone(_card(5, "#4a1030", "#7a1d52", [
    _body(168,
        _label("Your top genres"),
        _hero("Indie folk", 36),
        _sub("38% of what you played"),
        '<div style="display:flex;height:12px;border-radius:6px;overflow:hidden;margin-top:32px">'
        + "".join(f'<div style="width:{w}%;background:rgba(255,255,255,{o})"></div>' for w, o in ((38, .95), (26, .7), (20, .5), (16, .32))) + '</div>',
        '<div style="margin-top:14px;font-size:13px;opacity:.8;line-height:1.9">Indie folk 38%<br>Electronic 26%<br>Jazz 20%<br>Ambient 16%</div>'),
]))
hours = (4, 3, 3, 5, 8, 14, 22, 18, 10, 8, 20, 40, 72, 96, 60, 34, 18, 12, 8, 26, 44, 30, 16, 8)
y6 = phone(_card(6, "#073a3a", "#0f5f5c", [
    _body(168,
        _label("Your listener type"),
        _hero("Night Owl", 40),
        _sub("42% of your listening was between 10 pm and 4 am"),
        '<div style="margin-top:32px">' + _bars(hours, 96, 3, lambda i: i >= 22 or i < 4) + '</div>',
        '<div style="display:flex;justify-content:space-between;font-size:10px;opacity:.6;margin-top:6px"><span>12 am</span><span>6 am</span><span>12 pm</span><span>6 pm</span></div>'),
]))
y7 = phone(_card(7, "#4a1e08", "#7a3612", [
    _body(168,
        _label("Your busiest day"),
        _hero("Friday", 40),
        _sub("38 plays · your longest streak: 12 days"),
        '<div style="margin-top:32px">' + _bars((26, 39, 33, 54, 72, 48, 30), 72, 8, lambda i: i == 4) + '</div>',
        '<div style="display:flex;gap:8px;margin-top:6px;font-size:10px;opacity:.6">'
        + "".join(f'<span style="flex:1;text-align:center">{d}</span>' for d in "MTWTFSS") + '</div>'),
]))
y8 = phone(_card(8, "#1a1a4d", "#2f2f7a", [
    _body(168,
        _label("New to you"),
        _hero("18"),
        _sub("songs you had never played before"),
        '<div style="display:flex;gap:8px;margin-top:32px">' + "".join(_tile(42, .12 + i * .05, 10) for i in range(5)) + '</div>'),
]))
y9 = phone(_card(9, "#4a1220", "#7a2038", [
    _body(168,
        _label("Your first and latest"),
        _hero('352<span style="font-size:24px;font-weight:800;letter-spacing:0;margin-left:6px;opacity:.85">days</span>', 64),
        _sub("between your first song and your latest"),
        '<div style="margin-top:16px">'
        + _songrow("First · 1 Jan", "Dawn Signal", "Marlow Park", .16)
        + _songrow("Latest · 19 Dec", "Paper Moon", "Nina", .26, last=True) + '</div>'),
]))
y10 = phone(_card(10, "#1e2430", "#333d4d", [
    _body(168,
        _label("Your 2026"),
        '<div style="margin-top:16px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);border-radius:16px;padding:18px;height:212px;box-sizing:border-box">'
        '<div style="font-size:10px;letter-spacing:.18em;text-transform:uppercase;opacity:.6">My year in music</div>'
        '<div style="font-size:44px;font-weight:900;line-height:1;margin-top:8px">42<span style="font-size:15px;font-weight:700;margin-left:4px;opacity:.8">minutes</span></div>'
        '<div style="border-top:1px solid rgba(255,255,255,.15);margin-top:12px;padding-top:10px;font-size:15px;font-weight:700">Dawn Signal</div>'
        '<div style="font-size:13px;opacity:.65">your top song · Marlow Park</div>'
        '<div style="font-size:15px;font-weight:700;margin-top:8px">Night Owl</div>'
        '<div style="font-size:13px;opacity:.65">your listener type</div></div>'),
    _actions('<div style="display:inline-block">'
             '<div style="display:flex;gap:10px">' + _pill("Share image", pinhtml=pin(5, "right:-8px;top:-10px")) + _pill("Save", False, pin(6, "right:-8px;top:-10px")) + '</div>'
             '<div style="text-align:center;margin-top:14px;font-size:13px;font-weight:700"><span style="position:relative">Done' + pin(7, "right:-22px;top:-2px") + '</span></div>'
             '</div>'),
]))
b.append(h3("Year in Music as ten cards (new, D-82)"))
b.append(p("Every card REQ-SOC-22 names, in its order, one idea each. The hue of each card stands for a colour taken from a cover; the tiles are plain squares, never letters or real covers. Sketches of a design that does not exist yet, not the app's look (D-87)."))
b.append(redraw_status("a plain scrolling list page (read 20 Dec 2026; <code>app/lib/features/year/year_screen.dart</code>, captures <code>docs/requirements/design-captures/S-52/</code>)", "the owner called it ugly (20 Dec 2026); drawings SOC-D1 to SOC-D10 are the proposal", "D-90"))
b.append(D87_NOTE + '<div class="frames">\n' + "\n".join([
    figure(y1, "<b>Drawing SOC-D1 · The year and the minutes (S-52).</b> The first card, opened from the Home card.", [
        (1, "A progress bar with one segment per card; a card never advances by itself. <em>REQ-SOC-22</em>"),
        (2, "× leaves Year in Music and returns to Home. <em>REQ-SOC-22</em>"),
        (3, "The three periods stay; only the person's own listening is used. <em>REQ-SOC-14, 22</em>")]),
    figure(y2, "<b>Drawing SOC-D2 · The top song.</b> One idea, a cover tile and a Play.", [
        (4, "Play plays the whole song, never a 30-second clip (D-64). <em>REQ-SOC-22</em>")]),
    figure(y3, "<b>Drawing SOC-D3 · The top artist.</b>", []),
    figure(y4, "<b>Drawing SOC-D4 · The top five albums.</b>", []),
    figure(y5, "<b>Drawing SOC-D5 · The top genres.</b> The mix as one bar.", []),
]) + "\n</div>\n" + '<div class="frames">\n' + "\n".join([
    figure(y6, "<b>Drawing SOC-D6 · The listener type and the hours.</b>", []),
    figure(y7, "<b>Drawing SOC-D7 · The busiest day and the longest streak.</b>", []),
    figure(y8, "<b>Drawing SOC-D8 · New to you.</b>", []),
    figure(y9, "<b>Drawing SOC-D9 · The first and the latest song.</b>", []),
    figure(y10, "<b>Drawing SOC-D10 · The closing card.</b> One summary tile to share.", [
        (5, "The image is made on the phone and holds only the year and the person's own figures: no server address, no account name, nobody else. <em>REQ-SOC-22</em>"),
        (6, "Save keeps the image on the phone. <em>REQ-SOC-22</em>"),
        (7, "Done closes the sequence. <em>REQ-SOC-22</em>")]),
]) + "\n</div>\n")
b.append(controls([
    K("Close (×, top right)", "Z3", "Leaves Year in Music and returns to Home", "I", "Home", "REQ-SOC-22", "MISSING"),
    K("The progress bar (one segment per card)", "Z2", "Shows where the person is; it is not pressed", "I", "—", "REQ-SOC-22", "MISSING"),
    K("Tap the right side of a card / the left side", "Z4", "Next card / previous card; a swipe does the same; a card never advances by itself", "I", "The next or previous card", "REQ-SOC-22", "MISSING"),
    K("Hold a card", "Z4", "Holds still while pressed and shows nothing new", "I", "—", "REQ-SOC-22", "MISSING"),
    K("The period (This month, the year, All time) on the first card", "Z4", "Changes the figures; each period is computed on the phone from the history", "L", "The same cards", "REQ-SOC-22", "MISSING"),
    K("Play (a card's song)", "Z6", "Plays the whole song and shows the mini player", "S within 2 s at home unless downloaded", "S-31", "REQ-SOC-22", "MISSING"),
    K("Share image (closing card)", "Z6", "Makes one image on the phone and opens the system's sharing", "L the image in under 1 s", "System share", "REQ-SOC-22", "MISSING"),
    K("Save (closing card)", "Z6", "Keeps the image on the phone and says where", "L", "—", "REQ-SOC-22", "MISSING"),
    K("Done (closing card)", "Z4", "A plain action under Share and Save (drawing SOC-D10); closes the sequence", "I", "Home", "REQ-SOC-22", "MISSING"),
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
b.append(req("REQ-SOC-13", "An invitation brings one person in, as drawn", "MUST", "CARRIED",
    "An owner shall be able to make a one-person invitation that works once for seven days, choose what the person becomes (someone who listens, or another owner), copy or share its link and show its QR, see the open invitations and revoke one; the link shall open a page that names the server and who invited, offers to open the app and says how to get it, and the invited person shall choose their own name and password in the app; a used, expired, revoked or unknown code shall show one identical page; and when the link works only at home, the screen shall say so in one line and lead to the away-from-home setup.",
    ("PARTIAL", "(read 22 Dec 2026 on <code>main</code> 682711b6; walked 10-11 Dec 2026 on the rig, build 183) <b>The path works end to end:</b> an owner makes a one-person invitation valid seven days, the server keeps only its hash, lists it and revokes it (<code>accounts.py:33</code>, <code>:429</code> to <code>:483</code>; <code>routes/people.py:82</code> to <code>:99</code>); the link is made with an internet address when the server has one and carries the server's key (<code>encore_people.dart:30</code> to <code>:60</code>), and the join screen proves the key before a password is sent (<code>join_screen.dart:87</code> to <code>:103</code>); the browser page names the server and the inviter, offers Open in Encore, how to get the app, the link and the end date, and every dead code gets one identical page (<code>join_page.py:90</code>, <code>:119</code> to <code>:163</code>; <code>routes/people.py:231</code> to <code>:254</code>); the join makes the account, the person and a device together, or nothing (<code>accounts.py:517</code> to <code>:559</code>), and the inviter gets one bell entry. Walked: the link opened in a browser as “Join Maple Street, Invited by Riley Park”, and after Revoke the same link showed “This invitation did not open” (<code>gen/rig/verdicts-2026-12-10.json</code>; <code>design-captures/W-05/valid-360.png</code>, <code>revoked-360.png</code>). <b>Not as drawn:</b> the app shows a stacked Material dialog, its QR below all the text and its three actions one per row, with two paragraphs about Tailscale (<code>invite_dialog.dart:106</code>, <code>:174</code> to <code>:221</code>, <code>:226</code>, <code>:264</code> to <code>:299</code>): F-31 of the real-phone walk (20 Dec 2026, build 162) says the design set draws a page with the QR inside the card and Copy link and Share side by side, and suggests one short line for the home-only case linked to the away-from-home setup (<code>gen/rig/measurements/2026-12-20-real-phone-findings.txt</code>). The role choice is A guest or Another owner on an Encore server (<code>invite_dialog.dart:118</code> to <code>:147</code>), stored as member or owner (<code>accounts.py:431</code>)."),
    "Two phones and a test server with an address that works away from home. (1) An owner makes an invitation as A guest: S-51's invitation page opens with the QR inside the card and Copy link and Share side by side; Share hands the link to the phone's share sheet. (2) The invited phone opens the link: the join screen names the inviter and the server, asks a name and a password once, and lands on Home; the owner's list shows it used by that person; the same link again shows the one dead page. (3) Another invitation is revoked before it is used: its link shows the same dead page at once. (4) An invitation made as Another owner gives that person the owner section (People on Your server). (5) With the server reachable only at home, the invitation page says it in one line and Set up away from home opens the admin page at Away from home. (6) From one address, more than 20 checks or 10 joins in a minute are refused with “Too many tries. Wait a moment and try again.” (the limits at <code>routes/people.py:56</code>, <code>:105</code>).",
    "A two-phone walk on the release candidate (the page, the join, revoke, the dead page, the home-only line, the owner role) + server route tests (one use, seven days, revoke, the two limits, the dead page identical and naming nothing), <code>TC-SOC-13</code>.",
    source="<code>docs/32</code> sections 2, 3 and 8 (the states of an invitation, joining, the limits); the page is the design set's S-51 (<code>docs/design/directions/screens-player-together-and-more.html</code>); the owner's third threshold is inviting a friend (P3-24, <code>docs/08</code>).",
    why="A friend cannot use the server without an invitation: it is the one way in, and the link is the only thing they are sent. The owner called the dialog ugly (20 Dec 2026), so the card asks for the page the design set draws, not for today's dialog.",
    reuse="The existing routes (<code>POST/GET /invites</code>, <code>DELETE /invites/{id}</code>, <code>GET /invites/check</code>, <code>POST /auth/join</code>) and the browser page; the app's join screen and key check; S-51's design."))
b.append(req("REQ-SOC-14", "Year in Music keeps its figures and its privacy rule", "SHOULD", "CARRIED",
    "Year in Music shall keep what it counts and whose it is: a person's own listening only, from their own history, including songs played from YouTube; how it looks is REQ-SOC-21 and 22.",
    ("EXISTS", "(read) <code>year_screen.dart</code>."),
    "The existing screen with a real year of history; empty, loading and failed states as built.",
    "Walk.",
    source="US-64."))

b.append(req("REQ-SOC-21", "Year in Music is designed as an experience, not a list", "MUST", "OWNER",
    "Year in Music shall be a designed, visually appealing experience in the manner of Spotify's yearly recap, not a list of figures: full-screen cards one after another, each with one idea, big type and colour taken from the person's own covers.",
    ("PARTIAL", "BUILT TODAY as a plain list the owner calls ugly (20 Dec 2026); the ten-card redraw SOC-D1 to SOC-D10 is NOT BUILT YET. (read, picture S-52) built as one scrolling list with the figures under plain headings; the Home card announces it; no cards, no motion, nothing to share; the covers in the picture are the test library's made-up tiles. The figures themselves are right and kept."),
    "The owner, looking at the drawings SOC-D1 to D4 and then at the built cards on the rig, does not name anything that looks unfinished; the person's own figures are the same on the cards as in the old list.",
    "The owner's review at the area's approval, <code>TC-SOC-21</code>.",
    source="The owner (D-82): \"your year in music not yet designed ?\". Spotify's own recap is \"bigger than ever with more layers, stories, and connection\" (R-44, press summary of the newsroom)."))
b.append(req("REQ-SOC-22", "The cards, how they move, and what they share", "SHOULD", "PROPOSAL",
    "The cards shall be: (1) the year and the minutes listened; (2) the top song with its cover; (3) the top artist; (4) the top five albums; (5) the top genres; (6) the listener type with the hours chart; (7) the busiest day and the longest streak; (8) new to you; (9) the first and latest song of the year; (10) a closing card with Share. A tap on the right side or a swipe goes to the next card, the left side goes back, a hold keeps it still, × leaves; <b>a card never advances by itself</b>; the three periods (this month, the year, all time) stay; only the person's own listening is used and no friend is named (REQ-SOC-14); a card with a song has a Play button that plays the <b>whole song</b>, never a 30-second clip (D-64); a card can be shared as an image made on the phone that holds the year, the person's own figures and covers (or the generated tiles of REQ-VIS-03) and <b>never</b> a server address, an account name or another person's data; with Android's remove-animations on, cards change without movement; with TalkBack on, each card reads its figures as one sentence and still does not advance by itself.",
    ("MISSING", "BUILT TODAY as a plain list the owner calls ugly (20 Dec 2026); the ten-card redraw SOC-D1 to SOC-D10 is NOT BUILT YET. (read) the built page has the figures of cards 1 to 9 as list sections (<code>year_screen.dart</code>); no card view, no share, no reduced-motion handling (<code>disableAnimations</code> is not used anywhere in <code>app/lib</code>)."),
    "TC-SOC-22: with 500 plays all ten cards appear and their figures equal the old list's; a card shares an image of 1080 by 1350 pixels whose metadata and pixels hold no address and no name but the person's chosen display name; Play plays the whole song (the no-preview test stays green); with animations removed nothing moves; with TalkBack on a card is read whole and does not advance by itself.",
    "A walk on the rig, a golden picture per card, a read of the shared image's metadata, <code>TC-SOC-22</code>.",
    why="The cards, the sequence and the no-auto-advance rule are the advisor's (a screen that moves on its own cannot be read by everybody, REQ-NFR-27); the share image carries nothing private because a shared picture is outside anyone's control (P3-34 spirit). Spotify's recap also has a quiz, a race of the top artists, a listening age, listening styles (\"clubs\") and a party that compares friends (<a href=\"08-research.html#R-44\">R-44</a>, press summary): the quiz and the artist race may come later as COULD; the age is left out (press called it divisive) and clubs and the party are the Taste match (S-54) by another name, which friends opt into.",
    reuse="The built figures (<code>year_screen.dart</code>); REQ-VIS-03 (generated covers); the no-preview test."))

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
# ---------------------------------------------------------------- Invite collaborators and a share link (drawn 20 Dec 2026)
# Read from the code, not walked. S-17 (playlist) and S-37 (Share) exist; the menu entry, the members list, the added-by line and the Encore link are new.
soc_pl_menu = short(top("Road trip", "‹", "⋮"),
    '<div class="ph-hero" style="padding:8px 12px 2px"><div class="ph-cover" style="width:56px;height:56px;border-radius:8px"></div><div class="ph-h1">Road trip</div><div class="ph-sub">42 songs · Nina made it · 2 people can edit' + pin(1, "right:0;top:-8px") + '</div></div>',
    row("Sunflower", "Post Malone · added by Nina", "", "⋮"),
    row("Slow Light", "Marlow Park · added by Karim", "", "⋮"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div>'
    '<div class="opt">Play next</div><div class="opt">Add to queue</div><div class="opt">Add to playlist</div><div class="opt">Rename playlist</div><div class="opt">Delete playlist</div>'
    '<div class="opt jam" style="position:relative">' + pin(2, "right:14px;top:7px") + 'Invite collaborators</div>'
    '<div class="opt off">Only this playlist is shared, never your library or likes.</div></div>',
    h=560)
soc_members_maker = short(top("Road trip", "‹", "⋮"),
    '<div class="ph-hero" style="padding:8px 12px 2px"><div class="ph-h1">Road trip</div><div class="ph-sub">Nina made it · 42 songs</div></div>',
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet" style="min-height:260px"><div class="grab"></div>'
    '<div style="padding:4px 16px 2px;font-weight:800">People who can edit</div>'
    '<div class="opt" style="display:flex;justify-content:space-between;align-items:center"><span>Nina <span style="color:var(--e-on-muted)">· made it</span></span></div>'
    '<div class="opt" style="display:flex;justify-content:space-between;align-items:center"><span>Karim <span style="color:var(--e-on-muted)">· can edit</span></span><span style="color:var(--e-accent);position:relative">' + pin(3, "right:-16px;top:-20px") + 'Remove</span></div>'
    '<div class="opt jam" style="position:relative">' + pin(4, "right:14px;top:7px") + 'Invite someone</div>'
    '<div class="opt" style="font-size:11px;color:var(--e-on-muted)">The link works for 7 days and can be withdrawn.</div></div>',
    h=380)
soc_members_member = short(top("Road trip", "‹", "⋮"),
    '<div class="ph-hero" style="padding:8px 12px 2px"><div class="ph-h1">Road trip</div><div class="ph-sub">Nina made it · 42 songs</div></div>',
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet" style="min-height:190px"><div class="grab"></div>'
    '<div style="padding:4px 16px 2px;font-weight:800">People who can edit</div>'
    '<div class="opt" style="display:flex;justify-content:space-between;align-items:center"><span>Nina <span style="color:var(--e-on-muted)">· made it</span></span></div>'
    '<div class="opt" style="display:flex;justify-content:space-between;align-items:center"><span>Karim <span style="color:var(--e-on-muted)">· you</span></span><span style="color:var(--e-danger);position:relative">' + pin(5, "right:-16px;top:-20px") + 'Leave</span></div>'
    '<div class="opt off">It leaves your library; the songs stay with the playlist.</div></div>',
    h=320)
soc_share_sheet = short(top("Now playing", "⌄", "⋮"),
    '<div class="ph-hero" style="padding:10px 12px"><div class="ph-cover" style="width:110px;height:110px;border-radius:8px"></div><div class="ph-h1">Sunflower</div><div class="ph-sub">Post Malone</div></div>',
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div>'
    '<div class="opt" style="font-weight:800">Share</div>'
    '<div class="opt" style="font-size:11px;color:var(--e-on-muted);position:relative">' + pin(7, "right:14px;top:7px") + 'Sunflower by Post Malone</div>'
    '<div class="opt jam" style="position:relative">' + pin(6, "right:14px;top:7px") + 'Copy Encore link</div>'
    '<div class="opt" style="position:relative">Share link · it opens the song in Encore, or this page in a browser</div>'
    '<div class="opt off">The link holds no password and no address of your phone.</div></div>',
    h=520)
soc_share_page = (
    '<div class="browser" style="max-width:430px;margin:0 auto">'
    '<div class="bar"><i></i><i></i><i></i><span class="url" style="position:relative">' + pin(10, "right:-4px;top:-6px") + 'encore.example.net/share/…</span></div>'
    '<div style="padding:20px 18px 24px;text-align:center;position:relative">'
    '<div style="width:96px;height:96px;border-radius:8px;background:#3b6b57;margin:0 auto"></div>'
    '<div style="font-size:18px;font-weight:800;margin-top:10px">Sunflower</div>'
    '<div style="color:#9a9aa3">Post Malone</div>'
    '<div style="color:#9a9aa3;font-size:11px;margin-top:2px">Shared by Sara · Maple Street</div>'
    '<div class="abtn" style="position:relative">' + pin(8, "right:-8px;top:-8px") + 'Open in Encore</div>'
    '<div style="margin-top:14px;font-size:11px;color:#9a9aa3">Do not have Encore yet? <span style="color:#19E68C">Download the app</span></div>'
    '<div class="note" style="text-align:left;position:relative">' + pin(9, "right:-6px;top:-10px") + 'This page holds one song Sara chose to share. Nothing else of her library, likes or playlists is here.</div>'
    '</div></div>'
)
b.append(h3("Invite collaborators, a song's adder and a share link, drawn (20 Dec 2026)"))
b.append(p("The playlist page (S-17) and the Share screen (S-37) exist in the app; the menu entry, the members list, the added-by line and the Encore link are new. Read from the code, not walked. The drawings are sketches, not the app's look (D-87)."))
b.append(frames([
    figure(soc_pl_menu, "<b>Drawing F-14 · A shared playlist with its menu (S-17).</b> The playlist page exists; the added-by line and Invite collaborators are new.", [
        (1, "Each song says who added it; the server already stores it and does not send it yet. <em>REQ-SOC-23</em>"),
        (2, "Invite collaborators, in the playlist's own menu: makes a link good for 7 days. <em>REQ-SOC-23</em>")]),
    figure(soc_members_maker, "<b>Drawing F-15 · The members list, as the maker sees it.</b> Opened from Invite collaborators.", [
        (3, "Remove, on someone else's row; only the maker has it. <em>REQ-SOC-23</em>"),
        (4, "Invite someone: the link works for 7 days and can be withdrawn. <em>REQ-SOC-23</em>")]),
    figure(soc_members_member, "<b>Drawing F-16 · The same list, as a member sees it.</b>", [
        (5, "Leave: a member leaves with one tap; the playlist stays with the others. <em>REQ-SOC-23</em>")]),
    figure(soc_share_sheet, "<b>Drawing F-17 · Sharing a song (S-37 Share exists; capture in <code>design-captures/S-37</code>).</b> Today's text and the new link.", [
        (6, "Copy Encore link (new): the song opens in Encore on another phone, or its page in a browser. <em>REQ-SOC-24</em>"),
        (7, "Today's share text: the name and artist, and a YouTube Music address when it is known. <em>REQ-SOC-24</em>")]),
    figure(soc_share_page, "<b>Drawing F-18 · The page for someone without the app.</b> The shape of the invitation page, for one shared song.", [
        (8, "Open in Encore: the app, if it is installed; the same shape as the invitation page. <em>REQ-SOC-24</em>"),
        (9, "Only what the sharer chose: one song, never her library, likes or playlists. <em>REQ-SOC-24</em>"),
        (10, "A public address of Sara's server; never a password and never an address of her phone. <em>REQ-SOC-24</em>")]),
]))
b.append(controls([
    K("Playlist menu: Invite collaborators", "Z5", "An item of the playlist's menu (drawing F-14); makes a link good for 7 days and opens the members list (F-15)", "S", "F-15; the link goes through the share sheet", "REQ-SOC-23", "MISSING"),
    K("A song's row: added by <name>", "Z4", "A line under the artist on each song (F-14); read from the entry's added_by", "I", "Nothing; it is information", "REQ-SOC-23", "MISSING"),
    K("Members list: Remove", "Z5", "At the end of someone else's row (F-15), for the maker only, with a question first; the removed person's phone loses the playlist and is told", "S", "The row goes; the person's phone is told", "REQ-SOC-23", "MISSING"),
    K("Members list: Invite someone", "Z4", "A row of the list (F-15); shows the same 7-day link to send or copy", "S", "Android share sheet", "REQ-SOC-23", "MISSING"),
    K("Members list: Leave", "Z5", "At the end of the person's own row (F-16), with a question first; the playlist stays with the others", "S", "The playlist leaves this phone's library", "REQ-SOC-23", "MISSING"),
    K("Share sheet: Copy Encore link", "Z10", "The player's Share now offers a link that opens the song in Encore (F-17)", "I", "The clipboard", "REQ-SOC-24", "MISSING"),
    K("Share sheet: Share link", "Z10", "Hands the same link to the phone's share sheet (F-17)", "I", "Android share sheet", "REQ-SOC-24", "MISSING"),
    K("The shared page: Open in Encore", "Z4", "The button on the browser page (F-18); opens the song in the app, or says how to get it", "I", "The app, on the song", "REQ-SOC-24", "MISSING"),
    K("The shared page: Download the app", "Z4", "The line under the button (F-18); the same as the invitation page's", "I", "The app's download page", "REQ-SOC-24", "MISSING"),
]))

# ---------------------------------------------------------------- The invitation made, as designed (S-51; drawn 20 Dec 2026)
# The design set draws the invitation as a page; the app shows a dialog whose QR is below all the text and whose three
# actions are stacked (app/lib/features/people/invite_dialog.dart:106, 160-168, 226, 264-299). Read from the code and the
# design set, not walked. REQ-SOC-13 asks for this page; the drawings show the target, not a change to it.
def _inv_covers():
    return ('<div style="display:grid;grid-template-columns:26px 26px;gap:2px">' + "".join(
        f'<div style="width:26px;height:26px;border-radius:4px;background:{c}"></div>'
        for c in ("#3b6b57", "#6b4b3b", "#3b4f6b", "#5a3b6b")) + '</div>')


def _inv_page(home_only=False, shown=()):
    def P(n, pos):
        return pin(n, pos) if n in shown else ""
    pg = ('<div class="ph-top"><span class="ico" style="position:relative">×' + P(1, "left:18px;top:-16px") +
          '</span><span class="t">Invite someone</span><span class="ico"></span></div>')
    pg += ('<div style="display:flex;gap:8px;padding:8px 24px 0">'
           '<span class="ph-chip">For Sara</span>'
           '<span class="ph-chip" style="position:relative">' + P(2, "right:-22px;top:-10px") + 'Plays the music</span></div>')
    pg += ('<div style="margin:8px 24px 0;background:#0f5a3e;border-radius:16px;padding:20px;color:#fff;position:relative">'
           '<div style="display:flex;gap:12px;align-items:center">' + _inv_covers() +
           '<div><div style="font-size:10px;opacity:.8">You are invited to</div><div style="font-weight:800;font-size:16px">Maple Street</div></div></div>'
           '<div style="font-size:11px;opacity:.85;margin-top:8px">Invited by Riley</div>'
           '<div style="position:relative;width:165px;height:165px;margin:16px auto 8px;background:#fff;border-radius:8px;display:grid;place-items:center;color:#000;font-size:12px">QR' + P(3, "right:2px;top:-4px") + '</div>'
           '<div style="text-align:center;font-size:11px;word-break:break-all">encore.example/join/AB3D-EF5G</div></div>')
    if home_only:
        pg += ('<div style="padding:0 24px;position:relative">' + P(6, "right:2px;top:-6px") +
               '<div style="font-size:11px;color:var(--e-on-muted);margin-top:12px">This link only works on your home Wi-Fi.</div>'
               '<div style="position:relative;display:inline-block;color:var(--e-accent);font-weight:800;font-size:12px;margin-top:8px">' + P(7, "right:-22px;top:-8px") + 'Set up away from home</div></div>')
    pg += ('<div style="display:flex;gap:12px;padding:16px 24px 0">'
           '<div style="position:relative;flex:1;height:48px;box-sizing:border-box;display:flex;align-items:center;justify-content:center;border-radius:999px;border:1px solid var(--e-outline);font-weight:700;font-size:12.5px">' + P(4, "right:-4px;top:-8px") + 'Copy link</div>'
           '<div style="position:relative;flex:1;height:48px;box-sizing:border-box;display:flex;align-items:center;justify-content:center;border-radius:999px;background:var(--e-accent);color:var(--e-on-accent);font-weight:800;font-size:12.5px">' + P(5, "right:-4px;top:-8px") + 'Share</div></div>')
    pg += ('<div style="padding:16px 24px 0;text-align:center;font-size:10.5px;color:var(--e-on-muted)">'
           'Each link works once. They choose their own name and password.<br>Valid for 7 days.</div>')
    return phone(pg)


b.append(h3("The invitation made, as designed, and when the server is reachable only at home (S-51), drawn (20 Dec 2026)"))
b.append(p("The design set draws the invitation as a page (<code>docs/design/directions/screens-player-together-and-more.html</code>, the S-51 frame); the app shows a dialog (<code>app/lib/features/people/invite_dialog.dart</code>). These two drawings put the design beside what is shown today: REQ-SOC-13 asks for the design set's page, so they show the target, not a change to it. Read from the code and the design set, not walked. The drawings are sketches, not the app's look (D-87)."))
b.append(redraw_status("a dialog with the QR below the text and three stacked buttons (read 20 Dec 2026; <code>app/lib/features/people/invite_dialog.dart</code>)", "the owner called it ugly (20 Dec 2026); drawings F-19 and F-20 are the proposal", "D-89"))
b.append(frames([
    figure(_inv_page(shown={1, 2, 3, 4, 5}), "<b>Drawing F-19 · The invitation made, as designed (S-51).</b> A proposal for the owner to approve, not approved: the design's page, with the role chips, one card (the server's covers and name, Invited by Riley, the QR inside it, the link), then Copy link and Share side by side. The app shows a dialog today, with the QR below all the text and three stacked buttons: <code>app/lib/features/people/invite_dialog.dart</code> lines 106, 160-168, 226, 264-299.", [
        (1, "Close: the × at the top left leaves the invitation. <em>REQ-SOC-13</em>"),
        (2, "The role chips: who it is for and what they may do, chosen before the link is made. <em>REQ-SOC-13</em>"),
        (3, "The QR, large (about 55 % of the phone's width), inside the card; it holds the same link. <em>REQ-SOC-13</em>"),
        (4, "Copy link, outlined. <em>REQ-SOC-13</em>"),
        (5, "Share, the main button. <em>REQ-SOC-13</em>")]),
    figure(_inv_page(home_only=True, shown={6, 7}), "<b>Drawing F-20 · The same invitation when the server is reachable only at home (S-51).</b> A proposal for the owner to approve, not approved: one calm line under the card and a text button, Set up away from home (REQ-ACC-14), in place of the two paragraphs about Tailscale. The app shows the dialog of F-19 today: <code>invite_dialog.dart</code> lines 106, 160-168, 226, 264-299.", [
        (6, "One calm line, not two paragraphs: the link only works at home. <em>REQ-ACC-14</em>"),
        (7, "Set up away from home opens the admin page at Away from home, where one button does what <code>encore funnel on</code> does. <em>REQ-ACC-14</em>")]),
]))
b.append(controls([
    K("Close (×, top left)", "Z1", "The × at the top left of the page (F-19): leaves the invitation and returns to People; today a button of the dialog (Z11), only its place changes", "I", "S-51", "REQ-SOC-13", "EXISTS"),
    K("The role chips (\"For Sara\", \"Plays the music\")", "Z4", "Two chips above the card (F-19): who it is for and what they may do; the choice exists today (\"They will be\": A guest / Another owner) and is not shown after the link is made", "I", "The card's words", "REQ-SOC-13", "EXISTS"),
    K("The QR code", "Z4", "The same link as a code, inside the card and large (F-19); a camera opens it. Today small, below all the text (<code>invite_dialog.dart:226</code>)", "I", "A camera reads it; the invitation page", "REQ-SOC-13", "EXISTS"),
    K("Copy link", "Z4", "The outlined button beside Share (F-19): copies the link; today a text action in the dialog's bottom row", "I", "The clipboard; \"Link copied.\"", "REQ-SOC-13", "EXISTS"),
    K("Share", "Z4", "The filled button at the right (F-19): hands the link to the phone's share sheet; today a text action in the same row", "I", "Android share sheet", "REQ-SOC-13", "EXISTS"),
    K("Set up away from home", "Z4", "A text button under the card (F-20), only when the link has a home-network address; opens the admin pages at Away from home, where one button does what <code>encore funnel on</code> does", "L", "The browser, at the Away from home page; the set-up there is a long job with a Stop", "REQ-ACC-14", "MISSING"),
]))
b.append(cards_new.gap_cards("SOC") + cards_new.more_cards("SOC"))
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
    ("TC-SOC-13", "REQ-SOC-13", "A two-phone walk of the invitation page, the join, revoke and the dead page; server route tests of one use, seven days, the two limits and the identical dead page"),
    ("TC-SOC-14", "REQ-SOC-14", "Year in Music reproduced in its four states (YM-1 to YM-4) from fake histories and compared with the drawings and the picture S-52"),
    ("TC-SOC-15, 16", "REQ-SOC-15, 16", "Later; inspection against a podcast fixture; Taste match (TM-1 to TM-4) built from the drawings, with a check that nothing is shown to either person before both agree"),
    ("TC-SOC-18, 19", "REQ-SOC-18, 19", "Server rules test of the mute clock and of its being per person on every device + two-phone walk"),
    ("TC-SOC-20", "REQ-SOC-20", "Two-server rig plus a third server"),
    ("TC-SOC-21, 22", "REQ-SOC-21, 22", "The owner's review; a walk, golden pictures per card, a check of the shared image"),
    ("TC-SOC-23", "REQ-SOC-23", "Server tests of the rules, a widget test of the song row, a two-phone walk"),
    ("TC-SOC-24", "REQ-SOC-24", "A walk on two phones and a browser"),
]))

b.append(asbuilt.appendix("SOC", "".join(b), "REQ-SOC-17"))
page("req-soc.html", "Friends, profiles and social (REQ-SOC)", "Friends and social",
     "Friends, profiles and what is private",
     "Friends on this server and on other servers, a person's profile, what is public and what is private, a profile picture, what friends are listening to, and the invitations that use them. Written from the owner's words of 9 Dec 2026 and the existing design of friends across servers (<code>docs/13</code>).",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-26</code> profile, <code>S-51</code> people, <code>S-52</code> Year in Music, <code>S-53</code> friend activity, <code>S-54</code> taste match, <code>S-57</code> friends, <code>S-58</code> add a friend, and the privacy rows of <code>S-28</code> (owned by ACC). Code read on <code>main</code> 935cef1a; \"Today\" means read in the code, not walked.",
     "".join(b))
print("soc written")
