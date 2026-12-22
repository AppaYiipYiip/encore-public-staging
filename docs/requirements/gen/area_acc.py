from carry import *
import asbuilt
import holes

b = []
b.append(decided([
    "<strong>The picture and the privacy rows of Your account belong to SOC</strong> (REQ-SOC-06, 10, 12; drawing F-4). This page owns the rest of the account: profiles on a phone, the profile menu, name and password, devices, sign out, and People and household.",
    "<strong>The profile menu gains one row, Friends</strong> (REQ-ACC-02), because the owner asked for friends and the menu is where the other account rows are. This is the advisor's placement; it is a PROPOSAL.",
    "<strong>Everything else is carried:</strong> the profile screens, sign-out words and the household page exist and are drawn.",
    "<strong>Deleting an account</strong> is later (<code>docs/21</code> section 6) and stays COULD.",
]))
b.append(h2("1. The screens"))
b.append(screens_table(["S-05", "S-27", "S-28", "S-73"], {
    "S-27": "A Friends row (REQ-ACC-02).",
    "S-28": "The picture and privacy rows are SOC's (drawing F-4); the rest is kept.",
}))
b.append(h2("2. Every control"))
b.append(controls([
    K("Who's listening: a profile row", "Z4", "(read from the code) switches the person who listens on this phone; nobody is signed out. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: with two people on the phone the drawer lists Who’s listening with riley and sara; a tap on riley made riley the listener and Home reloaded as riley, nobody was signed out (<code>design-captures/S-27/menu-two-people.png</code>, <code>design-captures/S-10/after-switch-to-riley.png</code>, <code>design-captures/S-05/who-is-listening.png</code>).", "L the switch is on the phone", "Home of that person", "REQ-ACC-01", "EXISTS"),
    K("More about (⋮)", "Z5", "(read from the code) the menu at the end of a profile row; it has one item. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: Settings, Switch user, More about sara opens a menu with one item, Remove from this device (<code>design-captures/S-05/more-about-sara.png</code>).", "I", "The one-item menu", "REQ-ACC-01", "EXISTS"),
    K("Remove from this device", "Z10", "(read from the code) the menu item: asks, then signs that person out of this phone; their copy of the library and downloads go, the server keeps everything. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: it asks first and Sign out removed sara while riley stayed (<code>design-captures/S-05/remove-question.png</code>, <code>design-captures/S-05/after-remove.png</code>); but the question’s line about the downloaded music appeared the first time and not the second (U-08, <code>design-captures/S-05/remove-question-second-time.png</code>), and its title names the server “My music server” instead of its own name (F-16).", "L", "S-04 words, then the list", "REQ-ACC-01", "PARTIAL"),
    K("Add someone", "Z4", "(read from the code) the last row of Who's listening; opens signing in or joining with an invitation. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the Welcome form (address, name, password, Connect) opened from the profile menu; signing in sara added her without signing riley out (<code>design-captures/S-03/add-account-from-menu.png</code>, <code>design-captures/S-10/sara-after-add-account.png</code>).", "I", "S-02, S-03", "REQ-ACC-01", "EXISTS"),
    K("The profile avatar (top left of Home)", "Z1", "Opens the profile menu", "I", "S-27", "REQ-ACC-02", "EXISTS"),
    K("The profile menu: Add someone, What's new, People, Settings, Your server, Add account, Sign out", "Z10", "The side menu that slides in from the left (pictures S-27: What's new, Jam, Settings, Your server, Add account, Sign out; the code also has People, for an owner, and the profile rows with Add someone, when the phone holds several profiles; neither picture shows them); only rows whose screen exists (D-34); each opens its page, Sign out asks first", "I", "Each screen", "REQ-ACC-02", "EXISTS"),
    K("Friends (new row in the profile menu)", "Z10", "Opens S-57; drawing A-1", "I", "S-57", "REQ-ACC-02", "MISSING"),
    K("Sign out: Cancel", "Z11", "(read from the code) closes the question; nothing changes. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: Cancel closed the question and both people were still listed (<code>design-captures/S-05/remove-cancelled.png</code>).", "I", "—", "REQ-ACC-04", "EXISTS"),
    K("Sign out: the question and Sign out", "Z11", "Says the music and playlists stay on the server and that this phone forgets the login and removes its copy of the library. Walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the question says the music and playlists stay on the server and that the phone forgets the login; Sign out removed sara from the phone (<code>design-captures/S-05/remove-question.png</code>, <code>design-captures/S-05/after-remove.png</code>, <code>design-captures/S-27/sign-out-question.png</code>).", "L", "S-04", "REQ-ACC-04", "EXISTS"),
    K("Your account: display name, change password", "Z4", "Edits the person's own details", "S", "The same page", "REQ-ACC-03", "PARTIAL"),
    K("Your account: your devices", "Z4", "Lists this phone and the others, and signs one out", "S", "The list", "REQ-ACC-03", "PARTIAL"),
    K("Household: Show \"New on the server\"", "Z4", "A switch on the page Privacy &amp; your music (picture S-72): shows or hides the shelf; acts at once", "L", "Home's shelf", "REQ-SET-07", "EXISTS"),
    K("Household: Private listening", "Z4", "A switch on the page Privacy &amp; your music (picture S-72): stops history, play counts and \"now playing\"; acts at once", "L", "What others and the history see", "REQ-ACC-06", "EXISTS"),
    K("Household: Signed in as", "Z4", "A line under Account on the page Privacy &amp; your music (picture S-72) that says who is signed in; it is not a control", "I", "—", "REQ-SET-07", "EXISTS"),
]))
b.append(h2("3. Requirements"))
b.append(C("REQ-ACC-01", "Several people on one phone", "MUST",
    "A phone shall hold several profiles, each with its own library, playlists and downloads; switching shall sign nobody out; removing one shall give a reason first.",
    "EXISTS", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: with riley and sara on one phone, Add account added sara without signing riley out, a tap on riley in Who’s listening switched the listener, and Remove from this device asked first and removed only sara (<code>design-captures/S-10/sara-after-add-account.png</code>, <code>design-captures/S-27/menu-two-people.png</code>, <code>design-captures/S-05/after-remove.png</code>). Two small faults in the question are in the controls table (U-08, F-16); F-16 is fixed on <code>main</code> by #251 (read, not walked), U-08 is open; #270 fixed a fault when the profile changed (read, not walked). The acceptance below holds.",
    "Two profiles on one phone: switching shows each person's own library at once, from the phone's own database; removing one asks and deletes only that profile's copy.",
    "Walk + existing tests.", "inventory S-05; <code>docs/32</code>."))
b.append(P("REQ-ACC-02", "The profile menu lists only what exists, and Friends", "SHOULD",
    "The profile menu shall list only rows whose screen exists (D-34) and shall gain a Friends row that opens the friends list (S-57).",
    "PARTIAL", "(read) <code>you_drawer.dart</code> lists seven rows; no Friends row.",
    "The menu shows no row that leads nowhere; Friends opens S-57 and shows a badge when a request waits.",
    "Walk + widget test.",
    "Friends are the owner's request of 9 Dec 2026; where to reach them is not said, so the advisor puts the entry beside the other account rows.",
    ruling="The Friends row waits for the Friends page (REQ-SOC), which the advisor has not approved yet. The rest of the card stands."))
b.append(C("REQ-ACC-03", "Your account: name, password, devices", "SHOULD",
    "Your account shall let a person change their display name and password, see this phone and their other devices, and sign one out.",
    "PARTIAL", "(read) the household page shows who is signed in; the full account screen with devices is marked new in the inventory. walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code> and <code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-24: the acceptance’s last sentence does NOT hold. Signing the phone out from another of the person’s devices (the server answered 200) did not sign it out: the app went on working, Sync now succeeded, and the device list then showed a new device “Android SDK built for x86_64” made seconds later (<code>design-captures/S-72/sync-now-after-server-sign-out.png</code>), because the phone signs itself in again with the password it still keeps (td-acc F3, REQ-SRV-15). Each sign-in at the admin pages also made a new “Browser (admin pages)” device, five rows after the walk. The name and password edits were not walked. #252 (read on <code>main</code>, not walked) changed the behaviour F-24 found wrong: a phone the server signed out keeps its key and says it was signed out instead of signing itself in again, and only one device sign-in happens at a time.",
    "The three edits work; signing out another device signs it out at its next contact with the server.",
    "Test + two-device walk.", "inventory S-28 (<code>docs/32</code> DV-3)."))
b.append(C("REQ-ACC-04", "Signing out says what it does", "MUST",
    "Signing out shall ask first and say that the music and playlists stay on the server and that this phone forgets the login and removes its copy of the library.",
    "EXISTS", "(read) <code>sign_out.dart</code>. walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the question says the music and playlists stay on the server and that the phone forgets the login; Cancel closed it with nothing changed and Sign out removed the profile (<code>design-captures/S-05/remove-question.png</code>, <code>design-captures/S-05/remove-cancelled.png</code>, <code>design-captures/S-05/after-remove.png</code>).",
    "The question and its two sentences appear before anything is removed.", "Existing tests.", "inventory S-27, S-28."))
b.append(C("REQ-ACC-05", "People and household (owner's page)", "SHOULD",
    "The People and household page (S-73) shall let an owner see every account on the server with its role, add a person, change a role, and remove a person only after a question that says what stays on the server. The \"New on the server\" shelf switch and the \"Signed in as\" line are on Settings, Privacy &amp; your music (S-72), not on this page (REQ-SET-07).",
    "EXISTS", BUILT,
    "On an owner's phone with three accounts: S-73 lists the three with their roles; changing one role shows on that person's phone after its next sync; removing one asks first, says that the music, playlists and downloads stay on the server, and the removed person can no longer sign in; a member has no row that opens the page.", "Walk with two accounts on the rig + a server test of the role change.", "inventory S-73."))
b.append(C("REQ-ACC-06", "Private listening", "SHOULD",
    "Private listening shall stop a person's plays from being added to their history, counted, or shown as \"now playing\" to others.",
    "EXISTS", "(read) the setting exists (<code>household_settings_screen.dart</code>); what REQ-SOC-08 now says about it (a person with private listening on is never shown) is MISSING.",
    "With it on, no friend sees the person's song and the history does not grow.", "Test + walk.", "inventory S-73; D-78."))
b.append(C("REQ-ACC-07", "Deleting my account", "COULD",
    "A person shall later be able to delete their account and everything the server holds for them, after an explicit question.",
    "MISSING", "(read) not built; later.",
    "Deleting removes the account, its playlists, likes and history from the server, and says so.", "Later; test.", "<code>docs/21</code> section 6.",
    ruling="Later: not in the first version (the advisor, 22 Dec 2026). The card stays as it is."))
b.append(h3("The owner's view of the same app (decision D-81, advisor's pick written for the owner to overrule)"))
b.append(P("REQ-ACC-09", "One app for everybody; the owner role adds a section and members never see it", "SHOULD",
    "There shall be one app, not an administrator's app and a listener's app: a person whose role is owner sees the extra section of REQ-ACC-10 to 13 inside it, and a member sees none of it and cannot reach it by a link; every owner action the app offers shall call the same server routes the web admin pages call (REQ-CLT-01, <code>docs/36</code> section 1), and the server shall refuse it from a member with a sentence.",
    "PARTIAL", "(read) the app already has one build and already branches on the role: the profile menu shows an extra row only to an owner (<code>you_drawer.dart</code>), the invitation dialog and the people page change for an owner (<code>invite_dialog.dart</code>, <code>people_screen.dart</code>); the role comes from <code>me.isOwner</code> in <code>encore_people.dart</code>. The real pictures of a member (build 183) show no owner row. A picture of the owner's view is not taken yet (the atlas says so).",
    "A member and an owner sign in on two emulators: the owner sees the section and the member does not; a member who calls an owner route with a hand-made request gets the refusal sentence; the route list shows each owner action served by one route for both the app and the web pages.",
    "Walk with two accounts + a route table test, <code>TC-ACC-09</code>.",
    "The owner asked whether the admin and the listener app should differ and said an admin \"would have more informations, can switch up things in the server quickly\" (D-80). One build keeps one thing to test, to sign and to update on every phone; the people who need the extra are the same people who already carry the app. The two builds option was not chosen because every owner is also a listener.",
    reuse="<code>you_drawer.dart</code> and <code>people_screen.dart</code> already branch on the role."))
b.append(P("REQ-ACC-10", "The owner sees the server's health on Your server", "SHOULD",
    "For an owner, Your server (S-71) shall open with a status card of one line per thing, each with a state (working, needs you, not working) and, when it needs the owner, the one thing to do: the music server; songs from the web (YouTube); free disk space and about how many songs fit; the last backup; the version and whether an update exists; how many people and devices are signed in. The lines shall come from the same <code>admin/health</code> route as the web admin's Home (W-02), be cached with the time they were read, and be shown within the class S time (REQ-NFR-18).",
    "MISSING", "(read) Your server today shows the server's name, the addresses with a timing, the switch for songs the server does not have and the lyrics source (real picture of a member, build 183); no health line. The web admin Home shows nine such lines (real picture, build 183, a browser); its route exists.",
    "On an owner's phone the card shows the six lines within 2 s on the home network; stopping the music server on the rig turns its line to not working within one minute and says what to do; the same lines are on the web Home.",
    "Walk on the rig + a route test, <code>TC-ACC-10</code>.",
    "The owner expects \"more informations\" for an admin (D-80). Reusing <code>admin/health</code> costs no second implementation; the six lines are the ones the web Home already shows.",
    reuse="<code>admin/health</code> and the web admin Home (W-02)."))
b.append(P("REQ-ACC-11", "A few quick, reversible switches for the owner", "SHOULD",
    "Under the status card an owner shall have the switches that take effect at once and can be undone: <b>Invite someone</b> (which exists) and <b>Pause keeping songs and imports</b> for everybody (a pause that the keeper and the import service read live; server work owed, REQ-SRV). Each shall say what it does to other people before it is changed (\"imports for 3 people will wait\") and show Undo for 5 seconds. <b>The switches for songs from the web and for suggestions are not here</b> while their add-ons take effect only at the next start (<code>docs/35</code> section 4: \"a stored choice takes effect when the server next starts\"): they stay on the web admin (REQ-ACC-12), where <code>docs/35</code> rule 5 puts the restart button. If a setting is later applied live (<code>docs/35</code> section 3 gives a setting a <code>live</code> flag, \"applies without a restart\"; whether any add-on setting is marked live today was not checked), its switch may be added here under the same rules.",
    "PARTIAL", "(read) Invite someone exists for owners (<code>invite_someone.dart</code>, <code>invite_dialog.dart</code>); a live pause does not exist; whether any add-on applies live today was not found (the stored choices apply at the next start).",
    "Invite someone makes a link in under 2 s; Pause stops new keeping and importing within 10 s and its Undo resumes them; the web admin shows the pause on its next refresh.",
    "Walk with two accounts + a server test of the pause, <code>TC-ACC-11</code>.",
    "\"can switch up things in the server quickly\" (D-80). The list is cut to what is immediate and reversible, so a slip of a thumb costs nothing and nothing here promises what the server cannot yet do.",
    reuse="The invitation dialog; the keeper and import services."))
b.append(P("REQ-ACC-12", "Anything destructive or slow stays on the web admin, one tap away", "MUST",
    "Updating, switching an add-on on or off (the ones that carry a risk text, Soulseek, and every one that needs a restart, with the restart button of <code>docs/35</code> rule 5), checking the address for away from home (shown, never signed in from a page: REQ-ACC-14), backups, logs and removing a person shall stay on the web admin pages (W-02 to W-09), reached from the owner's section by <b>Open the admin pages</b>, which opens the browser at the server's address (the home address on the home network, the away address otherwise); a member does not see the link. <b>Restoring a backup is not offered on any page</b>: it stays at the computer, where the backup key is entered and never passes through the server (D-94(1), <code>docs/36</code> section 3); the app says so in one sentence instead.",
    "MISSING", "(read) the link does not exist; the admin pages exist and are reached by typing an address; the Backups page as built says that a restore \"is a command on the server computer and never a button\" (real picture, build 183), which agrees with D-94(1) and differs from the drawing W-09 and REQ-HST-05 (Restore as a button after a question): that drawing is corrected when the Host's pages are reviewed.",
    "The link opens the admin sign-in page in the phone's browser on the home network (every admin route answers only there: <code>server/encore_server/encore_server/routes/common.py:401</code>), says so in one sentence away from home, and is absent for a member; no page of the admin offers Restore, and the sentence about a restore names the computer.",
    "Walk, <code>TC-ACC-12</code>.",
    "The web admin fits a phone, a tablet and a PC (D-93). A keyboard, a large screen and a copy-paste of a recovery key still suit the risky jobs, and every one of them is also a command (D-61); the app gains the quick, reversible part only (D-81). The restore is the one job that needs the key at the computer (D-94(1)).",
    reuse="D-18; D-61; D-94; <code>docs/36</code>."))
b.append(P("REQ-ACC-13", "The owner is told when the server needs them", "SHOULD",
    "A person with the owner role shall get an entry in the bell, and a phone notification only if they switched owner notices on, when: the music server is not answering; songs from the web stopped working; free disk space is below the server's one floor (<code>ENCORE_MIN_FREE_GB</code>, 10 GB by default: <code>server/encore_server/encore_server/config.py:148</code>) or 5 % of the disk, whichever is larger; a backup failed or none was made for 3 days; an update exists; a new person joined by an invitation (exists). The notices shall be a new kind sent only to owners, shall say what to do in a sentence, and shall carry no secret, address or file name.",
    "PARTIAL", "(read) the notification kinds today are release, jam, invite_used and import_done (<code>notifications.py</code>); only accounts and the import service send; nothing sends a health notice.",
    "Stopping the rig's music server makes one entry appear on the owner's phone within 5 minutes and none on a member's; the entry clears itself when it works again.",
    "Walk on the rig, <code>TC-ACC-13</code>.",
    "A spare laptop or a Pi sleeps, loses power and runs out of disk more than a rack server (REQ-INS-05, 06); the owner is the only person who can fix it and may not look at an admin page for weeks. The thresholds are ours.",
    reuse="<code>notifications.py</code> and the bell (S-24)."))

b.append(P("REQ-ACC-14", "Away from home is shown and checked, never signed in from a page", "SHOULD",
    "The away-from-home address (Tailscale Funnel) shall be shown and checked from the admin pages, and no page shall install Tailscale or sign in to it (D-94(2)): the page shall show the command that does it (the installer's line or <code>encore funnel on</code>), the address as it is now, a test from outside, and the switch on or off that already exists; when something is missing it shall say which step is missing and who does it. The invitation dialog's note shall link to that page, and the dialog shall show the command, never run a sign-in. The command stays the second door and both end in the same state (D-61).",
    "PARTIAL", "(read 10 Dec 2026) the admin Away page exists and switches the address on or off for a Tailscale that is already set up (<code>server/encore_server/encore_server/web/away.js:117</code>, through the helper: <code>server/encore_server/encore_server/routes/admin_helper.py:123</code>); installing Tailscale and signing in are never shown on a page, by the code's own rule (<code>server/encore_server/encore_server/web/away.js:2</code>), which D-94(2) confirms is right; what is missing is the command shown with its steps, a test from outside, and the invitation dialog's link to the page.",
    "With Tailscale installed and signed in on the test server: the page shows the command, the current address, a test from outside that says reachable or not, and the switch; switching off and on ends in the same state as the command (<code>encore funnel status</code> read before and after); with Tailscale missing the page says so and names the command, and no page asks for a Tailscale login. The invitation dialog links to the page.",
    "A walk on the rig and a state comparison, <code>TC-ACC-14</code>.",
    "D-61 (a button and a command are equal doors) and the owner's (D-82) question about the \"tailscale stuff\" in an invitation; D-94(2) decides that the page shows the command, checks and switches and never signs in; the steps are Tailscale's own and were not read.",
    reuse="Add-on <code>away</code>; the admin Away page (W-0x); <code>encore funnel</code>."))

b.append(P("REQ-ACC-15", "The owner's section: its six lines, its words, and what is not in it", "SHOULD",
    "For a person with the owner role, Your server (S-71) shall show, above what a member sees, the status card of REQ-ACC-10 and the quick rows of REQ-ACC-11, drawn in ACC-2 to ACC-7. Each status line shall show a mark and a word for its state (a tick and \"Working\", an exclamation mark and the words of what is wrong, a cross and \"Not working\"), never colour alone, and, when it needs the owner, one sentence with the one thing to do; the card shall have these six lines in this order: the music server, songs from the web, free space, the last backup, the version, people and devices. Under it: <b>Invite someone</b>, <b>Pause keeping songs and imports</b> (a switch that acts at once, with Undo for 5 s, a standing banner with Resume while it lasts, and a line that says what it does to other people before it is used), <b>Away from home</b> as a status line that opens the admin pages, and <b>Open the admin pages</b>. <b>Restart, update, restore, backups, setting up Away from home and removing a person are not buttons in the app</b>: the card tells the owner to use the admin pages (REQ-ACC-12). With no address that works from where the phone is, Open the admin pages shall say so in one sentence and shall not open a page that cannot load. A member shall see none of it (REQ-ACC-09), and a setting \"Your server needs you\" in Settings, Notifications shall exist for an owner only, off by default (REQ-ACC-13).",
    "MISSING", "(read) none of it exists; the member's Your server page is in the atlas (S-71, build 183) and has no health line; <code>docs/35</code> section 4 says an add-on switch takes effect at the next start, which is why no add-on switch and no Restart is drawn here.",
    "TC-ACC-15: on an owner's phone the card shows the six lines in the order above within the class S time; a stopped music server shows a cross and its sentence within one minute; Pause acts within 10 s, shows its banner and Undo, and Undo resumes; with no reachable address the sentence appears and no browser opens; on a member's phone nothing of it is present; every line, switch and button is at least 48 dp tall and the last one is above the three-button bar.",
    "A walk with two accounts on the rig, <code>TC-ACC-15</code>.",
    why="The owner asked what an admin would have more of, \"can switch up things in the server quickly\" (D-80). The cut to what is immediate and reversible, the exact lines, the marks, the Resume banner and the hand-off for everything slow follow decision D-81 and REQ-ACC-10 to 12; the words are the advisor's.",
    reuse="REQ-ACC-10 to 14; <code>admin/health</code>; the invitation dialog; the bell (S-24)."))
b.append(h3("Drawings of the owner's section (added 10 Dec 2026)"))
b.append(holes.ACC_FRAMES)
b.append(controls([
    K("Server status card on Your server", "Z4", "Shows six health lines and what to do about any that needs the owner.", "S", "Cached lines with their time when the server is away.", "REQ-ACC-10, 15", "MISSING"),
    K("Pause keeping songs and imports", "Z4", "Stops the server's keeping and importing for everybody until resumed; says first what it does to other people.", "S owed: a live pause; the switch shows its state at once", "The jobs wait; the web admin shows the pause; a banner and Undo for 5 s.", "REQ-ACC-11, 15", "MISSING"),
    K("Resume (the banner of ACC-3)", "Z4", "Lets keeping and imports go on for everybody.", "I the banner goes at once; the server is told behind it", "The jobs go on; the switch is off.", "REQ-ACC-11, 15", "MISSING"),
    K("Undo (snackbar after Pause)", "Z11", "Reverses the pause just made; the snackbar goes by itself after 5 s.", "I", "The jobs go on.", "REQ-ACC-11", "MISSING"),
    K("Invite someone", "Z4", "Makes a link that works once, for one person.", "S", "The invitation dialog (exists).", "REQ-ACC-11", "EXISTS"),
    K("Away from home (status line)", "Z4", "Shows working or not set up; a tap opens the admin pages at that page.", "L", "The browser, at the home or the away address.", "REQ-ACC-12, 14, 15", "MISSING"),
    K("Open the admin pages", "Z4", "Opens the web admin in the phone's browser.", "L", "The browser, at the home address or the away address; with none that works, one sentence (ACC-7).", "REQ-ACC-12, 15", "MISSING"),
    K("An owner notice in the bell", "Z3", "Tells the owner the server needs them, with the one thing to do; the entry is in What's new.", "I", "Opens What's new at that entry.", "REQ-ACC-13", "MISSING"),
    K("Your server needs you (Settings, Notifications, owners only)", "Z4", "Lets a notice of this kind reach the phone's notification shade; off by default.", "I", "Android asks for its notification permission only now.", "REQ-ACC-13, 15", "MISSING"),
]))
b.append(asbuilt.kept_card("ACC", 8, "account screens"))
b.append(holes.ACC)
b.append(h2("4. State table"))
b.append(states([
    ("Profiles: one / several / add / remove with a reason", "existing drawings of S-05", "REQ-ACC-01", "linked"),
    ("The profile menu: open / one / several profiles", "existing drawings of S-27; the Friends row is A-1", "REQ-ACC-02", "A-1"),
    ("Your account: loaded, picture change, refused picture, wrong password, devices", "existing drawings of S-28", "REQ-ACC-03", "linked"),
    ("People and household: loaded, adding, removing", "existing drawings of S-73", "REQ-ACC-05", "linked"),
    ("Your server for an owner: loaded, paused, a line that needs you, the bell and its setting, no address that works", "the six lines and the quick rows", "REQ-ACC-10 to 13, 15", "ACC-2 to ACC-7"),
]))
b.append(h2("5. Test cases owed"))
b.append(tests([
    ("TC-ACC-01 to 06", "REQ-ACC-01 to 06", "Existing tests plus a two-profile, two-device walk on profiles A and B"),
    ("TC-ACC-07", "REQ-ACC-07", "Later"),
    ("TC-ACC-14", "REQ-ACC-14", "A walk on the rig: the button and the command end in the same state"),
    ("TC-ACC-15", "REQ-ACC-15", "A walk with two accounts on the rig: the owner's section, Pause with Undo, no reachable address, a member sees none of it"),
]))
b.append(asbuilt.appendix("ACC", "".join(b), "REQ-ACC-08"))
page("req-acc.html", "Accounts, people and invitations (REQ-ACC)", "Accounts",
     "Accounts, profiles on a phone, and People",
     "Profiles on one phone, the profile menu, the account's own settings, sign out, and the household page. The picture and who can see what are in the friends and profiles page (REQ-SOC).",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-05</code>, <code>S-27</code>, <code>S-28</code> (shared with SOC), <code>S-73</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("acc written")
