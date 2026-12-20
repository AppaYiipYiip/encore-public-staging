"""Regenerates docs/requirements/02-coverage.html from the screen inventory and the pages that exist."""
import html
import os
import re

from gen import cell_is_built

import os as _os
R = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # docs
OUT = R + "/requirements"
inv = open(R + "/design/00-screen-inventory.md", encoding="utf-8").read()
rows = re.findall(r"^\| ((?:S|W)-\d+) \| (.*?) \| (.*?) \|", inv, re.M)
today = {}
for i, title, td in rows:
    if i not in today:
        today[i] = td

names = {
'S-01': 'Welcome: find my server', 'S-02': 'Join an invitation', 'S-03': 'Sign in', 'S-04': 'Sign in again', 'S-05': 'Who is listening (profiles)', 'S-06': 'Bring your music', 'S-07': 'Pick a server', 'S-08': 'Sign in on a TV with a code',
'S-10': 'Home', 'S-11': 'Search', 'S-12': 'Search results', 'S-13': 'Genre or mood page', 'S-14': 'Your Library', 'S-15': 'Liked Songs', 'S-16': 'Downloaded', 'S-17': 'Playlist', 'S-18': 'Album', 'S-19': 'Artist', 'S-20': 'Imported playlist', 'S-21': 'Discography / Show all', 'S-22': 'Create (the + menu, new playlist)', 'S-23': 'Recently played', 'S-24': "What's new (the news channel)", 'S-25': 'Song credits', 'S-26': "A person's profile", 'S-27': 'The profile menu', 'S-28': 'Your account / edit profile',
'S-30': 'Mini player', 'S-31': 'Now playing', 'S-32': 'Lyrics', 'S-33': 'Queue', 'S-34': 'Song menu and Add to playlist', 'S-35': 'Sleep timer and equalizer', 'S-36': 'Devices: play here, play there', 'S-37': 'Share',
'S-50': 'Jam', 'S-51': 'People on this server', 'S-52': 'Year in Music', 'S-53': 'Friend activity', 'S-54': 'Taste match', 'S-55': 'Nearby speaker', 'S-57': 'Friends', 'S-58': 'Add a friend', 'S-59': 'Invite friends to a Jam',
'S-60': 'Import', 'S-61': 'Requests',
'S-70': 'Settings', 'S-71': 'Your server', 'S-72': 'The settings pages', 'S-73': 'People and household', 'S-74': 'About and diagnostics', 'S-75': 'Language and accessibility options',
'S-90': 'Connection strip (every outage)', 'S-91': 'Failed edits', 'S-92': 'A permission is needed', 'S-93': 'Update needed', 'S-94': 'Lock screen, notification and car', 'S-95': "A download's notification", 'S-96': "A download's sheet and removal question",
'W-01': 'Installer wizard', 'W-02': 'Admin: health', 'W-03': 'Admin: people and invitations', 'W-04': 'Admin: library, away from home, backups, updates', 'W-05': 'Join page for a person without the app', 'W-06': 'The web player (parked)', 'W-07': 'Admin: settings', 'W-08': 'Admin: logs and diagnostics', 'W-09': 'Admin: the pages the new rules change', 'W-10': 'Password reset page', 'W-11': 'Jam link page'}
area_of = {}


def put(a, ids):
    for i in ids:
        area_of[i] = a


put('ONB', ['S-01', 'S-02', 'S-03', 'S-04', 'S-07', 'S-08', 'S-90', 'S-91', 'S-92', 'S-93'])
put('ACC', ['S-05', 'S-27', 'S-28', 'S-73'])
put('BRW', ['S-10', 'S-13', 'S-14', 'S-19', 'S-21', 'S-23', 'S-24', 'S-25'])
put('SRC', ['S-11', 'S-12'])
put('LST', ['S-15', 'S-17', 'S-18', 'S-22'])
put('DLD', ['S-16', 'S-95', 'S-96'])
put('PLR', ['S-30', 'S-31', 'S-32', 'S-33', 'S-34', 'S-35', 'S-36', 'S-37', 'S-94'])
put('JAM', ['S-50', 'S-59', 'W-11'])
put('GRP', ['S-55'])
put('SOC', ['S-26', 'S-51', 'S-52', 'S-53', 'S-54', 'S-57', 'S-58'])
put('IMP', ['S-06', 'S-20', 'S-60', 'S-61'])
put('SET', ['S-70', 'S-71', 'S-72', 'S-74', 'S-75'])
put('HST', ['W-01', 'W-02', 'W-03', 'W-04', 'W-05', 'W-06', 'W-07', 'W-08', 'W-09', 'W-10'])
missing = [i for i in today if i not in area_of]
assert not missing, missing
assert set(names) == set(today), set(names) ^ set(today)

# code, name, covers, stories, material, complaint
areas = [
('LST', 'Lists and playlists', 'Liked Songs, playlist, album lists, create; the list engine all lists share; playlist picture and visibility', 'US-11, US-20, US-21', '<code>docs/03a</code>, <code>docs/design/00-screen-inventory.md</code>, N-13, N-25, N-56', 'Slow scrolling in a playlist, which was fixed once and came back (owner, 9 Dec 2026)'),
('JAM', 'Jam', 'Listening together, adding music, inviting friends, the Jam page and its link', 'US-61, US-66, US-73', '<code>docs/13</code>, <code>docs/tasks/P4-full-feature-set.md</code> (P4-02), D-69, D-70, D-76', 'The way music is added; the personal queue entering the Jam; menus saying "queue"; "basically at alpha"; invite friends without a code (owner, 5 and 9 Dec 2026)'),
('PLR', 'Player', 'Mini player, now playing, lyrics, queue, song menu, sleep timer, devices, share, lock screen and car', 'US-12, US-13, US-15, US-16, US-70, US-71, US-76', '<code>docs/33</code>, <code>docs/13</code>, <code>docs/23</code>', 'Opening the app shows no songs and says "close the app and open it again" (owner, 9 Dec 2026)'),
('SRC', 'Search', 'Search and results, ranking, filters, offline search', 'US-10', '<code>docs/19</code>', '—'),
('ONB', 'First run, connecting and messages', 'Welcome, joining, signing in, the connection strip and every outage message, permissions, update needed', 'US-01 to US-05', '<code>docs/31</code>, <code>docs/15</code>, <code>docs/32</code>', 'The same dead end as the player: no way out when nothing loads (owner, 9 Dec 2026)'),
('ACC', 'Accounts, people and invitations', 'Profiles on one phone, the profile menu, the account and its picture, people and household', 'US-03, US-04, US-40, US-41, US-74', '<code>docs/32</code>, <code>docs/21</code>', 'A profile picture (owner, 9 Dec 2026)'),
('SOC', 'Friends, profiles and social', 'Friends on this server and on other servers, a person\'s profile and what is private, Year in Music, friend activity, taste match', 'US-62, US-64, US-65, US-72', '<code>docs/13</code> section 4, <code>docs/20</code>, <code>docs/21</code>', 'Friends on any server, profiles with private parts, a picture (owner, 9 Dec 2026)'),
('DLD', 'Downloads and offline', 'The downloaded list, download notifications and sheets, storage, songs that cannot be downloaded', 'US-14, US-22, US-63', '<code>docs/23</code>, <code>docs/33</code>, P2-22, N-13', 'Songs that fail because the server has no Google sign-in; one notification per playlist every time the app opens (owner, 9 Dec 2026)'),
('GRP', 'Nearby speaker', 'Phones near each other playing one song as one speaker, with no internet needed', 'new (owner, 9 Dec 2026)', '<code>docs/13</code> (the Jam clock), <code>docs/23</code>', 'A speaker made of friends\' phones when out (owner, 9 Dec 2026)'),
('BRW', 'Home, browse and library', 'Home, genre pages, your library, artist page, discography, recently played, news, credits', 'US-60', '<code>docs/20</code>', '—'),
('IMP', 'Import and requests', 'Bring your music, imported playlists, import, requests', 'US-05, US-30, US-31', '<code>docs/23</code>, <code>docs/19</code>', '—'),
('HST', "The Host's pages and the installer", 'Installer wizard, the admin pages, the join page, the reset page', 'US-01, US-02, US-40, US-42, US-50 to US-52', '<code>docs/15</code>, <code>docs/36</code>, <code>docs/22</code>', '—'),
('SET', 'Settings and about', 'Settings and its pages, your server, about and diagnostics, language and accessibility', '—', '<code>docs/35</code>, <code>docs/16</code>', '—'),
('SRV', 'Server platform (no screens)', 'The API and live channel, data model and migration, security and roles, the YouTube source, keeping songs, operations', 'all', '<code>docs/17</code>, <code>docs/18</code>, <code>docs/21</code>, <code>docs/22</code>, <code>docs/24</code>', '—'),
('REC', 'Suggestions, radio and shuffle (no screens of its own)', 'Home shelves, mixes, radio, Smart Shuffle and the kinds of shuffle, search and suggestions on the server, Not for me, and the controls over them', 'US-60', '<code>docs/20</code>, <code>docs/35</code>, <code>docs/17</code> (recs)', 'A recommendation system and the kinds of shuffle Spotify has (owner, 9 Dec 2026, D-80)'),
('VIS', 'Visual quality (no screens of its own)', 'A design review of the real pictures: what looks unfinished in the app and the server pages, with drawings of the fix', 'all', '<code>docs/16</code>, the atlas', 'A visually appealing app and server (owner, 9 Dec 2026, D-80)'),
('INS', 'Installing Encore (no screens of its own)', 'The installer in both doors, where it runs (Linux, a virtual machine, Windows, a Raspberry Pi), what the person already has (a folder, Navidrome, Plex), Soulseek set up for them, lossless first', 'US-01, US-02', '<code>docs/15</code>, <code>docs/35</code>, <code>docs/36</code>, D-61', 'A quick simple visual installer; slskd is too hard for most people; a Windows laptop, a Raspberry Pi, a VM; an existing Navidrome or Plex (owner, 9 Dec 2026, D-80)'),
('CLT', 'Other clients and voice (no screens)', 'The one contract for a browser, an iOS app, Android TV, voice assistants and other music players: design for them, not building for them', 'new (owner, 9 Dec 2026, D-79)', '<code>docs/04</code> section 8 (ADR-R38), <code>docs/17</code>', '—'),
]
PAGE = {'LST': 'req-playlist.html', 'JAM': 'req-jam.html'}
for a in areas:
    PAGE.setdefault(a[0], f'req-{a[0].lower()}.html')
written = {a[0] for a in areas if os.path.exists(os.path.join(OUT, PAGE[a[0]]))}
nS = sum(1 for i in today if i[0] == 'S')
nW = sum(1 for i in today if i[0] == 'W')


def pill(ok):
    return '<span class="pill p-draft">DRAFT 0.1</span>' if ok else '<span class="pill s-missing">NOT WRITTEN</span>'


cross = {
    'S-11': 'Jam changes this screen: the "Adding to the Jam" bar (REQ-JAM-04). Specify its states and words before JAM passes G3. Visual quality: Browse all shows what the library has (REQ-VIS-04).',
    'S-12': 'Jam changes this screen: a tap adds to the end with a tick (REQ-JAM-04, 05). Specify before JAM passes G3.',
    'S-33': 'Jam changes this screen: the queue says "the Jam" inside one (REQ-JAM-06). Specify before JAM passes G3. Suggestions add the sparkle badge, Add to the list and Not for me on a suggestion (REQ-REC-12, 16; drawing REC-1).',
    'S-34': 'Jam changes the words of this menu (REQ-JAM-06). Specify before JAM passes G3. Suggestions add Go to radio and Not for me to this menu (REQ-REC-14, 16).',
    'S-17': 'Menu words in a Jam: REQ-JAM-06. Visibility and picture: REQ-PLY-14, 15. A read-only mode for a playlist a friend shared: REQ-SOC-09. A mix opens as a read-only kind of this page (REQ-REC-09; drawing REC-3).',
    'S-18': 'Menu words in a Jam: REQ-JAM-06.',
    'S-57': 'The Jam invitation picks friends from this screen (REQ-JAM-18).',
    'S-28': 'Social changes this screen: the profile picture and the "Who can see" rows (REQ-SOC-06, 10, 12; drawing F-4). Specify before ACC passes G3.',
    'S-70': 'Nearby speaker adds one row to Settings (REQ-GRP-01; drawing G-1). Specify before SET passes G3.',
    'S-30': 'Nearby speaker adds one line to the mini player while a group runs (REQ-GRP-01; drawing G-3). Specify before PLR passes G3.',
    'W-07': 'Downloads adds an Advanced row for the YouTube account (REQ-DLD-05; drawing D-4). Specify before HST passes G3.',
    'S-24': 'Jam invitations arrive here (REQ-JAM-18; drawing J-6). Specify before BRW passes G3.',
    'S-51': 'Friends: the list of people gains Add friend (REQ-SOC-02); owner controls are kept (REQ-SOC-13).',
    'S-10': 'Suggestions add shelves: Made for you, Because you play, Rediscover, Not in your library yet (REQ-REC-07; drawing REC-2). Specify before BRW passes G3. Visual quality: Home must never be half empty (REQ-VIS-02; drawing V-1).',
    'S-31': 'Suggestions change the shuffle button: three states, a sparkle badge on a suggestion (REQ-REC-10, 12, 26). Specify before PLR passes G3. Visual quality: the lyrics card was looked at and kept as the design the owner chose (REQ-VIS-06).',
    'S-72': 'Suggestions add the shuffle style, Smart Shuffle and the Suggestions controls to Playback and Privacy (REQ-REC-10 to 12, 17; drawing REC-4). Specify before SET passes G3.',
    'S-19': 'Visual quality: the artist page gains Popular and fills its page (REQ-VIS-05).',
    'S-01': 'Visual quality: lead with one way in (REQ-VIS-10).',
    'W-02': 'Visual quality: the admin Home as cards that say what to do (REQ-VIS-08; drawing V-3).',
    'W-01': 'Visual quality: a welcome frame with a progress line (REQ-VIS-09).',
    'S-26': 'Written by SOC (REQ-SOC-05, 06).',
    'W-11': 'Drawn on the Host page (drawings JL-1 to JL-3, REQ-JAM-09): the page a Jam link opens in a phone browser had no drawing.',
}
out = [f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Encore requirements: every area and screen</title>
<link rel="stylesheet" href="req.css">
</head>
<body>
<div class="layout"><main>
<p class="small"><a href="index.html">Baseline</a> › Phase 2: Analysis</p>
<h1>Every area and every screen: what is written</h1>
<p class="lead">The whole product on one page: {len(areas)} areas, {nS + nW} screens and pages ({nS} phone screens <code>S-nn</code>, {nW} pages of the server <code>W-nn</code>), and for each whether a requirements page exists. This page is the check against forgetting: <code>python docs/requirements/check.py</code> fails if a screen of <code>docs/design/00-screen-inventory.md</code> is missing here. Every control the code contains today is listed on <a href="controls-asbuilt.html">the as-built controls page</a>.</p>
<div class="banner"><strong>DRAFT 0.1 · 9 Dec 2026.</strong> {len(written)} of {len(areas)} areas are written as drafts. "Built or not" comes from the inventory's "Today" column and was not re-checked screen by screen; where an area page is written, its own "Today" lines were read in the code.</div>

<h2>1. The areas, in the order they are written and then built</h2>
<div class="tablewrap"><table>
<tr><th>Order</th><th>Area</th><th>Covers</th><th>Stories</th><th>Existing material to carry over</th><th>Complaint or wish on record</th><th>Requirements page</th></tr>''']
for n, (code, name, covers, stories, material, compl) in enumerate(areas, 1):
    ok = code in written
    link = f'<a href="{PAGE[code]}">{code}: written</a>' if ok else '—'
    out.append(f'<tr><td class="num">{n}</td><td><strong>{html.escape(name)}</strong><br><code>{code}</code></td><td>{covers}</td><td>{stories}</td><td>{material}</td><td>{compl}</td><td>{pill(ok)}<br>{link}</td></tr>')
out.append('</table></div>')
out.append('<p class="small">"Complaint or wish on record" lists only what the owner has said in words that are quoted in the repository or in this baseline. An empty cell does not mean nothing is wrong: the register <code>docs/tasks/AUDIT-BUILT-2026-11-05.md</code> holds the findings of what is built (B-nn).</p>')
out.append('''<div class="callout warn"><p><strong>Cross-area rule (gate G3).</strong> An area may not pass design approval while it changes a screen that belongs to another area, unless the changed parts of that screen (states, words, drawing) are specified, either on its own page or first in the other area. This is why some screens below carry a "Cross-area" line: another area changes them. It stops a screen from being changed by an area that never drew it, which is how the second search in the Jam (B-169) happened.</p></div>''')
out.append('<h2>2. Every screen and page</h2>')
out.append('<p>Titles are the inventory\'s. "Built?" is the inventory\'s own word for whether a screen exists (<em>not built</em> = "new" or "not built" there). The state letters to draw for each screen are in the inventory; this baseline draws every one of them, or links the existing drawing, when the screen\'s area is written.</p>')
out.append('<div class="tablewrap"><table><tr><th>ID</th><th>Screen or page</th><th>Area</th><th>Built?</th><th>Requirements</th></tr>')
for i in sorted(today, key=lambda x: (x[0], int(x[2:]))):
    td = today[i]
    if not cell_is_built(td):
        built = '<span class="pill s-missing">not built</span>'
    elif "redraw proposed:" in td:
        built = '<span class="pill s-exists">built</span> <span class="pill s-partial">(redraw proposed, not built yet)</span>'
    else:
        built = '<span class="pill s-exists">built</span>'
    a = area_of[i]
    ok = a in written
    req = f'<a href="{PAGE[a]}">{a}: draft</a>' if ok else '<span class="pill s-missing">NOT WRITTEN</span>'
    extra = ''
    if i in cross:
        extra = f'<br><span class="small"><strong>Cross-area:</strong> {cross[i]}</span>'
    out.append(f'<tr><td class="id">{i}</td><td>{html.escape(names[i])}</td><td><code>{a}</code></td><td>{built}</td><td>{req}{extra}</td></tr>')
out.append('</table></div>')
out.append('''<h2>3. What is not on any screen but still needs requirements</h2>
<ul>
<li>Server behaviour with no screen of its own: the YouTube source and its pacing, keeping songs, the live channel, backups, updates (area <code>SRV</code>).</li>
<li>Android's own surfaces: the lock screen, the notification shade, Android Auto (S-94, area <code>PLR</code>), and the notifications the app raises (area <code>DLD</code> for downloads, <code>ONB</code> for everything else).</li>
<li>The words: every sentence a person reads is a requirement of its screen (a copy deck per area, written with the drawings).</li>
<li>Things only the later clients need (browser, television, iPhone) and later kinds of audio (audiobooks, podcasts): kept possible by REQ-NFR-43, not specified yet.</li>
</ul>
</main></div>
<script src="req.js"></script>
</body>
</html>
''')
with open(OUT + "/02-coverage.html", "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(out))
print("coverage written;", len(written), "areas written;", nS, "S,", nW, "W")
