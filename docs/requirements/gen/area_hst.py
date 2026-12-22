from carry import *
import cards_new
import asbuilt
import holes

b = []
b.append(decided([
    "<strong>The Host's pages are carried from <code>docs/15</code>, <code>36</code> and the inventory</strong>; the owner has not complained about them in the words quoted in this baseline. They are browser pages, designed for phone, tablet and PC widths (D-93, which replaces D-18's \"PC-only\" for them).",
    "<strong>Every Host action is a button AND a command, built once</strong> (D-61, <code>docs/36</code>): a table test makes the two doors equal. This is the rule that the new Host settings of other areas (REQ-DLD-05, REQ-SOC-12) must follow.",
    "<strong>W-09 (the pages the new rules change) and W-10 (password reset) are drawn and not built.</strong> They stay MISSING until approved.",
    "<strong>Two rows are added by other areas</strong>: the optional YouTube account under Advanced (REQ-DLD-05; drawing D-4) and the switch \"Friends on other servers\" (REQ-SOC-12), which is the Host's level of the three levels of consent.",
], intro="<strong>The advisor has ruled on this page (22 Dec 2026, in the owner's place): approved except the cards listed in index.html section 6; the owner may overrule.</strong> Nothing here needs an answer now."))
b.append(h2("1. The screens"))
b.append(screens_table(["W-01", "W-02", "W-03", "W-04", "W-05", "W-06", "W-07", "W-08", "W-09", "W-10"], {
    "W-07": "Advanced · YouTube account (REQ-DLD-05; D-4) and the switch \"Friends on other servers\" (REQ-SOC-12).",
    "W-05": "Its sibling W-11 (the Jam link page) is written by JAM (REQ-JAM-09).",
    "W-02": "The statistics and the disk budget drawn here (H-1, H-2): read from the code, not walked (REQ-HST-12, 13).",
}))
b.append(h2("2. Every control"))
b.append(controls([
    K("Installer wizard: Create my account (name, username, password, show the password)", "Z4", "A form on one page (picture W-01): makes the owner's account once; the same installation as the `encore` command makes", "S", "The recovery key page", "REQ-HST-02", "EXISTS"),
    K("Installer wizard: music folder, measuring, away from home, all set", "Z4", "The later pages of the wizard; not pictured in this baseline", "S", "The next page", "REQ-HST-02", "UNKNOWN"),
    K("Health: YouTube working, disk, last backup, version, yt-dlp updated, how Encore sees visitors", "Z4", "A list of status lines, each a mark, a state and a sentence that says what to do (picture W-02); there is no button on it", "S", "—", "REQ-HST-03", "EXISTS"),
    K("The side list: Home, People, Away from home, Backups, Sign out", "Z8", "Opens that page; the picture shows these four pages and Sign out (no Library, Updates, Settings or Logs page)", "I", "The page", "REQ-HST-03, 04, 05", "EXISTS"),
    K("People: Invite someone", "Z3", "The green button at the top right of the page (picture W-03); makes a one-use link", "S", "The invitation dialog", "REQ-HST-04", "EXISTS"),
    K("People: a person's ⋮ (remove with a reason)", "Z5", "The menu at the end of a person's row (picture W-03); removing says what is deleted and what stays", "S", "The question, then the list", "REQ-HST-04", "EXISTS"),
    K("People: revoke an invitation", "Z5", "A pending invitation can be cancelled; not pictured <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> the People page at 360 and 1440 px lists a pending invitation under “Waiting to join” with a “Cancel the invitation” button; it was not pressed (<code>design-captures/W-03/people-360.png</code>, <code>design-captures/W-03/people-1440.png</code>).", "S", "The list", "REQ-HST-04", "EXISTS"),
    K("Library", "Z4", "A page to scan the library; the side list of the picture has no such page <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> the admin site’s side list at four widths holds Home, People, Away from home, Backups and Sign out: there is no Library page (<code>design-captures/W-02/home-1440.png</code>; <code>server/encore_server/encore_server/web/admin.js:53</code> lists the four pages that exist).", "J", "Progress in words", "REQ-HST-05", "MISSING"),
    K("Away from home", "Z4", "A card with the state, the command, the address, a test from outside and the on/off switch; the picture shows the state and a command to run, no switch, because the helper is not installed", "S", "The same page", "REQ-HST-05, REQ-ACC-14", "PARTIAL"),
    K("Backups: Back up now", "Z4", "A green button under the heading (picture W-04); disabled in effect until a helper is installed, and the page says so", "J", "Progress in words", "REQ-HST-05", "PARTIAL"),
    K("Backups: Restore", "Z4", "The page says a restore is a command on the server computer and never a button; W-09 and D-61 want a button with its question first", "J", "The question, then progress", "REQ-HST-05", "WRONG"),
    K("Updates: Update", "Z4", "A page with an Update button and its question first (W-09); the side list of the picture has no such page", "J", "Progress in words", "REQ-HST-05", "MISSING"),
    K("Settings: name and colour, feature switches, YouTube state", "Z4", "Changes what the app follows; says in words when a switch cannot be honoured; the side list of the picture has no such page <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> no Settings page in the admin site’s side list (<code>design-captures/W-02/home-1440.png</code>).", "S", "The same page", "REQ-HST-06", "MISSING"),
    K("Settings: Advanced · YouTube account (new)", "Z4", "A row that opens the page of drawing D-4", "S", "The page of D-4", "REQ-DLD-05", "MISSING"),
    K("Settings: Friends on other servers (new)", "Z4", "A switch: the Host's level of consent for connections between servers", "S", "The same page", "REQ-SOC-12", "MISSING"),
    K("Logs and diagnostics: a copy to send, the versions", "Z4", "Shows what the server has been saying; never a secret; the side list of the picture has no such page <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> no Logs or diagnostics page in the admin site’s side list (<code>design-captures/W-02/home-1440.png</code>).", "S", "—", "REQ-HST-07", "MISSING"),
    K("Join page: Open in Encore", "Z4", "The button on the page an invitation link opens (picture W-05); hands the link to the app", "I", "The app's Join page", "REQ-HST-08", "EXISTS"),
    K("Join page: used, expired or dead link", "Z4", "A page with one sentence and no control (picture W-05, dead link)", "I", "—", "REQ-HST-08", "EXISTS"),
    K("Jam link page: Open in Encore", "Z4", "The button on the page a Jam link opens (drawing JL-1); hands the link to the app", "I", "The app's Jam join", "REQ-JAM-09", "UNKNOWN"),
    K("Jam link page: the link to copy", "Z4", "A box with the whole link, selected by one tap, to paste in the app's \"Jam code\" box (JL-1)", "I", "—", "REQ-JAM-09", "UNKNOWN"),
    K("Password reset page", "Z4", "A link opens a page that sets a new password (old drawings of W-10)", "S", "Signed in, or a dead-link page", "REQ-HST-09", "MISSING"),
]))
b.append(h3("The Jam link page (W-11), drawn here beside the join page W-05"))
b.append(p("The Jam's own page lists the requirement (REQ-JAM-09); the page itself is one of the Host's server pages, built in <code>jam_page.py</code>, and had no drawing."))
b.append(holes.HST_FRAMES)
# ---------------------------------------------------------------- Statistics and the disk budget (HST-12, HST-13; drawn 20 Dec 2026)
# The admin Home (W-02) exists and its captures are in docs/requirements/design-captures/W-02: only what the two cards add is drawn. Sketches, not the app's look (D-87).
hst_stats = browser("encore.local/admin", ["Home", "People", "Away from home", "Backups"], "Home",
    '<div style="font-size:16px;font-weight:800;margin-bottom:4px">Home</div>'
    '<div style="color:#9a9aa3;font-size:11px;margin-bottom:8px">Everything is working. Last checked a moment ago.</div>'
    '<div class="note" style="opacity:.55">The page as built: Music server, songs from YouTube, Disk, Away from home, Last backup, People and Today stay as they are.</div>'
    '<div class="note" style="color:#EDEDEF">'
    '<b style="color:#EDEDEF">How the server is used</b>'
    '<div style="margin-top:4px;position:relative;padding-right:24px">' + pin(1, "right:-6px;top:-4px") + '<b>Hours played</b> &middot; today 1 h 20 min &middot; this week 12 h 40 min &middot; this month 41 h</div>'
    '<div style="margin-top:4px;position:relative;padding-right:24px">' + pin(2, "right:-6px;top:-4px") + '<b>People who listened</b> 6 &middot; <b>Jams</b> 4 &middot; <b>Jam minutes</b> 190 &middot; <b>People per Jam</b> 2 to 4</div>'
    '<div style="margin-top:4px;position:relative;padding-right:24px">' + pin(3, "right:-6px;top:-4px") + '<b>Most played songs</b> Dawn Signal (18) &middot; Glass Hours (9)<br><b>Most played artists</b> Marlow Park (27) &middot; The Lanterns (11)</div>'
    '<div style="margin-top:4px;position:relative;padding-right:24px;color:#9a9aa3">' + pin(4, "right:-6px;top:-4px") + 'With fewer than 3 people: &ldquo;Shown when at least 3 people have listened.&rdquo;</div>'
    '<div style="margin-top:4px;position:relative;padding-right:24px">' + pin(5, "right:-6px;top:-4px") + '<b>Sara</b> &middot; 9 h this month <span style="color:#19E68C">(she switched sharing on; everyone else is a number)</span></div>'
    '</div>') + \
    '<div style="margin-top:6px;background:#101012;border:1px solid #2a2a30;border-radius:6px;padding:5px 9px;font-family:ui-monospace,Consolas,monospace;font-size:10.5px;color:#EDEDEF;position:relative">' + pin(6, "right:6px;top:-10px") + '$ encore stats<br><span style="color:#9a9aa3">Hours played &middot; people &middot; Jams &middot; most played</span></div>'

hst_disk = browser("encore.local/admin", ["Home", "People", "Away from home", "Backups"], "Home",
    '<div style="font-size:16px;font-weight:800;margin-bottom:4px">Home</div>'
    '<div style="color:#9a9aa3;font-size:11px;margin-bottom:8px">One thing needs you. Last checked a moment ago.</div>'
    '<div class="note" style="color:#EDEDEF;border-left:3px solid #e8a33a">' + pin(1, "right:-6px;top:-10px")
    + '<b style="color:#e8a33a">Disk &middot; almost full</b><br>'
    'Encore uses <b>450 GB of its 500 GB</b> budget. Keeping songs stops at 500 GB.<br>'
    '<span style="color:#9a9aa3">18 GB free on the computer; Encore leaves 10 GB free for the rest of it.</span>'
    '<div style="margin-top:5px"><span class="abtn" style="background:#2a2a30;color:#EDEDEF">Change the budget</span> <span class="abtn" style="background:#2a2a30;color:#EDEDEF">Keep more</span></div></div>'
    '<div class="note" style="color:#EDEDEF">' + pin(2, "right:-6px;top:-10px")
    + '<b style="color:#EDEDEF">Biggest song</b><br>250 MB or 150 minutes <span class="abtn" style="background:#2a2a30;color:#EDEDEF">Change the limit</span></div>'
    '<div class="note" style="color:#EDEDEF">' + pin(3, "right:-6px;top:-10px")
    + '<b style="color:#EDEDEF">When it is full, in words</b><br>&ldquo;The server is full. Free some space or make the budget bigger; what you have still plays.&rdquo;</div>')

b.append(frames([
    figure(hst_stats, "<b>Drawing H-1 &middot; The admin Home with statistics (W-02).</b> The page exists (<code>design-captures/W-02</code>); the statistics card and the <code>encore stats</code> line are new. Read from the code, not walked.", [
        (1, "Hours played per day, week and month, from the plays the server keeps. <em>REQ-HST-12</em>"),
        (2, "How many people listened; Jams held, Jam minutes in all and people per Jam. <em>REQ-HST-12</em>"),
        (3, "The server&rsquo;s most played songs and artists. <em>REQ-HST-12</em>"),
        (4, "A figure made from plays only with at least 3 different people behind it; below that the page says why. <em>REQ-HST-12</em>"),
        (5, "A name only when the person switched on &ldquo;Let the Host see my listening&rdquo; in their app; off by default. <em>REQ-HST-12</em>"),
        (6, "The same figures printed by the command, the second door (D-61). <em>REQ-HST-12</em>")]),
    figure(hst_disk, "<b>Drawing H-2 &middot; The admin Home&rsquo;s disk card with a budget and the biggest-song limit (W-02).</b> The disk row exists (<code>design-captures/W-02</code>); the budget, the used space, the limit and the full sentence are new. Read from the code, not walked.", [
        (1, "A budget for Encore&rsquo;s music, how much of it is used, and a warning before it is full; Change the budget asks for the number first. <em>REQ-HST-13</em>"),
        (2, "The biggest song, in size and minutes, as a setting; today it is fixed at 250 MB and 150 minutes. <em>REQ-HST-13</em>"),
        (3, "Full said in words, never a song that just fails; the app&rsquo;s download line says &ldquo;The server has no room for now.&rdquo; <em>REQ-HST-13</em>")]),
]))
b.append(h3("Statistics and the disk budget (new)"))
b.append(controls([
    K("Home: the statistics", "Z4", "The card of H-1: hours per day, week and month; people who listened; Jams held, Jam minutes and people per Jam; most played songs and artists; a figure only with at least 3 different people behind it, else the sentence that says why", "S", "Nothing: it is read, not pressed", "REQ-HST-12", "MISSING"),
    K("Home: a person&rsquo;s name in the statistics", "Z4", "Shown only when the person switched on &ldquo;Let the Host see my listening&rdquo; in their app (H-1); everyone else is counted, never named", "S", "Nothing: it is read", "REQ-HST-12", "MISSING"),
    K("Home: the disk card", "Z4", "Free space and the floor as built (<code>health.py</code>), plus the budget, the used space and a warning before the budget is full (H-2)", "S", "Nothing until a button is pressed", "REQ-HST-13", "PARTIAL"),
    K("Home: Change the budget", "Z4", "A question with the number, the space it leaves and what stopping at it means (H-2); nothing of the kind exists today", "S", "The budget changes; the keeper reads it", "REQ-HST-13", "MISSING"),
    K("Home: Change the limit for one song", "Z4", "The biggest song in MB and minutes (H-2); today it is fixed at 250 MB and 150 minutes and cannot be changed", "S", "The limit changes", "REQ-HST-13", "MISSING"),
    K("Installer: reserve space for Encore&rsquo;s music", "Z4", "A question in the installer that reserves the space; today the installer only refuses under 6 GB free (<code>install.sh</code>)", "S", "The reserved space", "REQ-HST-13", "MISSING"),
    K("A download line: the server&rsquo;s reason", "Z11", "&ldquo;The server has no room for now.&rdquo; for a member, the cause for the Host, and &ldquo;Too long to keep.&rdquo; (<code>failures.py</code>); a message, not a button", "I", "&mdash;", "REQ-HST-13", "PARTIAL"),
]))
# ---------------------------------------------------------------- Settings and logs (W-07, W-08; drawn 20 Dec 2026)
# Neither page exists yet: the admin site's side list holds Home, People, Away from home and Backups (admin.js:53-58).
# Sketches, not the app's look (D-87); every control drawn here is marked MISSING in the rows below.
_ADM_RAIL = ["Home", "People", "Away from home", "Backups", "Settings", "Logs"]
_ADM_SIDE = "The left rail is the real one (Home, People, Away from home, Backups) plus <b>Settings</b> and <b>Logs</b>, the two new pages."


def _adm_head(t, sub, pinh=""):
    return (f'<div style="font-size:16px;font-weight:800;margin-bottom:4px">{t}</div>'
            f'<div style="color:#9a9aa3;font-size:11px;margin-bottom:8px;position:relative;padding-right:24px">{pinh}{sub}</div>')


def _adm_h(t):
    return f'<div style="font-weight:800;font-size:12px;margin-bottom:8px">{t}</div>'


def _adm_card(inner, pinh="", style=""):
    return (f'<div style="position:relative;background:#1b1b20;border-radius:16px;padding:20px;margin:8px 0;{style}">'
            f'{pinh}{inner}</div>')


def _adm_sw(t, expl, on=True, disabled=False, pinh="", end=""):
    track = "#19E68C" if on else "#3a3a42"
    knob = "16px" if on else "2px"
    dim = ";opacity:.45" if disabled else ""
    if end:
        tail = f'<span style="flex:none;color:#9a9aa3;font-size:11px">{end} &rsaquo;</span>'
    else:
        tail = (f'<span style="flex:none;display:inline-block;width:34px;height:20px;border-radius:10px;background:{track};position:relative{dim}">'
                f'<i style="position:absolute;left:{knob};top:2px;width:16px;height:16px;border-radius:50%;background:#EDEDEF;display:block"></i></span>')
    return (f'<div style="display:flex;align-items:flex-start;gap:12px;padding:8px 30px 8px 0;position:relative">'
            f'{pinh}<div style="flex:1;min-width:0"><div style="font-weight:700;font-size:12px">{t}</div>'
            f'<div style="font-size:13px;opacity:.7;margin-top:1px">{expl}</div></div>{tail}</div>')


def _adm_field(label, value, expl):
    return (f'<div style="padding:8px 30px 8px 0"><div style="font-weight:700;font-size:12px">{label}</div>'
            f'<div style="margin-top:4px;border:1px solid #3a3a42;border-radius:8px;padding:5px 9px;font-size:12px">{value}</div>'
            f'<div style="font-size:13px;opacity:.7;margin-top:2px">{expl}</div></div>')


_ADM_LOG = [
    ("09:38", "encore", "sync finished, 3 changes"),
    ("09:41", "youtube", "YouTube asked for a pause; resting until 16:40"),
    ("09:44", "encore", "Sara signed in on a new phone"),
    ("09:52", "encore", "an invitation was made (valid 7 days)"),
    ("10:03", "music", "answered slowly (2.4 s), then back to normal"),
    ("10:15", "tools", "the fetching tool is current (2026.10.20)"),
    ("10:30", "encore", "health check: everything works"),
]


def _adm_log(lines, older=False, pinh=""):
    body = "".join(
        f'<div style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">'
        f'<span style="color:#9a9aa3">{t}</span> <b style="color:#19E68C;display:inline-block;width:54px">{src}</b> {msg}</div>'
        for t, src, msg in lines)
    more = '<div style="margin-top:4px;color:#19E68C">Show older</div>' if older else ""
    return (f'<div style="position:relative;background:#101012;border:1px solid #2a2a30;border-radius:8px;padding:8px 10px;'
            f'font-family:ui-monospace,Consolas,monospace;font-size:10.5px;line-height:1.7;max-height:150px;overflow:auto">'
            f'{pinh}{body}{more}</div>')


def _adm_versions(pinh=""):
    rows = [("Encore", "0.1.0"), ("Music server", "0.64.2"), ("Fetching tool", "yt-dlp 2026.10.20"),
            ("This computer", "Encore server &middot; 8 GB memory")]
    kv = "".join(f'<span style="color:#9a9aa3">{a}</span><span>{bb}</span>' for a, bb in rows)
    return _adm_card(_adm_h("Versions") + f'<div style="display:grid;grid-template-columns:auto 1fr;gap:2px 12px;font-size:11px">{kv}</div>', pinh)


adm_set_on = browser("encore.local/admin/settings", _ADM_RAIL, "Settings",
    _adm_head("Settings", "Only owners see this page. The people on this server never see these switches: the app just follows them."),
    _adm_card(_adm_h("Your server")
              + _adm_field("Name", "Maple Street", "Shown to people you invite, and at the top of the app.")
              + _adm_field("Colour", '<span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#19E68C;margin-right:6px"></span>Green', "The buttons and highlights in the app."),
              pin(1, "right:6px;top:-10px")),
    _adm_card(_adm_h("What the app offers")
              + _adm_sw("Friends on other servers", "People on your server can add friends who run their own Encore, listen together in a Jam, and share songs. Nothing is shared until two people both agree.", pinh=pin(2, "right:6px;top:-10px"))
              + '<div style="position:relative;padding-right:24px;margin:2px 0 8px;color:#19E68C;font-size:11px">' + pin(3, "right:2px;top:-4px") + 'Saved. The app follows this at its next refresh.</div>'
              + _adm_sw("Recommendations", "Made for you, song radio and Smart Shuffle.")
              + _adm_sw("The highest quality away from home", "People away from home choose up to this quality. The app mentions a cap only when there is one.", end="No cap")
              + _adm_sw("Plays any song", "When somebody searches for a song you don&rsquo;t have, Encore plays it from YouTube and keeps it here if they save it.")),
    _adm_card(_adm_h("Songs from YouTube")
              + '<b style="color:#e8a33a">Resting until 16:40</b><br>YouTube asked this server to slow down. Songs you already have still play; the rest waits and starts again by itself.',
              pin(4, "right:6px;top:-10px")))

adm_set_cannot = browser("encore.local/admin/settings", _ADM_RAIL, "Settings",
    _adm_head("Settings", "Only owners see this page. The people on this server never see these switches: the app just follows them."),
    _adm_card(_adm_h("What the app offers")
              + _adm_sw("Friends on other servers", "People on your server can add friends who run their own Encore, listen together in a Jam, and share songs.", False, True, pinh=pin(1, "right:6px;top:-10px"))
              + '<div style="position:relative;padding-right:24px;margin:2px 0 8px;color:#e8a33a;font-size:11px">' + pin(2, "right:2px;top:-4px") + 'This needs away-from-home access. You can turn it on later.</div>'
              + '<span class="abtn" style="background:#2a2a30;color:#EDEDEF">Set up Away from home' + pin(3, "right:-24px;top:-8px") + '</span>'
              + _adm_sw("Plays any song", "When somebody searches for a song you don&rsquo;t have, Encore plays it from YouTube and keeps it here if they save it.")),
    _adm_card(_adm_h("Songs from YouTube")
              + '<b style="color:#e8a33a">Resting until 16:40</b><br>YouTube asked this server to slow down. Songs you already have still play; the rest waits and starts again by itself.'))

adm_logs = browser("encore.local/admin/logs", _ADM_RAIL, "Logs",
    _adm_head("Logs", "What this server has been saying in the last hour. Nothing in this list is an address, a password, a token or the title of a song somebody played.", pin(1, "right:2px;top:-4px")),
    '<div style="display:flex;align-items:center;gap:8px;position:relative;padding-right:30px;margin-bottom:8px">'
    '<span class="abtn" style="margin-top:0">Copy for support</span>' + pin(2, "right:2px;top:-4px") + '</div>',
    _adm_log(_ADM_LOG, older=True, pinh=pin(3, "right:6px;top:6px")),
    _adm_versions(pin(4, "right:6px;top:-10px")))

adm_logs_empty = browser("encore.local/admin/logs", _ADM_RAIL, "Logs",
    _adm_head("Logs", "What this server has been saying in the last hour. Nothing in this list is an address, a password, a token or the title of a song somebody played."),
    '<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px"><span class="abtn" style="margin-top:0">Copy for support</span></div>',
    _adm_card('<div style="text-align:center;color:#9a9aa3;padding:16px 0"><div style="font-size:18px;margin-bottom:6px">&#9675;</div>'
              '<b style="color:#EDEDEF">Nothing has been said yet.</b><br>Encore keeps the last hour and has only just started.</div>', pin(1, "right:6px;top:-10px")),
    _adm_versions(pin(2, "right:6px;top:-10px")))

b.append(h3("Settings and logs (new)"))
b.append(proposal_status("the admin site has only Home, People, Away from home and Backups (<code>server/encore_server/encore_server/web/admin.js</code> lines 53-58). <strong>THESE FOUR DRAWINGS ARE A FIRST PROPOSAL.</strong>"))
b.append(frames([
    figure(adm_set_on, "<b>Drawing ADM-1 &middot; Settings, loaded, one switch just changed (W-07).</b> A sketch (D-87), not a capture: the page does not exist yet, so every control is MISSING. " + _ADM_SIDE + " Invented data.", [
        (1, "The server&rsquo;s name and colour: what the app shows at its top and on its buttons. <em>REQ-HST-06</em>"),
        (2, "Friends on other servers, just switched on: the Host&rsquo;s level of consent between servers. <em>REQ-HST-06, REQ-SOC-12</em>"),
        (3, "The saved line in green: one sentence that says the switch took and when the app follows it. <em>REQ-HST-06</em>"),
        (4, "The YouTube state and its rest in words, with no button: what waits and what starts again by itself. <em>REQ-HST-06</em>")]),
    figure(adm_set_cannot, "<b>Drawing ADM-2 &middot; Settings, a switch the server cannot honour (W-07).</b> A sketch (D-87). The switch is disabled and the reason is said in words, with the one button that can fix it.", [
        (1, "The same switch, disabled and dimmed: nothing happens when it is pressed. <em>REQ-HST-06</em>"),
        (2, "The reason in words and what can be done, instead of a switch that pretends. <em>REQ-HST-06</em>"),
        (3, "The button that opens the page which would make it possible. <em>REQ-HST-06, REQ-HST-05</em>")]),
    figure(adm_logs, "<b>Drawing ADM-3 &middot; Logs, loaded, a long hour (W-08).</b> A sketch (D-87): the page does not exist yet, so every control is MISSING. The box scrolls and Show older brings the rest; every line is invented and holds no address, password, token or song title.", [
        (1, "One line that says what the list never holds: no address, password, token or song title tied to a person (P3-34, F-35). <em>REQ-HST-07</em>"),
        (2, "Copy for support: the hour&rsquo;s lines and the versions, as one text to send. <em>REQ-HST-07</em>"),
        (3, "Plain lines with a time and a source; the box scrolls and Show older loads the rest of the hour. <em>REQ-HST-07</em>"),
        (4, "The versions: Encore, the music server, the fetching tool and the computer, so whoever helps knows what they are reading. <em>REQ-HST-07</em>")]),
    figure(adm_logs_empty, "<b>Drawing ADM-4 &middot; Logs, empty (W-08).</b> A sketch (D-87). One calm sentence instead of an empty box; the versions stay so a support question can still be answered.", [
        (1, "A calm sentence that says why it is empty and that nothing is lost. <em>REQ-HST-07</em>"),
        (2, "The versions are still shown when there is nothing else. <em>REQ-HST-07</em>")]),
]))
b.append(controls([
    K("Settings: the server&rsquo;s name", "Z4", "A field with the name people see in the app and on invitations (ADM-1); the same name the Home page shows at the foot of the side list", "S", "The same page", "REQ-HST-06", "MISSING"),
    K("Settings: the colour", "Z4", "The app&rsquo;s buttons and highlights (ADM-1)", "S", "The same page", "REQ-HST-06", "MISSING"),
    K("Settings: Friends on other servers", "Z5", "A switch, the Host&rsquo;s level of consent for connections between servers (ADM-1); off by default, and nothing is shared until two people agree", "S", "The same page, with a saved line", "REQ-HST-06, REQ-SOC-12", "MISSING"),
    K("Settings: a switch the server cannot honour", "Z5", "Shown disabled, with one sentence that says why and what to do (ADM-2): &ldquo;This needs away-from-home access. You can turn it on later.&rdquo;", "S", "The same page", "REQ-HST-06", "MISSING"),
    K("Settings: Set up Away from home", "Z4", "The button under that sentence (ADM-2); opens the Away from home page", "S", "The Away from home page", "REQ-HST-06, REQ-HST-05", "MISSING"),
    K("Settings: Recommendations", "Z5", "A switch: Made for you, song radio and Smart Shuffle in the app (ADM-1)", "S", "The same page", "REQ-HST-06", "MISSING"),
    K("Settings: the quality tier away from home", "Z4", "A choice of the highest quality people away from home can ask for (ADM-1); the app mentions a cap only when there is one", "S", "The same page", "REQ-HST-06", "MISSING"),
    K("Settings: Plays any song", "Z5", "A switch: when a song is not on the server, Encore plays it from YouTube and keeps it if the person saves it (ADM-1)", "S", "The same page", "REQ-HST-06", "MISSING"),
    K("Logs: Copy for support", "Z4", "One button that copies the hour&rsquo;s lines and the versions, ready to send to whoever helps (ADM-3)", "I", "&ldquo;Copied&rdquo; in words", "REQ-HST-07", "MISSING"),
    K("Logs: Show older", "Z4", "At the foot of the scrolling log box: the rest of the hour&rsquo;s lines (ADM-3)", "S", "More lines in the box", "REQ-HST-07", "MISSING"),
]))
b.append(h2("3. Requirements"))
b.append(C("REQ-HST-01", "Every Host action is a button and a command", "MUST",
    "Every action a Host can take shall be one operation in the server with two doors, a button on a page and an `encore` command, and a test shall fail when a door is missing or the two disagree.",
    "PARTIAL", "(read) operations live in <code>server/encore_server/encore_server/ops/</code>; the table test is specified in <code>docs/36</code> section 1; whether it covers every operation was not checked.",
    "For every operation the route and the command give the same result, the same audit line and the same refusal sentences on a fake helper.", "Test.", "D-61; <code>docs/36</code> section 1."))
b.append(C("REQ-HST-02", "The installer wizard", "MUST",
    "The wizard shall take a person without a terminal from nothing to a working server through the pages name and password, music folder, measuring, away from home, and all set; a step that fails shall say what to do; it shall be closed against a takeover during first run. Under the username field one line says: \"Others here see this name. A nickname is fine, and you can change what they see later.\" (the second half only in a build where the change exists)",
    "EXISTS", BUILT,
    "A clean install walks every page; a failed step shows its sentence; a second person cannot take over a half-finished setup.", "Walk (install-e2e) + tests.", "inventory W-01; <code>docs/15</code> section 2; <code>docs/36</code> (H36)."))
b.append(C("REQ-HST-03", "Health says what is wrong and what to do", "MUST",
    "The health page shall show YouTube working, disk, last backup, version, the extractor's freshness and how Encore sees visitors, with a state for all good, a warning, a failure and too early to tell.",
    "EXISTS", BUILT,
    "Each state is reached on a test server.", "Walk.", "inventory W-02; D-45; P3-34."))
b.append(C("REQ-HST-04", "People and invitations", "MUST",
    "The Host shall see every account, invite with a one-use link (a guest or another owner), revoke an invitation, and remove a person with a reason that says what is deleted and what stays.",
    "EXISTS", BUILT + " " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: a pending invitation is listed with a \u201cCancel the invitation\u201d button (<code>design-captures/W-03/people-1440.png</code>); the button itself was not pressed.",
    "An invitation is made, used once, and refused the second time; removing a person deletes their account, playlists and likes and leaves the files.", "Walk + tests.", "inventory W-03; <code>docs/21</code>; REQ-SOC-13."))
b.append(C("REQ-HST-05", "Library, away from home, backups and updates", "MUST",
    "These pages shall let the Host scan the library, set how the phone reaches the server from outside, back up and restore, and update, each as a button with its question first and its progress in words; Restore and Update shall be disabled with a reason when they cannot run.",
    "PARTIAL", "(read 10 Dec 2026) the pages are built; the Backups page's own text says a restore “is a command on the server computer and never a button” (<code>server/encore_server/encore_server/web/backups.js:101</code>), the older rule, against W-09 and D-61 (Restore as a button after a question). <strong>Seen on build 183 (a browser on a clean test server, 9 Dec 2026, W-04 Backups):</strong> the page offers Back up now but says \"This page cannot make a backup yet\" until a helper is installed on the server computer (<code>sudo encore helper install</code>). <strong>Library page: walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: there is none</strong> (the side list holds Home, People, Away from home, Backups; <code>design-captures/W-02/home-1440.png</code>). The same server's Home page lists nine status lines as plain text with no state colour beyond a small dot (see REQ-VIS-08).",
    "Each page in each state; the new W-09 states after approval.", "Walk + tests.", "inventory W-04, W-09; <code>docs/22</code>, <code>docs/35</code>, <code>docs/36</code>."))
b.append(C("REQ-HST-06", "Settings: the switches the app follows", "SHOULD",
    "The Host's settings page shall hold the server's name and colour and the feature switches the app follows; a switch the server cannot honour shall say so in words.",
    "WRONG", "walked 10 Dec 2026 on the rig, build 183, <code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-13: with the Host\u2019s catalogue switch off, search and the artist page still showed the catalogue\u2019s songs, because the phone asks api.deezer.com itself (<code>app/lib/data/catalogue/deezer_client.dart</code>); the switch does not reach the phone. " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the admin site has <strong>no Settings page</strong> at all, so no name, colour or switch can be set there (<code>design-captures/W-02/home-1440.png</code>). " + BUILT,
    "A switch is changed and the app follows it at its next refresh; an unhonourable switch says why.", "Walk + test.", "inventory W-07; <code>docs/35</code>."))
b.append(C("REQ-HST-07", "Logs and diagnostics", "MUST",
    "The logs page shall show what the server has been saying, let the Host copy it to send to somebody, and show the versions; it shall never show a password, key or login link.",
    "MISSING", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the admin site\u2019s side list holds Home, People, Away from home, Backups and Sign out: no Logs or diagnostics page at four widths (<code>design-captures/W-02/home-1440.png</code>; <code>server/encore_server/encore_server/web/admin.js:53</code> lists the pages that exist). The server does log, and writes its version into <code>GET info</code> (<code>server/encore_server/encore_server/routes/info.py:43</code>), but the Host has no page to read or copy either.",
    "A log with a sign-in in it shows no secret.", "Test + inspection.", "inventory W-08; REQ-NFR-34, 42."))
b.append(C("REQ-HST-08", "The join page", "MUST",
    "A browser that opens an invitation link shall show what to do in each case: valid, used, expired, the app is not installed (download it), the app opens.",
    "EXISTS", BUILT,
    "Each case is reached with a test invitation.", "Walk.", "inventory W-05."))
b.append(C("REQ-HST-09", "The password reset page", "SHOULD",
    "A drawn password link shall open a page that sets a new password and says when the link is dead; the server's reset exists and has no client today.",
    "MISSING", "(read) the page does not exist (inventory W-10).",
    "A valid link sets a password; a dead link shows W-05's page.", "Test + walk.", "inventory W-10; <code>docs/36</code> section 6 (P3-16); <code>docs/32</code> AC-6, AC-24."))
b.append(C("REQ-HST-10", "The web player is parked", "COULD",
    "A browser player shall later offer everything of S-10 to S-52 at class X, using the one server rulebook; nothing in this baseline builds it.",
    "MISSING", "(read) parked (P6, ADR-R42).",
    "Not before it is un-parked.", "Later.", "inventory W-06; REQ-NFR-43."))
b.append(asbuilt.kept_card("HST", 11, "admin and installer pages"))
b.append(cards_new.gap_cards("HST") + cards_new.more_cards("HST"))
b.append(h2("4. State table"))
b.append(states([
    ("Installer: each page, working, done, a failed step", "existing drawings of W-01", "REQ-HST-02", "linked"),
    ("Health: all good / warning / failure / too early to tell", "existing drawings of W-02", "REQ-HST-03", "linked"),
    ("People: empty / loaded / invite made / removing", "existing drawings of W-03", "REQ-HST-04", "linked"),
    ("Library, away from home, backups, updates: loaded / working / failed", "existing drawings of W-04, W-09", "REQ-HST-05", "linked"),
    ("Settings: loaded / changed / cannot be honoured", "existing drawings of W-07; the YouTube row is D-4", "REQ-HST-06", "linked"),
    ("Logs: loaded / empty / long", "existing drawings of W-08", "REQ-HST-07", "linked"),
    ("Join page: valid / used / expired / not installed / app opens", "existing drawings of W-05", "REQ-HST-08", "linked"),
    ("Password reset: valid link / done", "existing drawings of W-10", "REQ-HST-09", "linked"),
    ("Jam link page (W-11): a whole link / address not confirmed / not a whole link", "JL-1 to JL-3, drawn here (no drawing existed)", "REQ-JAM-09", "drawn"),
]))
b.append(h2("5. Test cases owed"))
b.append(tests([
    ("TC-HST-01", "REQ-HST-01", "The table test over every operation (route against command)"),
    ("TC-HST-02", "REQ-HST-02", "install-e2e on a clean machine"),
    ("TC-HST-03 to 08", "REQ-HST-03 to 08", "Existing tests plus a walk of each page in a PC browser"),
    ("TC-HST-09, 10", "REQ-HST-09, 10", "After approval; later"),
    ("TC-HST-12", "REQ-HST-12", "Privacy tests on the server; the figures of a test server against a hand count"),
    ("TC-HST-13", "REQ-HST-13", "A server test with a small budget and a walk on a phone"),
    ("TC-HST-14", "REQ-HST-14", "Captures of every Host page at 360, 600, 840 and 1440 px and at 200 % zoom"),
]))
b.append(asbuilt.appendix("HST", "".join(b), "REQ-HST-11"))
page("req-hst.html", "The Host's pages and the installer (REQ-HST)", "The Host's pages",
     "The installer wizard and the Host's admin pages",
     "The installer, the admin pages (health, people, library, backups, updates, settings, logs), the join page and the reset page. Browser pages for phone, tablet and PC (D-93). Carried from <code>docs/15</code>, <code>36</code> and the inventory.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor ruled on 22 Dec 2026: approved except the cards in index.html section 6.</strong> Pages: <code>W-01</code> to <code>W-10</code> (<code>W-11</code> belongs to the Jam). \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("hst written")
