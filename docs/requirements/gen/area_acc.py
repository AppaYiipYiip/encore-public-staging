from carry import *
import asbuilt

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
    ("Who's listening: a profile row; More about (⋮); Remove from this device; Add someone", "Switches the person who listens on this phone (nobody is signed out); removes a profile with a reason; adds one by signing in or joining", "S-02, S-03", "REQ-ACC-01", "EXISTS"),
    ("The profile menu (avatar, top left of Home): Add someone, What's new, People, Settings, Your server, Add account, Sign out", "The rows of the account menu; only rows whose screen exists (D-34)", "Each screen", "REQ-ACC-02", "EXISTS"),
    ("Friends (new row in the profile menu)", "Opens S-57", "S-57", "REQ-ACC-02", "MISSING"),
    ("Sign out: question, Cancel, Sign out", "Says the music and playlists stay on the server and that this phone forgets the login and removes its copy of the library", "S-04", "REQ-ACC-04", "EXISTS"),
    ("Your account: display name, change password, your devices, private listening", "Edits the person's own details; lists this phone and the others, and signs one out", "—", "REQ-ACC-03", "PARTIAL"),
    ("Household: Show \"New on the server\"; Private listening; Signed in as", "Shows or hides the shelf; stops history, play counts and \"now playing\"", "—", "REQ-ACC-05, 06", "EXISTS"),
]))
b.append(h2("3. Requirements"))
b.append(C("REQ-ACC-01", "Several people on one phone", "MUST",
    "A phone shall hold several profiles, each with its own library, playlists and downloads; switching shall sign nobody out; removing one shall give a reason first.",
    "EXISTS", BUILT,
    "Two profiles on one phone: switching shows each person's own library at once, from the phone's own database; removing one asks and deletes only that profile's copy.",
    "Walk + existing tests.", "inventory S-05; <code>docs/32</code>."))
b.append(P("REQ-ACC-02", "The profile menu lists only what exists, and Friends", "SHOULD",
    "The profile menu shall list only rows whose screen exists (D-34) and shall gain a Friends row that opens the friends list (S-57).",
    "PARTIAL", "(read) <code>you_drawer.dart</code> lists seven rows; no Friends row.",
    "The menu shows no row that leads nowhere; Friends opens S-57 and shows a badge when a request waits.",
    "Walk + widget test.",
    "Friends are the owner's request of 9 Dec 2026; where to reach them is not said, so the advisor puts the entry beside the other account rows."))
b.append(C("REQ-ACC-03", "Your account: name, password, devices", "SHOULD",
    "Your account shall let a person change their display name and password, see this phone and their other devices, and sign one out.",
    "PARTIAL", "(read) the household page shows who is signed in; the full account screen with devices is marked new in the inventory.",
    "The three edits work; signing out another device signs it out at its next contact with the server.",
    "Test + two-device walk.", "inventory S-28 (<code>docs/32</code> DV-3)."))
b.append(C("REQ-ACC-04", "Signing out says what it does", "MUST",
    "Signing out shall ask first and say that the music and playlists stay on the server and that this phone forgets the login and removes its copy of the library.",
    "EXISTS", "(read) <code>sign_out.dart</code>.",
    "The question and its two sentences appear before anything is removed.", "Existing tests.", "inventory S-27, S-28."))
b.append(C("REQ-ACC-05", "People and household (owner's page)", "SHOULD",
    "The household page shall let an owner see who has accounts, show or hide the \"New on the server\" shelf, and see who is signed in.",
    "EXISTS", BUILT,
    "The page matches the drawing for each state.", "Walk.", "inventory S-73."))
b.append(C("REQ-ACC-06", "Private listening", "SHOULD",
    "Private listening shall stop a person's plays from being added to their history, counted, or shown as \"now playing\" to others.",
    "EXISTS", "(read) the setting exists (<code>household_settings_screen.dart</code>); what REQ-SOC-08 now says about it (a person with private listening on is never shown) is MISSING.",
    "With it on, no friend sees the person's song and the history does not grow.", "Test + walk.", "inventory S-73; D-78."))
b.append(C("REQ-ACC-07", "Deleting my account", "COULD",
    "A person shall later be able to delete their account and everything the server holds for them, after an explicit question.",
    "MISSING", "(read) not built; later.",
    "Deleting removes the account, its playlists, likes and history from the server, and says so.", "Later; test.", "<code>docs/21</code> section 6."))
b.append(asbuilt.kept_card("ACC", 8, "account screens"))
import holes
b.append(holes.ACC)
b.append(h2("4. State table"))
b.append(states([
    ("Profiles: one / several / add / remove with a reason", "existing drawings of S-05", "REQ-ACC-01", "linked"),
    ("The profile menu: open / one / several profiles", "existing drawings of S-27; the Friends row is A-1", "REQ-ACC-02", "A-1"),
    ("Your account: loaded, picture change, refused picture, wrong password, devices", "existing drawings of S-28", "REQ-ACC-03", "linked"),
    ("People and household: loaded, adding, removing", "existing drawings of S-73", "REQ-ACC-05", "linked"),
]))
b.append(h2("5. Test cases owed"))
b.append(tests([
    ("TC-ACC-01 to 06", "REQ-ACC-01 to 06", "Existing tests plus a two-profile, two-device walk on profiles A and B"),
    ("TC-ACC-07", "REQ-ACC-07", "Later"),
]))
b.append(asbuilt.appendix("ACC", "".join(b), "REQ-ACC-08"))
page("req-acc.html", "Accounts, people and invitations (REQ-ACC)", "Accounts",
     "Accounts, profiles on a phone, and People",
     "Profiles on one phone, the profile menu, the account's own settings, sign out, and the household page. The picture and who can see what are in the friends and profiles page (REQ-SOC).",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Screens: <code>S-05</code>, <code>S-27</code>, <code>S-28</code> (shared with SOC), <code>S-73</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("acc written")
