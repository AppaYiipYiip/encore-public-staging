from carry import *
from diagrams import *

b = []
b.append(decided([
    "<strong>The owner's words (D-80), as written:</strong> \"slskd can be hard for non it people and we need to do their job for them . a quick simple visual installer\"; \"a person can chose to have a vm where they install the container, or just the container directly\"; the container \"would work on a spare windows laptop, a raspersby pi, a linux vm\"; \"a user might already have navidrom installed, or already be using plex and moving to our solution, or might not be interested in slsks or idk . so many options, thatrs why the instlaler is there\"; \"user can either install using cli or ui\". This page is the whole decision tree in one place.",
    "<strong>Most of it was already on paper, in four documents, and is carried here, not redone:</strong> the pages of the install and first run (<code>docs/15</code>), the add-on model with its three states and its plain risk text (<code>docs/35</code>), the two doors and the button installer with the ready-made server image (<code>docs/36</code> section 5, P3-21 and P3-23), and the rule that every Host action is a button and a command (D-61). What those left open, and this page fills, is listed in section 2.",
    "<strong>Where the roadmap and the owner's wish disagree, this page designs now and leaves the build order alone.</strong> D-58 puts the Raspberry Pi (ARM) and other machines in Later; the owner now expects a spare Windows laptop and a Raspberry Pi to work. The pattern is D-79's: design for it now, do not build for it before its turn. Today the script refuses any computer that is not 64-bit Intel or AMD, in a sentence (<code>install.sh</code>).",
    "<strong>The rule for Soulseek, from <code>docs/35</code> rule 1 and the owner's \"do their job for them\":</strong> the installer does all the work of setting slskd up, but it never switches on sharing, and never opens the router, without a plain sentence and a yes. Doing the person's job means doing the setting up, not deciding the legal and privacy question for them.",
    "<strong>One decision, in two questions, is owed (A-9, section 6):</strong> what the Soulseek source is for (upgrading songs already kept, as P4-04 has it, or also a new source for songs the person asks for), and whether it keeps the three programs the old design named (slskd, Lidarr and Soularr) or Encore asks slskd directly and drops the other two. It does not block the rest. Two settings (what is shared by default, and where the person's Soulseek account comes from) are the advisor's picks written as PROPOSAL; the owner can overrule them at the review.",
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
b.append(P("REQ-INS-01", "One decision tree, every branch resumable and skippable", "MUST",
    "The installer, in either door, shall ask its questions in the order of diagram INS-1, with a sensible answer already chosen for each so that Continue always works; every question except where it runs shall be skippable and answerable later from the admin pages; and closing the page or the terminal, or losing power, shall leave an installation that continues from the last finished step when the installer is run again.",
    "PARTIAL", "(read) the eight-page wizard is drawn (<code>docs/15</code>, W-01) and the first-run routes exist (<code>routes/setup.py</code>); <code>install.sh</code> says running it again is safe. The questions about Soulseek, Plex and an existing Navidrome are not in it. Not walked.",
    "On a clean machine, the installer is stopped after each step in turn and started again: it resumes at that step and ends with the same installation as an uninterrupted run (compared by the CI job of <code>docs/36</code> section 5); every skipped question is found on the admin Settings page.",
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
    "On Windows 11 the installer shall be a signed program that checks each wall in words (virtualisation off, edition, WSL 2, Docker Desktop, 8 GB of memory), and for each one found tells the person what to change, changes it only after a yes, and imports the same server image; it shall also, each after a yes, keep the computer from sleeping while on power, start Encore when Windows starts, and allow the home network (not the internet) through the firewall; it shall show Docker Desktop's terms as they are on the day (free for personal use and for companies under 250 employees and 10 million US dollars, <a href=\"08-research.html#R-30\">R-30</a>) without deciding them for the person, and name the alternative the design weighed (a Linux distribution under WSL carrying the engine without Docker Desktop, <code>docs/36</code>).",
    "UNKNOWN", "(read) nothing exists; <code>docs/36</code> says \"research first, nothing decided\". Whether Windows 11 Home runs Docker Desktop's Linux containers today was not settled (R-30); the Docker page lists Pro, Enterprise and Education.",
    "On a clean Windows 11 Pro machine and on a Home machine (if it is supported) the installer ends with a signed-in phone; each wall is met once on purpose (virtualisation off, no WSL) and each is answered by the sentence; closing the lid with the setting on leaves the server running.",
    "Walks on clean Windows machines, M-14, <code>TC-INS-05</code>.",
    "The owner expects a spare Windows laptop to work (D-80). Sleep, the lid and a start at sign-in are the three things that make a laptop a bad server by default; the order of the walls is ours. D-58 puts this in Later: nothing is built before its turn.",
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
b.append(h2("6. Decision owed (A-9)", "decisions"))
b.append(table(["#", "Decision", "Options read so far", "Decides"], [
    ["A-9", "Two questions on the Soulseek source (REQ-INS-09). First: is it an upgrade tier for songs already kept (P4-04 as written: a better file attached to the same song) or also a new source for songs the person asks for that are not in the library yet? Second: does it keep Lidarr and Soularr, or does Encore ask slskd directly?",
     "(a) <strong>Keep the three programs</strong>, as P4-04 designed and proved on a private network, the trigger being Encore adding the album to Lidarr's wanted list (a refresh alone took 8.5 minutes for a large artist, so a request is a long job with an estimate, class J): nothing new to write, but three containers, a 1.6 GB image, Lidarr's metadata service as a single point of failure and its slow refresh, and a set the installer must wire together. (b) <strong>Encore's request queue talks to slskd's own interface</strong> (a search, a pick by quality, a download): one program, no Lidarr, a smaller install, and a better fit for choosing FLAC (REQ-INS-11); but it is new code to write and keep. <strong>Advisor's pick: first question, the upgrade of kept songs as P4-04 has it, and the new source for requests once that works (the owner's words, songs from slskd or any other source, fit both); second question, (a) for the first version because it is proven, (b) as the later simplification</strong>; the installer's one switch hides the difference from the person either way.",
     "The owner"],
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
]))
page("req-ins.html", "Installing Encore (REQ-INS)", "Installing Encore",
     "Installing Encore: where it runs, what the person already has, which sources",
     "The whole decision tree of the installer in one place, with the button door and the command door equal: a Linux computer or any Docker machine, a virtual machine, a Windows laptop, a Raspberry Pi; no music, a folder, an existing Navidrome or Plex; YouTube, Soulseek set up for the person, lossless first.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Carried from <code>docs/15</code>, <code>35</code> and <code>36</code> and decision D-61; the gaps are filled as PROPOSAL. Windows and the Raspberry Pi are design only: D-58 keeps them in Later and nothing is built before its turn. What could not be read is marked UNKNOWN on each card (<a href=\"08-research.html#unread\">08-research</a>).",
     "".join(b))
print("ins written")
