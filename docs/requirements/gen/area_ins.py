from carry import *
from diagrams import *

b = []
b.append(decided([
    "<strong>The owner's words (D-80), as written:</strong> \"slskd can be hard for non it people and we need to do their job for them . a quick simple visual installer\"; \"a person can chose to have a vm where they install the container, or just the container directly\"; the container \"would work on a spare windows laptop, a raspersby pi, a linux vm\"; \"a user might already have navidrom installed, or already be using plex and moving to our solution, or might not be interested in slsks or idk . so many options, thatrs why the instlaler is there\"; \"user can either install using cli or ui\". This page is the whole decision tree in one place.",
    "<strong>Most of it was already on paper, in four documents, and is carried here, not redone:</strong> the pages of the install and first run (<code>docs/15</code>), the add-on model with its three states and its plain risk text (<code>docs/35</code>), the two doors and the button installer with the ready-made server image (<code>docs/36</code> section 5, P3-21 and P3-23), and the rule that every Host action is a button and a command (D-61). What those left open, and this page fills, is listed in section 2.",
    "<strong>Where the roadmap and the owner's wish disagree, this page designs now and leaves the build order alone.</strong> D-58 puts the Raspberry Pi (ARM) and other machines in Later; the owner now expects a spare Windows laptop and a Raspberry Pi to work. The pattern is D-79's: design for it now, do not build for it before its turn. <strong>Closed, not open</strong> (D-88): designed now (REQ-INS-05, 06), built in D-58's order. Today the script refuses any computer that is not 64-bit Intel or AMD, in a sentence (<code>install.sh</code>).",
    "<strong>The rule for Soulseek, from <code>docs/35</code> rule 1 and the owner's \"do their job for them\":</strong> the installer does all the work of setting slskd up, but it never switches on sharing, and never opens the router, without a plain sentence and a yes. Doing the person's job means doing the setting up, not deciding the legal and privacy question for them.",
    "<strong>One decision is owed (A-9 in three questions; section 6):</strong> what the Soulseek source is for (upgrading songs already kept, as P4-04 has it, or also a new source for songs the person asks for), and whether it keeps the three programs the old design named (slskd, Lidarr and Soularr) or Encore asks slskd directly and drops the other two. <strong>A-10 was decided by the owner on 10 Dec 2026 (D-84):</strong> age-restricted YouTube songs are offered, with a burner Google account, the risks said plainly and the sign-in done on the server side (REQ-INS-20, 21); whether Google lets that sign-in through is the open question M-20. It does not block the rest. Two settings (what is shared by default, and where the person's Soulseek account comes from) are the advisor's picks written as PROPOSAL; the owner can overrule them at the review.",
]))

# ------------------------------------------------------------------ the tree
def d_tree():
    w, h, i = 960, 470, "ins1"
    o = [svg_open(w, h, "The installer's decision tree", i)]
    heads = [(10, "1 · The door"), (205, "2 · Where it runs"), (400, "3 · The music you have"), (595, "4 · Where songs come from"), (790, "5 · Done")]
    for x, t in heads:
        o.append(text(x + 80, 22, t, "zt"))
    col = lambda x, ys, items, cls="b": [box(x, y, 160, 54, *it, cls) for y, it in zip(ys, items)]
    # door
    o += [box(10, 120, 160, 60, "Buttons", "a page in the browser,|or an installer program", "b b-acc"), box(10, 230, 160, 60, "A command", "one line in a terminal", "b b-acc")]
    o.append(text(90, 320, "same questions, same defaults,", "nt")); o.append(text(90, 334, "every step can be resumed", "nt"))
    # where
    ys = [44, 118, 192, 266]
    o += col(205, ys, [("Linux computer", "or a machine that already|runs Docker (a NAS)"), ("A virtual machine", "from a ready image|(Proxmox and the like)"), ("A Windows laptop", "Docker Desktop on WSL 2|design only"), ("A Raspberry Pi", "needs an ARM image|design only, Later")])
    o.append(box(205, 340, 160, 54, "A Linux virtual machine", "= the first row inside it", "b b-dash"))
    # music
    o += col(400, [44, 118, 192, 266], [("No music yet", "an empty library"), ("A folder of music", "read as it is"), ("An existing Navidrome", "Yours: used, never changed"), ("Coming from Plex", "the same folder, playlists|as lists; no ratings")])
    # sources
    o += col(595, [44, 118, 192, 266], [("YouTube", "on by default"), ("Soulseek", "slskd, Lidarr and Soularr set up|as one, after a yes; sharing off"), ("FLAC first", "disk cost shown first"), ("None of them", "your own files only")])
    o.append(box(790, 120, 160, 100, "A signed-in phone", "the link and a QR,|the health page says|what is working", "b b-ac"))
    for y in (74, 148, 222, 296):
        o.append(line(170, 150 if y < 200 else 260, 205, y, i))
    for xa, xb in ((365, 400), (560, 595)):
        xm = xa + 17
        o.append(line(xm, 71, xm, 293, i, arrow=False))
        for y in (71, 145, 219, 293):
            o.append(line(xa, y, xm, y, i, arrow=False))
        o.append(line(xm, 182, xb, 182, i))
    o.append(line(755, 182, 790, 170, i))
    o.append(text(480, 430, "Every box can be skipped or answered later; nothing already made is deleted by turning a source off (docs/35).", "mt"))
    o.append(text(480, 448, "Dashed = the same thing seen from another side. Raspberry Pi and Windows are design only (D-58, D-79).", "nt"))
    o.append("</svg>")
    return "".join(o)


b.append(h2("1. The decision tree", "tree"))
b.append(fig("ins-tree", "Diagram INS-1 · The questions, in the order a person meets them", d_tree(),
    "A person first picks a door, buttons or a command, and both ask the same questions with the same answers already filled in. Then where Encore runs: a Linux computer or a machine that already runs Docker, a virtual machine made from a ready image, a Windows laptop, or a Raspberry Pi. Then what music they have: none, a folder, an existing Navidrome, or music coming from Plex. Then where extra songs come from: YouTube, Soulseek, lossless first, or none of it. The end is a signed-in phone and a page that says what works."))

b.append(h2("2. What the earlier documents left open", "gaps"))
b.append('<div class="tablewrap">' + table(["Open in the earlier documents", "Where it is closed here"], [
    ("Soulseek is a grey \"later\" line with a risk text (<code>docs/35</code> section 2); nothing says what the installer does for the person, what it asks, what it must not do", "REQ-INS-09, 10"),
    ("A Windows 11 PC is \"research first, nothing decided\" (<code>docs/36</code> section 5); a Raspberry Pi is P3-17", "REQ-INS-05, 06"),
    ("\"Yours\" for the music server is drawn (P3-11) but what Encore needs from an existing Navidrome is not written", "REQ-INS-08"),
    ("Nothing is written about a person who comes from Plex", "REQ-INS-07"),
    ("FLAC from Soulseek or any source: the preference, and what it costs in disk, is not written (D-2 says each song is stored once)", "REQ-INS-11"),
    ("Where each branch can fail, in the person's words, and how long each takes", "REQ-INS-13"),
]) + "</div>")

# ------------------------------------------------------------------ the branches
b.append(h2("3. The four places it runs, branch by branch", "branches"))
b.append(p("One row per place. <em>The person gives</em> is what only the person can provide; everything else the installer does. Times are targets (PROPOSAL) until M-14 measures them on clean machines; nobody has published an install time for the products compared (<a href=\"08-research.html#R-23\">R-23</a>)."))
b.append('<div class="tablewrap">' + table(["Place", "What the installer does", "The person gives", "Target time (person / machine)", "What can fail, and the sentence"], [
    ("<b>Linux computer, or a machine that already runs Docker</b> (a spare PC, a NAS)",
     "Checks the computer (64-bit Intel or AMD, memory, free disk), installs Docker if missing after asking, downloads Encore (about 600 MB), starts it, prints the link and a QR (<code>docs/15</code> section 1; built as <code>install.sh</code>).",
     "The computer; a music folder if they have one; a name and a password for the owner.", "5 min of the person; 10 min of the machine",
     "\"This computer has 1 GB of memory; Encore needs at least 2 GB.\" \"No internet connection: check the cable or Wi-Fi and run the same line again.\" \"Something else already uses port 4533: run again with --port 4540.\" (the last exists today)"),
    ("<b>A virtual machine from a ready image</b> (Proxmox, VirtualBox and the like)",
     "None on the machine: the image already holds Linux, Docker and Encore; on first start it makes its own secrets and prints the link on its console (<code>docs/36</code> section 5, P3-21 and P3-23).",
     "Uploading the image with the hypervisor's own buttons, 4 GB of memory, 2 cores, a disk and the network bridge of the house.", "10 min of the person; 3 min of the machine",
     "\"The VM has no address: pick the network the rest of your house uses.\" Not built; the pictures for each hypervisor wall are P3-07."),
    ("<b>A Windows laptop</b> (design only)",
     "Checks each wall in words: virtualisation off in the firmware, the edition, WSL 2 missing, Docker Desktop missing; installs or enables what is missing after asking; imports the same server image; keeps the computer awake while on power and starts Encore when Windows starts, each after a yes; opens the firewall for the home network only, after a yes (REQ-INS-05).",
     "A Windows 11 computer with 8 GB of memory, and a yes to each change to their computer.", "15 min of the person; 15 min of the machine (a restart may be needed)",
     "\"Virtualisation is off. Here is the one setting to change, with a picture for your laptop's maker.\" \"Closing the lid stops your music server: choose what the lid does.\""),
    ("<b>A Raspberry Pi</b> (design only)",
     "Nothing until an ARM image exists (P3-17); then the same ready-image route written to a card, or the command on a 64-bit Pi OS (REQ-INS-06).",
     "A Pi 4 or newer with 4 GB, 64-bit Pi OS, a USB disk for the music (a card wears out and is slow).", "10 min of the person; 15 min of the machine",
     "Today the script says \"This computer is a aarch64 one. Encore installs on 64-bit Intel or AMD computers for now.\" (read in <code>install.sh</code>)"),
]) + "</div>")

# ------------------------------------------------------------------ requirements
b.append(h2("4. Requirements", "requirements"))
b.append(h3("The tree and the doors"))

# ---------------------------------------------------------------- new drawings (D-82)
def _card(icon, name, state, note=""):
    on = state == "on"
    grey = state == "grey"
    border = "#19E68C" if on else ("#3a3a44" if not grey else "#2a2a30")
    op = "0.42" if grey else "1"
    badge = ('<span style="position:absolute;right:4px;top:3px;color:#19E68C;font-size:11px">✓</span>' if on else
             ('<span style="position:absolute;right:4px;top:3px;color:#e8a33a;font-size:11px">!</span>' if state == "risk" else ""))
    return (f'<div style="position:relative;opacity:{op};background:#17171d;border:2px solid {border};border-radius:9px;padding:7px 4px 5px;text-align:center;min-height:62px">'
            f'{badge}<div style="font-size:19px;line-height:1.1">{icon}</div><div style="font-size:8.5px;font-weight:700;margin-top:3px;line-height:1.15">{name}</div>'
            f'<div style="font-size:7.5px;color:#9a9aa3;margin-top:2px">{note}</div></div>')


_grid = ('<div style="display:grid;grid-template-columns:repeat(6,1fr);gap:7px;position:relative">'
         + _card("▶", "Songs from YouTube", "on", "")
         + _card("◉", "Pictures and search", "on", "")
         + _card("◫", "Real albums", "risk", "off · risk")
         + _card("♪", "The music server", "on", "")
         + _card("▤", "Its web page", "risk", "off · risk")
         + _card("⇅", "Songs from Soulseek", "risk", "off · risk")
         + _card("⌂", "Away from home", "on", "Tailscale")
         + _card("⛁", "Backups", "on", "nightly")
         + _card("☍", "Friends on other servers", "grey", "later")
         + _card("↻", "Update at night", "off", "off")
         + _card("♫", "Lyrics", "on", "")
         + _card("✦", "Suggestions", "on", "")
         + _card("18", "Age-restricted songs", "risk", "off · risk")
         + pin(1, "left:33%;top:-9px") + '</div>')
ins_pick = browser("encore.local/install", ["1 Basics", "2 What you want", "3 Installing", "4 Ready"], "2 What you want",
    '<div style="font-size:16px;font-weight:800">What do you want Encore to do?</div>'
    '<div style="font-size:10.5px;color:#9a9aa3;margin:3px 0 9px">Switch on what you want. You can change any of it later. A <span style="color:#e8a33a">!</span> means it needs your attention first.</div>'
    + _grid +
    '<div style="position:relative;margin-top:8px;font-size:10px;color:#9a9aa3">' + 'Away from home needs a free Tailscale account you sign in to once. Songs from Soulseek, age-restricted songs, real albums and the music server’s page are off until you read what they involve.</div>'
    '<div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px;position:relative">' + pin(2, "left:80px;top:-10px") +
    '<span class="abtn" style="margin:0;background:#2a2a30;color:#fff">Go back</span><span style="font-size:10px;color:#9a9aa3">About 6 minutes · 2.1 GB</span><span class="abtn" style="margin:0">Continue →</span></div>')


def _stage(mark, txt, note="", col="#9a9aa3"):
    return (f'<div style="display:flex;gap:9px;align-items:center;padding:6px 0;border-bottom:1px solid #26262c"><span style="width:16px;text-align:center;color:{col};font-weight:800">{mark}</span>'
            f'<span style="flex:1;font-size:11.5px;color:{"#fff" if col != "#9a9aa3" else "#9a9aa3"}">{txt}</span><span style="font-size:10px;color:#9a9aa3">{note}</span></div>')


ins_run = browser("encore.local/install", ["1 Basics", "2 What you want", "3 Installing", "4 Ready"], "3 Installing",
    '<div style="font-size:16px;font-weight:800">Setting up your server</div><div style="font-size:10.5px;color:#9a9aa3;margin:3px 0 8px">About 5 minutes left. You can close this page; the installation goes on.</div>'
    '<div style="position:relative">' + pin(3, "right:110px;top:66px") +
    _stage("✓", "Checking this computer", "4 s", "#19E68C") + _stage("✓", "Getting Encore", "1.2 GB", "#19E68C") +
    _stage("◐", "Setting up your music server", "about 3 minutes", "#19E68C") + _stage("○", "Setting up Away from home", "") + _stage("○", "Opening your first-run page", "") + '</div>'
    '<div style="height:7px;background:#26262c;border-radius:4px;margin:12px 0 4px;position:relative">' + pin(4, "right:-4px;top:-8px") + '<div style="width:46%;height:7px;background:#19E68C;border-radius:4px"></div></div>'
    '<div style="font-size:10px;color:#9a9aa3">Unpacking the library files: 46 %</div>'
    '<div style="display:flex;gap:8px;margin-top:10px;position:relative">' + pin(5, "right:-4px;top:-6px") + '<span class="abtn" style="margin:0;background:#2a2a30;color:#fff">Stop</span><span class="abtn" style="margin:0">Keep going in the background</span></div>')

b.append(h3("New drawings (D-82)"))
b.append(frames([
    figure(ins_pick, "<b>Drawing INS-D1 · Choose what you want (the installer's page 2).</b> Drawn in Encore's own style after the owner's example, a grid of cards switched on or off: the twelve add-ons of docs/35 and age-restricted songs (D-84). The figures are examples.", [
        (1, "On, off and greyed cards; a ! on the ones that carry a risk, which open their text first and are never switched on by one tap. <em>REQ-INS-16</em>"),
        (2, "Go back and Continue; one line says what the choice costs in time and space. <em>REQ-INS-16</em>")]),
    figure(ins_run, "<b>Drawing INS-D2 · Installing, in real stages.</b> The page of step 3.", [
        (3, "A small motion on the stage that is running; a state on each; an honest estimate. <em>REQ-INS-18</em>"),
        (4, "A percent only when it is known. <em>REQ-INS-18</em>"),
        (5, "Stop where it is safe; the installation can go on with the page closed. <em>REQ-INS-18</em>")]),
]))
b.append(controls([
    K("A card (safe add-on): tap anywhere on it", "Z4", "Switches it on or off; a card it needs is switched on with it and says so", "I", "—", "REQ-INS-16", "MISSING"),
    K("A card with a risk: tap", "Z4", "Opens its text first; it is switched on only by Yes, turn it on", "I", "Its risk text", "REQ-INS-16, 19", "MISSING"),
    K("The i on a card", "Z5", "Opens what the add-on does, what it costs and what leaves the house", "I", "A text", "REQ-INS-16", "MISSING"),
    K("Next (page 1 of the choices)", "Z4", "Goes to page 2, How you and your people use it; nothing chosen is lost", "I", "Page 2 of the choices", "REQ-INS-16", "MISSING"),
    K("A choice's switch that has choices under it (Songs from YouTube, Pictures and search, Songs from Soulseek, Away from home)", "Z4", "On: the choices that depend on it appear under it, indented, at their defaults; off: they disappear and are switched off", "I", "—", "REQ-INS-16", "MISSING"),
    K("Go back", "Z4", "Returns to the page before; nothing chosen is lost", "I", "The page before", "REQ-INS-16", "MISSING"),
    K("Continue", "Z4", "Shows the summary and starts the installation", "L the summary is computed on the page", "Installing", "REQ-INS-16", "MISSING"),
    K("Stop (installing)", "Z4", "Stops at the next safe point and says what is half done", "S", "A stopped page with Start again", "REQ-INS-18", "MISSING"),
    K("Keep going in the background", "Z4", "Lets the page be closed; the installation continues and the result is on the first-run page", "I", "—", "REQ-INS-18", "MISSING"),
    K("Try again (a failed stage)", "Z4", "Runs that stage again; shows the log", "J", "The same stage", "REQ-INS-18", "MISSING"),
]))


def _warn(txt):
    return ('<div style="border:1px solid #e8a33a;background:#2a2010;border-radius:9px;padding:9px 11px;font-size:10.5px;line-height:1.45;margin:8px 0">' + txt + '</div>')


ins_yt1 = browser("encore.local/admin", ["Add-ons", "Age-restricted songs"], "Age-restricted songs",
    '<div style="font-size:16px;font-weight:800">Age-restricted songs from YouTube</div>'
    '<div style="font-size:10.5px;color:#9a9aa3;margin:3px 0 4px">YouTube only plays these to a signed-in account.</div>'
    + _warn('<b>Use a Google account you do not care about.</b><br>YouTube can lock or ban an account used this way, can ask for a phone number or a code, and Encore cannot promise it keeps working. Do not use your main account. Encore keeps the sign-in on this computer only, never on a phone, and you can delete it at any time.')
    + '<div style="position:relative;display:flex;gap:8px;margin-top:6px">' + pin(1, "right:-4px;top:-10px") + '<span class="abtn" style="margin:0;background:#2a2a30;color:#fff">Not now</span><span class="abtn" style="margin:0">I understand, open the sign-in window</span></div>'
    '<div style="position:relative;margin-top:10px;font-size:10px;color:#9a9aa3">' + pin(2, "right:-4px;top:-8px") + 'I already have a cookies file · Who may play these: only me</div>')

ins_yt2 = browser("encore.local/admin", ["Add-ons", "Age-restricted songs"], "Age-restricted songs",
    '<div style="font-size:16px;font-weight:800">Sign in to YouTube</div><div style="font-size:10.5px;color:#9a9aa3;margin:3px 0 8px">This is a browser window running on this computer. Type the account details here, not anywhere else.</div>'
    '<div style="position:relative;border:1px solid #3a3a44;border-radius:9px;background:#0b0b0f;height:150px;display:grid;place-items:center;font-size:11px;color:#9a9aa3">' + pin(3, "right:-4px;top:-8px") + 'The browser window of this computer appears here</div>'
    '<div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px;position:relative">' + pin(4, "right:-4px;top:-10px") + '<span class="abtn" style="margin:0;background:#2a2a30;color:#fff">Cancel</span><span style="font-size:10px;color:#9a9aa3">Close it with Done as soon as you are signed in</span><span class="abtn" style="margin:0">Done</span></div>')

b.append(h3("The sign-in for age-restricted songs (D-84)"))
b.append(frames([
    figure(ins_yt1, "<b>Drawing INS-D3 · The risk first, then the sign-in.</b> The add-on's page in the admin; the installer shows the same text.", [
        (1, "The risk said before any sign-in; nothing is switched on by this page alone. <em>REQ-INS-21</em>"),
        (2, "The cookies file is the fallback and the per-person rule sits here. <em>REQ-INS-21</em>")]),
    figure(ins_yt2, "<b>Drawing INS-D4 · The sign-in window.</b> A real browser on the server computer, shown in the page.", [
        (3, "An ordinary, unscripted browser: Google refuses automated and embedded ones. <em>REQ-INS-21</em>"),
        (4, "Done closes it, keeps only the cookies and deletes the rest. <em>REQ-INS-21</em>")]),
]))
b.append(controls([
    K("Age-restricted songs card: tap", "Z4", "Opens the risk text; the add-on is on only after the sign-in has worked", "I", "The page of INS-D3", "REQ-INS-20, 21", "MISSING"),
    K("I understand, open the sign-in window", "Z4", "Starts the browser on the server computer and shows it in the page", "S the window shows within 10 s, else a sentence", "INS-D4", "REQ-INS-21", "MISSING"),
    K("Done (sign-in window)", "Z4", "Closes the window, keeps the youtube.com cookies, deletes the browser profile", "S", "The add-on page, signed in", "REQ-INS-21", "MISSING"),
    K("I already have a cookies file", "Z4", "Takes a cookies.txt from the Host; same storage and same risk text", "S", "The add-on page, signed in", "REQ-INS-21", "MISSING"),
    K("Sign out and delete", "Z4", "Deletes the cookies from the server; asks first", "I", "The add-on page, signed out", "REQ-INS-21", "MISSING"),
    K("Who may play these", "Z4", "The Host and, if switched on, named members; off for members by default", "I", "—", "REQ-INS-21", "MISSING"),
]))

b.append(P("REQ-INS-01", "One decision tree, every branch resumable and skippable", "MUST",
    "The installer, in either door, shall ask its questions in the order of diagram INS-1, with a sensible answer already chosen for each so that Continue always works; every question shall be skippable and answerable later from the admin pages, except where it runs and the first account's name and password, which can never be skipped; and closing the page or the terminal, or losing power, shall leave an installation that continues from the last finished step when the installer is run again.",
    "PARTIAL", "(read) the eight-page wizard is drawn (<code>docs/15</code>, W-01) and the first-run routes exist (<code>routes/setup.py</code>); <code>install.sh</code> says running it again is safe. The questions about Soulseek, Plex and an existing Navidrome are not in it. Not walked.",
    "On a clean machine, the installer is stopped after each step in turn and started again: it resumes at that step and ends with the same installation as an uninterrupted run (compared by the CI job of <code>docs/36</code> section 5); every skipped question is found on the admin Settings page; the first account's name and password cannot be skipped (Continue refuses in a sentence while either is empty).",
    "The install-e2e job with an interruption after each step, <code>TC-INS-01</code>.",
    "<code>docs/15</code> principles (\"one decision per page ... nothing is lost if the browser is closed\"); the tree and the resume guarantee on every branch are this page's.",
    reuse="<code>docs/15</code>; the wizard W-01."))
b.append(C("REQ-INS-02", "Two doors, one answer: buttons and a command with the same questions and defaults", "MUST",
    "Every question of the installer shall exist as a page of the button door and as a flag of the command, with the same default, the same refusal sentences and the same result, and a test shall fail when one door lacks a question the other has.",
    "PARTIAL", "(read) the command takes <code>--yes --owner --owner-password-file --name --music-dir --port --dir --image --tag</code> (<code>install.sh</code>); the button door is drawn, not built. None of the questions in section 5 of this page has a flag yet.",
    "A table test lists every question; for each, the page, the flag and the default are present and equal; installing by flags and by pages on two clean machines gives the same names in <code>.env</code> and the same <code>GET info</code>.",
    "The table test and the CI comparison of <code>docs/36</code>, <code>TC-INS-02</code>.",
    "D-61 (owner, 5 Nov 2026: the button door and the command door are equal) and <code>docs/36</code> section 1 (\"an operation with a door missing is a failing test\").",
    reuse="<code>docs/36</code> section 1; <code>install.sh</code>."))
b.append(h3("Where it runs"))
b.append(C("REQ-INS-03", "A Linux computer, or any machine that already runs Docker", "MUST",
    "On a 64-bit Intel or AMD Linux computer, and on a machine that already runs containers (a NAS, Unraid, TrueNAS, Synology), a person shall be able to install by one line, by the button installer, or by a documented compose file with the list of its variables, and get the same installation.",
    "PARTIAL", "(read) <code>install.sh</code> and <code>deploy/compose.yaml</code> exist and the CI installs on a clean Ubuntu; the compose file's variables are not published as a list for a person who skips the script; no NAS was tried.",
    "The one line, the compose file and the (future) button installer each produce an installation whose <code>encore status</code> is the same; a page lists every variable with its default.",
    "CI install-e2e + inspection of the page, <code>TC-INS-03</code>.",
    "<code>docs/15</code> section 1 and <code>docs/36</code> section 5 (\"Everyone else: the command door and the website guide\").",
    reuse="<code>install.sh</code>; <code>compose.yaml</code>."))
b.append(C("REQ-INS-04", "A virtual machine from a ready image", "SHOULD",
    "A person who runs a hypervisor shall be able to download one image, create a machine from it with the hypervisor's own buttons, start it and open the link printed on its console, with no secret baked into the image (each machine makes its own at first start).",
    "MISSING", "(read) designed (<code>docs/36</code> section 5, P3-21, P3-23); not built. The owner's own host is the first target and P3-07 verifies the hypervisor's buttons.",
    "A machine made from the image on the test hypervisor reaches the same installation as the command (compared by the CI job) and two machines from the same image share no secret.",
    "The CI comparison + a walk on the test hypervisor, <code>TC-INS-04</code>.",
    "<code>docs/36</code> section 5 (the appliance).",
    reuse="<code>docs/36</code> section 5."))
b.append(P("REQ-INS-05", "A Windows laptop: design now, build in its turn", "SHOULD",
    "On Windows 11 the installer shall be a program that costs nothing to publish (D-86): it is not signed with a bought certificate, so until a free signing for open-source projects is granted (<a href=\"08-research.html#R-71\">R-71</a>, applied for when the program exists) Windows shows its own warning when it is opened, and the download page draws that warning and says in one sentence why it appears and what to click (More info, then Run anyway). It checks each wall in words (virtualisation off, edition, WSL 2, Docker Desktop, 8 GB of memory), and for each one found tells the person what to change, changes it only after a yes, and imports the same server image; it shall also, each after a yes, keep the computer from sleeping while on power, start Encore when Windows starts, and allow the home network (not the internet) through the firewall; it shall show Docker Desktop's terms as they are on the day (free for personal use and for companies under 250 employees and 10 million US dollars, <a href=\"08-research.html#R-30\">R-30</a>) without deciding them for the person, and name the alternative the design weighed (a Linux distribution under WSL carrying the engine without Docker Desktop, <code>docs/36</code>).",
    "UNKNOWN", "(read) nothing exists; <code>docs/36</code> says \"research first, nothing decided\". Whether Windows 11 Home runs Docker Desktop's Linux containers today was not settled (R-30); the Docker page lists Pro, Enterprise and Education.",
    "On a clean Windows 11 Pro machine and on a Home machine (if it is supported) the installer ends with a signed-in phone; each wall is met once on purpose (virtualisation off, no WSL) and each is answered by the sentence; closing the lid with the setting on leaves the server running.",
    "Walks on clean Windows machines, M-14, <code>TC-INS-05</code>.",
    "The owner expects a spare Windows laptop to work (D-80) and buys nothing (D-86), so the certificate a Windows program usually carries is not bought. Sleep, the lid and a start at sign-in are the three things that make a laptop a bad server by default; the order of the walls is ours. D-58 puts this in Later: nothing is built before its turn.",
    reuse="<code>docs/36</code> section 5, \"Second target\"."))
b.append(P("REQ-INS-06", "A Raspberry Pi: design now, build in its turn", "COULD",
    "A Raspberry Pi 4 or newer with 4 GB shall be a supported Host once ARM images exist (P3-17): the same ready-image route written to a card, or the command on a 64-bit Pi OS; the installer shall say that the music belongs on a USB disk and not on the card, and shall refuse a 32-bit system in a sentence.",
    "MISSING", "(read) <code>install.sh</code> stops on anything but x86_64 with a sentence; the images are built for Intel and AMD only; the recommendations pass has a stated cost on a Pi 4 class machine (REQ-REC-20).",
    "On a Pi 4 with 4 GB, a fresh card and a USB disk the installer ends with a signed-in phone and the suggestions pass (M-13) fits its budget.",
    "Walk on a Pi, M-13 and M-14, <code>TC-INS-06</code>.",
    "The owner expects it (D-80); the roadmap has it in Later (D-58) and the ARM image is P3-17. COULD for that reason.",
    reuse="P3-17; <code>install.sh</code> architecture check."))
b.append(h3("What the person already has"))
b.append(P("REQ-INS-07", "Coming from Plex: the music is the same files, the playlists come as lists, the ratings do not come", "SHOULD",
    "For a person who uses Plex, the installer shall point Encore at the folder Plex already reads (read-only), offer to import their playlists from M3U files they exported (and say how Plex users make them: Plex has no export of its own, <a href=\"08-research.html#R-32\">R-32</a>), and say in one sentence what does not come across: ratings, play counts and play history live in Plex's database and have no way out that was found.",
    "UNKNOWN", "(read) the folder and the playlist import (REQ-IMP) exist; nothing is written for Plex; whether Navidrome matches the entries of a list when the folder is mounted at another path was not read (R-33).",
    "A made-up Plex library's files are pointed at and listed; an M3U exported by a community tool imports with at least 95 % of its entries matched and the unmatched ones listed by name; the sentence about ratings is on the page.",
    "A walk with a made-up Plex library and an exported list, <code>TC-INS-07</code>.",
    "The owner expects people to arrive from Plex (D-80). What can and cannot leave Plex is from forum threads and project pages read as search summaries (R-32), so the 95 % is ours and the claim \"no way out\" is the limit of what was found.",
    reuse="REQ-IMP; Navidrome's playlist import (R-33)."))
b.append(C("REQ-INS-08", "An existing Navidrome is used, never changed", "MUST",
    "A person who already runs Navidrome shall be able to choose \"I already have a music server\" and give its address and an administrator's login; Encore shall check it (the version, the login, how many songs it holds, that it can reach the folder it needs for the songs it keeps), use it, and never change what it holds beyond the one folder Encore owns; <code>encore uninstall</code> shall leave it exactly as it was; the add-on shall show an address, an account and a health line, and say in words when its password has changed.",
    "PARTIAL", "(read) the music server is run by Encore's own compose file (the add-on <code>music-server</code> is built as <em>runs</em>); <em>Yours</em> is planned as P3-11 and its form is not drawn. The server today makes its own Navidrome account at install (<code>ENCORE_NAVIDROME_ADMIN_USER</code>).",
    "With a Navidrome on another container holding the rig's 22 songs, the wizard accepts its address and login, lists the 22 songs and plays one; a wrong password gives the sentence; uninstalling changes no file or setting of that Navidrome (compared by a snapshot).",
    "A walk against a second Navidrome on the rig, <code>TC-INS-08</code>.",
    "<code>docs/35</code> section 1 (the state <em>Yours</em> and its rule 3) and section 5 item 3; the checks listed are ours.",
    reuse="<code>docs/35</code>; P3-11."))
b.append(h3("Songs from Soulseek, set up for the person"))
b.append(P("REQ-INS-09", "Soulseek: the installer sets the whole set up, as one choice, after a plain sentence and a yes", "SHOULD",
    "Choosing \"Songs from Soulseek\" shall show the risk text of the add-on first (<code>docs/35</code> rule 1: what Soulseek is, that it is a network of people sharing files, what the law may say where the person lives, that it is off unless they say yes, and that the real network may find nothing for an obscure album) and then set up <b>everything the add-on needs as one choice</b>: the add-on is \"slskd + Soularr\" (<code>docs/35</code>) and the design that proved an album end to end used three programs (<code>docs/tasks/P4-full-feature-set.md</code> P4-04: slskd, Lidarr and Soularr, the last being the one that turns Lidarr's wanted list into Soulseek searches), so the installer shall start all three, give them one another's keys and folders, and show the person one switch, one Soulseek login and one health line, never a Lidarr or Soularr page (unless decision A-9 drops them). It shall ask only for the person's own Soulseek name and password (slskd requires nothing else, <a href=\"08-research.html#R-29\">R-29</a>), replace slskd's shipped web login (slskd / slskd) with a generated one the person never needs, run the programs as a fixed user so files are not owned by root, publish none of their ports beyond the installation, put what is downloaded in one folder inside the music folder, and let Encore start the search the way decision A-9 chooses: <b>reading 1</b>, an upgrade of songs already kept (P4-04 as written: a better file attached to the same song, its likes, playlist places and resume position unchanged), or <b>reading 2</b>, also a new source for songs the person asks for that are not in the library (REQ-IMP), which widens P4-04. <b>It shall not share anything</b>: the question \"Share your music with other Soulseek users?\" has the answer No already chosen, and Yes shares the library read-only.",
    "MISSING", "(read) the add-on <code>lossless</code> is a grey \"later\" line; <code>compose.yaml</code> has no slskd, Lidarr or Soularr; the old design's costs are on record (<code>docs/02</code> Q6: three heavy containers, a 1.6 GB Soularr image; Lidarr's metadata service was a single point of failure in 2025; <code>docs/tasks/P4-full-feature-set.md</code> P4-04: Lidarr needs the artist monitored, an 8.5-minute refresh for a large artist, the real network found nothing for four obscure albums); how a Soulseek account is made and what other users do to someone who shares nothing were <strong>not settled</strong> by what was read (R-29, R-31).",
    "On a clean machine, choosing it and giving a Soulseek login ends with the set running and connected (one status line in the admin page), none of their web pages reachable from the home network, no shared folder in slskd's settings, the shipped login gone, the downloads folder owned by the Encore user; under reading 1 a kept song is replaced by a lossless file and its likes, playlist places and resume position are unchanged; under reading 2 a request for a known album ends in a file in the library or in a sentence that nothing was found, shown as a long job with an estimate (REQ-NFR-18 class J: with Lidarr in the chain a refresh alone took 8.5 minutes for a large artist in P4-04); answering Yes to sharing changes exactly one setting and the page says what is now shared.",
    "A walk with a test Soulseek account (or the private network of the old proof) and a read of the settings, <code>TC-INS-09</code>.",
    "The owner: \"slskd can be hard for non it people and we need to do their job for them\" (D-80). Setting up the trigger (Lidarr and Soularr) is the heavy part that makes it hard, so it is part of the job; which settings to ask, and the default of sharing nothing, are the advisor's because <code>docs/35</code> says a risky add-on is off until the person says yes.",
    reuse="<code>docs/35</code> add-on <code>lossless</code> and rule 1; P4-04's compose profile; slskd's container setup (R-29)."))
b.append(P("REQ-INS-10", "Soulseek's connection: honest about the router, never touching it", "SHOULD",
    "By default the Soulseek listening port (50300) shall not be published from the container (P4-04: no published ports, nothing shared to the network), and the page shall say so in one sentence: \"Soulseek works without it, with fewer sources.\" After the set starts, the installer shall test the connection and say one of three things in words: connected; connected with the port closed (searches find fewer sources; downloads usually still work, <a href=\"08-research.html#R-31\">R-31</a>); or not connected, with the reason (the login was refused, no internet). An Advanced choice shall publish the port for a person who forwards it on their router, with one sentence and one picture on how, and one sentence for a provider that does not allow forwarding (CGNAT) or a VPN. Encore shall never change the router.",
    "UNKNOWN", "(read) nothing exists; the standing rule is that Encore asks for no router ports (<code>docs/21</code>). Forum reports say a closed port still downloads, with fewer sources (R-31); no number was found.",
    "With the default and a closed port on the test network the page shows the second sentence and a download of a known file still completes; with a wrong login it shows the third with the reason; with the Advanced choice the container's port is published and nothing else changes.",
    "A walk on a network with the port closed, <code>TC-INS-10</code>.",
    "\"No router ports\" is the owner's rule; the three sentences are ours from forum reports (R-31, mixed and some old), so the page claims \"usually\" and nothing more.",
    reuse="The health line of the add-on model (<code>docs/35</code> section 3); P4-04."))
b.append(P("REQ-INS-11", "FLAC first, with its cost shown before it is chosen", "SHOULD",
    "A setting \"Prefer lossless (FLAC)\" shall choose a lossless result over a lossy one when slskd offers both and fall back to the best lossy one when it does not; before it is switched on the page shall show the free space of the music disk and the rough cost (CD audio is 1,411 kbps and a lossless file is usually about half to two thirds of that, so a four-minute song is roughly 20 to 30 MB, against about 10 MB at 320 kbps, which is two to three times a good MP3; each song differs, so the page counts with the measured average of the library, not with these figures) as \"about N songs fit\"; a downloaded song shall never replace one the library already has without asking, and each song is stored once (D-2).",
    "MISSING", "(read) the keeper stores songs once (<code>keeper/</code>); a quality tier is the add-on <code>lossless</code>, not built; the rig library is made of WAV tones and says nothing about the real size of FLAC.",
    "With the setting on and a result list holding a FLAC and a 320 kbps file for one song, the FLAC is taken; with only the 320 kbps the 320 is taken and the song says so; the page's \"about N songs fit\" is within 20 % of the real count on a measured library.",
    "A test with a fake result list + a measurement on a real FLAC folder, <code>TC-INS-11</code>.",
    "The owner: \"keep in mind the server side should with flacc songs from slksk or any other source\" (D-80). The sizes are the usual ones for lossless against lossy (1,411 kbps for CD audio, 320 kbps for a good MP3), stated as rough and to be measured on a real FLAC folder.",
    reuse="D-2; the keeper."))
b.append(h3("Sources are independent, and every step has its words"))
b.append(C("REQ-INS-12", "Each source can be on or off alone, and the app follows", "MUST",
    "YouTube, Soulseek, the quality tier and an existing music server shall each be on or off on their own, in the installer and later in the admin pages; a person who wants none of them shall have a working server with their own files; the app shall draw only what is on (<code>GET info</code> features) and shall not show a greyed feature with an error.",
    "PARTIAL", "(read) YouTube and the catalogue are switches today (<code>ENCORE_YOUTUBE</code>, <code>ENCORE_CATALOGUE</code>); the others are planned; the app follows features (<code>docs/17</code>).",
    "Four test servers, each with one source on, and one with none: the app on each shows only what that server has; none of the five shows an error where a feature is off.",
    "A walk against five test servers, <code>TC-INS-12</code>.",
    "<code>docs/35</code> section 1 rule 2 (\"off is safe and everything works with it off\").",
    reuse="<code>docs/35</code>."))
b.append(P("REQ-INS-13", "Every wall has a sentence and a way out, and every branch has a time", "MUST",
    "For every branch and every wall of the table in section 3 there shall be a sentence that says what is wrong and the one thing to do, a way to run the installer again safely, and a measured time (M-14) written in the installer's first screen as \"about N minutes\".",
    "PARTIAL", "(read) <code>install.sh</code> has such sentences for memory, internet, port and a 32-bit or ARM system; the walls of Windows, Pi, Soulseek and an existing Navidrome have none; nothing is timed except the CI run.",
    "Each wall is triggered on purpose on a clean machine and the sentence on screen is the one in the table; the time on the first screen is within 25 % of the measured median.",
    "Walks per branch, M-14, <code>TC-INS-13</code>.",
    "<code>docs/15</code> (\"errors are sentences with the fix\") and the owner's \"quick simple\" (D-80); the 25 % is ours.",
    reuse="<code>install.sh</code>'s sentences."))
b.append(C("REQ-INS-14", "Updating, removing and moving use the same two doors", "SHOULD",
    "Updating, removing (<code>encore uninstall</code>) and moving to a new computer shall each be a button and a command with the same result; removing shall leave an existing music server and the person's music folder exactly as they were, and say what it kept (the data, the backups).",
    "PARTIAL", "(read) <code>encore update</code>, <code>backup</code> and <code>uninstall</code> are designed in <code>docs/22</code> and <code>docs/36</code>; which exist as commands was not re-checked here.",
    "On the test machine each of the three is done by the button and by the command and the two results are equal; a removal leaves the folder byte for byte.",
    "The CI comparison, <code>TC-INS-14</code>.",
    "<code>docs/22</code> and <code>docs/35</code> section 1 rule 3.",
    reuse="<code>docs/22</code>; <code>docs/36</code> section 1."))

# ------------------------------------------------------------------ the questions table

b.append(O("REQ-INS-15", "During installation the person picks what they want, as cards they switch on or off", "MUST",
    "The installer shall let the person select what they want installed, as cards they switch on or off (playing away from home, songs from YouTube, age-restricted songs from YouTube, songs from Soulseek and the like), <strong>on two pages, never one crowded one</strong> (where songs come from; how you and your people use it), where <strong>a choice that depends on another appears only when that one is on</strong> (age-restricted songs only once Songs from YouTube is on), with Go back and Continue, in the browser installer and, as the same list, in the terminal installer.",
    "MISSING", "(read) the wizard pages for songs you do not have and for friends on other servers are drawn and not built; <code>install.sh</code> takes flags (<code>--yes --owner --music-dir --port</code> and so on) and has no choice of add-ons; the add-ons exist as settings (<code>docs/35</code>).",
    "In the browser and in the terminal the same twelve cards appear; each is on, off or greyed with a reason; Continue shows exactly what will be installed; after the installation the admin page shows the same states.",
    "A walk of both installers on a clean machine, <code>TC-INS-15</code>.",
    "The owner (D-82), with a picture of a game-emulator installer (a grid of icon cards, some greyed, Go Back and Continue): \"i image it like a checkbox during installtion ... where you select what you want installed, play from outside, play from youtube , play +18 from youtube, play from sldks and shit like that\". And (D-87), on the first drawing of it: \"dont make it crowded for the user, split it inot 2 pages, why show the +18 thingy if he didnt chose youtube and things like that\".",
    reuse="<code>docs/35</code> (the add-ons are the cards); the wizard drawings of <code>docs/15</code>."))
b.append(P("REQ-INS-16", "The cards: two pages, a choice that depends on another appears under it, a risky one is read before it is on", "MUST",
    "The cards shall be the add-ons of <code>docs/35</code> plus age-restricted songs (D-84), twelve in all, on two pages, at most six visible at once. "
    "<strong>Page 1, Where your songs come from:</strong> Songs from YouTube (on); Songs from Soulseek (off, read first); Pictures and search (on); Lyrics from the internet (on; a song\u2019s own lyrics are always read). "
    "<strong>Page 2, How you and your people use it:</strong> Away from home (off until set up); Backups (on, nightly); Update by itself at night (off); Suggestions (on); and, folded under <em>For people who run servers</em>, the music server\u2019s own web page (off). "
    "The music server itself is not a card: page 0 (the basics) asks whether to use the one Encore installs or one the person already runs (REQ-INS-08). "
    "<strong>A choice that depends on another is shown only under it, indented, once that one is on, and disappears (and is switched off) when that one is switched off</strong>, by the table below; nothing greyed is shown for a choice whose parent is off. "
    "Each card shows an icon, a name, one line and a switch; words, never a lone mark: a risky card says <em>Read first</em> under its name and opens its risk text, and only an explicit Yes there turns it on (<b>a tap alone never turns a risk on</b>, <code>docs/35</code> rule 1); a card for something not built is not shown at all, and a card that cannot work on this machine says why in words (\"Needs an amd64 machine\"). "
    "One line at the foot of page 2 says what the choice costs (\"About 6 minutes, 2.1 GB\"). The same table drives the command\u2019s <code>--with</code> and <code>--without</code> words and the admin\u2019s Add-ons page: one switch, two doors (P4-04, D-61). A Raspberry Pi, a Windows laptop, a virtual machine and a container get the same pages."
    + "<div class=\"tablewrap\"><table><tr><th>Choice</th><th>Shown only when</th><th>Page</th><th>Default</th><th>Risk text first</th></tr>"
    "<tr><td>Age-restricted songs (18+)</td><td>Songs from YouTube is on</td><td>1</td><td>off</td><td>yes (D-84: a Google account you do not care about)</td></tr>"
    "<tr><td>Real albums (an album stamped from the catalogue)</td><td>Pictures and search is on</td><td>1</td><td>on</td><td>yes (a stamp is permanent)</td></tr>"
    "<tr><td>Higher quality first (FLAC)</td><td>Songs from Soulseek is on</td><td>1</td><td>off</td><td>its cost first (REQ-INS-11)</td></tr>"
    "<tr><td>Friends on other servers</td><td>Away from home is on</td><td>2</td><td>off</td><td>no (says \"Not built yet\" until P4-09)</td></tr>"
    "<tr><td>The music server\u2019s own web page</td><td>the folded part is opened</td><td>2</td><td>off</td><td>yes</td></tr></table></div>",
    "MISSING", "(read) no picker exists; the add-ons are in <code>docs/35</code> with their defaults and one need (<code>federation</code> needs <code>away</code>); several are not built (lossless, federation, auto-update, suggestions).",
    "TC-INS-16: on each platform\u2019s image the two pages list the same cards in the same order, at most six visible at once; switching Songs from YouTube off removes Age-restricted songs from the page and switches it off; switching it on shows it, off; the same for every row of the table; a risky card cannot be switched on by one tap; the flags, the admin and the pages show the same states afterwards; the cost line is within 30 % of the measured time (M-14).",
    "A walk on each platform and a state comparison, <code>TC-INS-16</code>.",
    why="The list and the one need are <code>docs/35</code>\u2019s. The owner rejected one crowded page and a choice shown without its parent (D-87); the split, the order, the other needs (real albums need the catalogue, FLAC needs Soulseek) and the words instead of marks are the advisor\u2019s.",
    reuse="<code>docs/35</code>; the add-on manifest\u2019s <code>needs</code> field (<code>addons/model.py</code>); P4-04\u2019s switch."))
b.append(O("REQ-INS-17", "Installing is shown with nice animations", "SHOULD",
    "While the server installs, the page shall be pleasant to watch: motion that shows work is going on.",
    "MISSING", "(read) <code>install.sh</code> prints lines to a terminal; the page that watches an installation is drawn and not built.",
    "The owner, watching the installation of the rig, does not call it plain.",
    "The owner's review, <code>TC-INS-17</code>.",
    "The owner (D-82): \"maybe we could have some nice anymations when server side installing\".",
    reuse="<code>docs/15</code> (the wizard); REQ-NFR-18 class J."))
b.append(P("REQ-INS-18", "Real stages, a small motion on the current one, an honest time", "SHOULD",
    "While installing, the page shall list the real stages in order (checking the computer, getting Encore, setting up the music server, each chosen add-on, opening the first-run page), each with a state (done, now, waiting), a small motion on the current one, one sentence of what it is doing, a percent only when one is known, \"about N minutes\" after the first 10 s (class J), a Stop where stopping is safe and Keep going in the background; it shall never show a bar that moves when nothing is being done; with the browser's reduced-motion setting on the motion is replaced by text; a failed stage says which, in a sentence, with Try again and the log; the terminal installer shows the same stages as lines.",
    "MISSING", "(read) nothing of this exists.",
    "TC-INS-18: each stage appears in the order the installer starts it (the log's times match the page's within 2 s); at the half-way point the estimate is within 30 % of the remaining time on the runs of M-14; with reduced motion nothing animates; a failed stage shows its sentence.",
    "A walk with a stage made to fail, <code>TC-INS-18</code>.",
    why="A progress animation that is not tied to work lies, which is why the stages are real; the 10 s, the 30 % and the Stop rule are REQ-NFR-18's and ours; the reduced-motion rule is REQ-NFR-28.",
    reuse="REQ-NFR-18 class J; the installer's own log."))
b.append(P("REQ-INS-19", "Soulseek: what it asks of you is said before the yes", "MUST",
    "The risk text of Soulseek shall say, in plain words and before the switch can be turned on: that an account is needed, made with a user name and password, and that Soulseek's terms require a user to be at least 18; that Soulseek's own pages state no rule that a person must share to download, but that slskd, the program Encore runs, puts a person who shares less than one folder with one file into a low-priority group by default (in its own example one upload slot at 100 KiB/s and small daily and weekly limits) and that individual users also refuse people who share nothing, so downloads can be slower, queued or refused; that Encore therefore asks one question with three answers: <b>Share nothing</b> (the default; downloads may be slower), <b>Share one folder I choose</b> (read-only) and <b>Share my whole library</b> (read-only), and what each means for the person's own legal position (Soulseek's rules: share and download only what the law allows where you live); that the real network may find nothing for an obscure album; and that one switch stops all of its network activity. Nothing is shared unless the person picks one of the two sharing answers, and the answer can be changed later in the admin.",
    "MISSING", "(read) the add-on is a grey \"later\" line. The facts are from slskd's configuration page (<a href=\"08-research.html#R-35\">R-35</a>: a user who shares fewer than the threshold, by default one directory with one file, is a leecher; the figures are the page's own example block and the page is inconsistent about the priority) and Soulseek's own pages (<a href=\"08-research.html#R-36\">R-36</a>: registration with a user name and a password, 18 or older, no stated sharing rule, share and download only what the law allows); the forum reports of users banning non-sharers are anecdotal and are not used as fact.",
    "TC-INS-19: the text appears before the switch can be turned on; each of the three answers sets exactly the slskd sharing setting it names (nothing, one folder, the library) and the page says what is shared now; switching it off stops all of the set's network activity (a traffic capture).",
    "A walk with a read of slskd's settings and a capture, <code>TC-INS-19</code>.",
    why="The owner (D-82): \"i would assume soulseek has requirements like yourself hosting something or some wouldnt share with you\". The three answers and the default of sharing nothing are the advisor's (the add-on is risky and off until the person says yes, <code>docs/35</code> rule 1); decision A-9, third question. How a Soulseek account is made beyond the user name and password was not found on an official page.",
    reuse="<code>docs/35</code> rule 1; slskd's <code>shares</code> and <code>groups</code> settings."))
b.append(O("REQ-INS-20", "Age-restricted songs from YouTube, with a burner Google account and the risks said plainly", "SHOULD",
    "The product shall let the Host play age-restricted (18+) songs from YouTube by using a Google account they do not care about, after the risks have been told to them plainly; the sign-in shall happen on the server side, not by moving cookies from a browser into a virtual machine.",
    "MISSING", "(read) D-67 says no Google sign-in for now and <code>docs/02</code> Q5 allows a cookies file only as an Advanced, at-your-own-risk setting; one of 189 songs failed in the earlier test because it was age-restricted (<code>docs/09</code>). yt-dlp's wiki says an account's cookies are needed for age-restricted videos and that the account may be banned (<a href=\"08-research.html#R-37\">R-37</a>).",
    "An age-restricted test song plays after the Host has signed in once as REQ-INS-21 describes and does not play before; the risk text was shown before the sign-in.",
    "A walk with a throwaway account, <code>TC-INS-20</code>.",
    "The owner (D-84, 10 Dec 2026): \"we could have the user just use a burn in google account or idk, let them know that these are the risks please login with a google accoutn you dont care about . and taking ocokies form a browser and sharing it in vm would be hard, make them login in there or idk\". This decides A-10 and amends D-67 for this add-on only.",
    reuse="D-67's pace; the add-on <code>youtube</code>."))
b.append(P("REQ-INS-21", "How the sign-in works: the risk text first, a real browser window on the server, only the cookies kept", "SHOULD",
    "(1) Before anything else the page shall say, in plain words: use a Google account you do not care about; YouTube can lock or ban an account used this way, can ask for a phone number or a code, and Encore cannot promise it keeps working; do not use your main account; Encore keeps the sign-in on this computer only, never on a phone, and the Host can delete it at any time. (2) The Host then presses <b>I understand, open the sign-in window</b>: an ordinary browser, driven by nobody's script, starts on the server computer and is shown inside the admin page (and in the installer's page 2); the Host signs in there by hand, because Google refuses automated and embedded browsers (<a href=\"08-research.html#R-46\">R-46</a>), and presses <b>Done</b>. (3) Encore takes only the youtube.com cookies from that browser's profile on the same machine, deletes the profile and keeps the cookies in its data folder, readable by Encore alone, left out of backups, logs and every response; because YouTube rotates the cookies of an open browser (R-37), the window is closed at Done and never left open. (4) The window is reachable by the signed-in Host only, from their own device; it is shut to every other way of reaching the server. (5) The browser is a separate small component fetched only when the add-on is switched on and removed afterwards, so the ordinary install stays small; a container, a virtual machine, a Windows laptop and a Raspberry Pi get the same page. (6) The fallback is \"I already have a cookies file\" (Advanced): the Host gives Encore a cookies.txt, with the same risk text and the same storage, and a command does the same (<code>encore youtube-cookies import FILE</code>). (7) The page shows when the sign-in was made and whether it still works; when YouTube asks for a sign-in again the page says so in one sentence, and a song that needs it says \"This song is age-restricted on YouTube; sign in again in the admin\". (8) Who may play these is a setting: the Host, and members only if the Host turns it on person by person, off by default because a member may be a minor; a song that is age-restricted and not allowed says so and offers another copy; the background pace of D-67 applies, with 5 to 10 seconds between downloads as the wiki recommends. (9) If Google refuses the sign-in in that window, the page says so in words and offers the fallback.",
    "UNKNOWN", "(read) nothing of this exists: the add-on is a grey line, and the stack has no browser component. <b>Not established:</b> whether Google lets a sign-in succeed in a real browser that is shown from a server (no source found: every self-hosting guide read has the person sign in on a browser they already have and copy a cookies file to the server, <a href=\"08-research.html#R-45\">R-45</a>; Google's own guidance rules out automated and embedded browsers and says nothing about a real one shown remotely, R-46); whether the cookies stay valid after the window is closed; how likely a ban is.",
    "TC-INS-21: on a clean machine of each way of running (a Linux container, a virtual machine, Docker Desktop on Windows) the Host signs in with a test account in the window and an age-restricted test video downloads; a search of every log, backup, response and phone cache finds no cookie; the window cannot be opened from another device or without the admin sign-in; Sign out and delete removes the file; with the sign-in refused the fallback is offered. M-20 measures whether the sign-in works at all.",
    "A walk on each way of running with a test account, and the search, <code>TC-INS-21</code>; M-20.",
    why="The owner's D-84 rules out moving cookies around in a virtual machine (\"make them login in there\") and asks for the risks to be said plainly. The window, its storage and deletion, the Host-only reach, the removal of the browser afterwards, the fallback and the per-person default are the advisor's; the source for the cookies' behaviour is R-37. Whether it works is exactly what M-20 must show before anything is built: if Google refuses the sign-in, the cookies-file fallback becomes the main way and the page says why.",
    reuse="yt-dlp's cookies option (<code>--cookies</code>; <code>--cookies-from-browser</code> reads a browser profile on the same machine); REQ-INS-16's risk rule; the add-on <code>youtube</code>."))

b.append(h2("5. Every question the installer asks, with the same default on both doors", "questions"))
b.append(p("This is the table REQ-INS-02 tests. Flag names are PROPOSAL (the ones that exist today are marked)."))
b.append('<div class="tablewrap">' + table(["Question (plain words)", "Page of the buttons", "Flag of the command", "Default", "Needs a yes first?"], [
    ("What is the owner called, and the password?", "Create the owner", "<code>--owner NAME --owner-password-file F</code> (exist)", "none: asked", "no"),
    ("What is the server called?", "Name your server", "<code>--name TEXT</code> (exists)", "\"Home\"", "no"),
    ("Where is the music?", "Your music", "<code>--music-dir PATH</code> (exists)", "<code>/srv/music</code>", "no"),
    ("I already have a music server", "Your music: Yours", "<code>--music-server-url U --music-server-user N</code>", "off", "no"),
    ("Coming from Plex: read this folder, import these lists", "Your music: Plex", "<code>--from-plex-folder PATH --import-m3u F</code>", "off", "no"),
    ("Songs you do not have (YouTube)", "Where songs come from", "<code>--youtube on|off</code>", "on", "text shown"),
    ("Songs from Soulseek (slskd, Lidarr, Soularr)", "Where songs come from", "<code>--soulseek on|off --soulseek-user N --soulseek-password-file F</code>", "off", "yes: the risk text"),
    ("Share your music with Soulseek users", "Soulseek", "<code>--soulseek-share yes|no</code>", "no", "yes: what is shared"),
    ("Prefer lossless (FLAC)", "Soulseek", "<code>--prefer-lossless yes|no</code>", "no", "no; the cost is shown"),
    ("Keep the computer awake, start with Windows, open the home network (Windows)", "Windows checks", "<code>--keep-awake --autostart --allow-lan</code>", "each off until asked", "yes, each"),
    ("The port", "Advanced", "<code>--port N</code> (exists)", "4533", "no"),
    ("Away from home (Tailscale)", "Away from home", "<code>encore funnel on</code> (exists)", "off", "text shown"),
    ("Update by itself at night", "Updates", "<code>--auto-update on|off</code>", "off", "no; a visible choice"),
]) + "</div>")

# ------------------------------------------------------------------ decision
b.append(h2("6. Decisions taken (A-9, A-10)", "decisions"))
b.append(table(["#", "Decision", "Options read so far", "Decides"], [
    ["A-9", "Three questions on the Soulseek source (REQ-INS-09, 19). First: is it an upgrade tier for songs already kept (P4-04 as written: a better file attached to the same song) or also a new source for songs the person asks for that are not in the library yet? Second: does it keep Lidarr and Soularr, or does Encore ask slskd directly? Third: what does the installer do about sharing (REQ-INS-19): share nothing, share one folder the person picks, or share the library?",
     "(a) <strong>Keep the three programs</strong>, as P4-04 designed and proved on a private network, the trigger being Encore adding the album to Lidarr's wanted list (a refresh alone took 8.5 minutes for a large artist, so a request is a long job with an estimate, class J): nothing new to write, but three containers, a 1.6 GB image, Lidarr's metadata service as a single point of failure and its slow refresh, and a set the installer must wire together. (b) <strong>Encore's request queue talks to slskd's own interface</strong> (a search, a pick by quality, a download): one program, no Lidarr, a smaller install, and a better fit for choosing FLAC (REQ-INS-11); but it is new code to write and keep. <strong>Advisor's pick: first question, the upgrade of kept songs as P4-04 has it, and the new source for requests once that works (the owner's words, songs from slskd or any other source, fit both); second question, (a) for the first version because it is proven, (b) as the later simplification. Third question: (a) share nothing, the default: downloads may be slower, because slskd's default puts a person who shares less than one folder with one file in a low-priority group (R-35) and Soulseek's pages state no sharing rule (R-36); (b) share one folder the person picks, read-only; (c) share the library, read-only. Advisor's pick: (a) as the default, with (b) offered in plain words</strong>; the installer's one switch hides the difference from the person either way.",
     "<strong>Decided by the advisor, 10 Dec 2026 (D-88, under D-86/D-87); the owner may overrule.</strong> First: the upgrade of songs already kept comes first (P4-04), then Soulseek as a source for requests. Second: <strong>(b), Encore asks slskd directly</strong> (a search, a pick by quality, a download), with no Lidarr or Soularr installed by Encore: Lidarr\u2019s metadata service, the single point of failure of (a), was broken for weeks in July and August 2025 (<a href=\"08-research.html#R-78\">R-78</a>); a Host who already runs Lidarr can connect it later as Yours. Third: share nothing by default, and offer one folder the person picks, read-only, in plain words (R-35, R-36)."],
    ["A-10", "Age-restricted songs from YouTube (the owner: play +18 from youtube) (REQ-INS-20, 21). <strong>DECIDED by the owner, 10 Dec 2026, D-84.</strong>",
     "yt-dlp's wiki says cookies of a signed-in account are needed for age-restricted videos and that using an account risks its ban (R-37). The owner chose: an add-on with a burner Google account and the risks said plainly, signed in on the server side, no moving of cookies from a browser into a virtual machine. This amends D-67 (no Google sign-in) for this add-on only. How the sign-in works is the advisor's design (REQ-INS-21): a real browser window on the server shown in the page, the cookies kept and the rest deleted, a cookies-file fallback. <strong>Open, not a decision: whether Google lets that sign-in through (M-20); if not, the fallback becomes the main way.</strong>",
     "The owner (decided)"],
]))

# ------------------------------------------------------------------ tests
b.append(h2("7. Test cases owed", "tests"))
b.append(tests([
    ("TC-INS-01, 02", "REQ-INS-01, 02", "The install-e2e job with an interruption after each step; the table test of section 5"),
    ("TC-INS-03, 04", "REQ-INS-03, 04", "CI installs on a clean machine and from the ready image; compared"),
    ("TC-INS-05, 06", "REQ-INS-05, 06", "Walks on clean Windows machines and on a Raspberry Pi; M-14 (after their turn in the roadmap)"),
    ("TC-INS-07, 08", "REQ-INS-07, 08", "Walks with a made-up Plex library and a second Navidrome on the rig"),
    ("TC-INS-09, 10, 11", "REQ-INS-09, 10, 11", "Walks with a test Soulseek account; a closed-port network; a fake result list and a real FLAC folder"),
    ("TC-INS-12, 13, 14", "REQ-INS-12, 13, 14", "Five test servers; every wall triggered on purpose; the button and command compared for update, removal and move"),
    ("TC-INS-15 to 21", "REQ-INS-15 to 21", "Walks of both installers on each platform; a traffic capture; the owner's review of the animation"),
]))
page("req-ins.html", "Installing Encore (REQ-INS)", "Installing Encore",
     "Installing Encore: where it runs, what the person already has, which sources",
     "The whole decision tree of the installer in one place, with the button door and the command door equal: a Linux computer or any Docker machine, a virtual machine, a Windows laptop, a Raspberry Pi; no music, a folder, an existing Navidrome or Plex; YouTube, Soulseek set up for the person, lossless first.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Carried from <code>docs/15</code>, <code>35</code> and <code>36</code> and decision D-61; the gaps are filled as PROPOSAL. Windows and the Raspberry Pi are design only: D-58 keeps them in Later and nothing is built before its turn. What could not be read is marked UNKNOWN on each card (<a href=\"08-research.html#unread\">08-research</a>).",
     "".join(b))
print("ins written")
