"""08-research.html: what the competition and the platforms do, with the address of every claim, the date it was read, and what it changed here.

Rules of this page (D-79): a number from somebody else is stated only with its source; "measured" is said only for a measurement, a vendor's own claim is
called a vendor claim; what could not be read is listed under "Not read", never filled in from memory.
"""
from gen import *

READ = "9 Dec 2026"

b = []
b.append(decided([
    "<strong>What this page is for.</strong> The owner asked (D-79) that the baseline look at what the competition does before anything is built: speed (Spotify, Apple Music), quality (Jellyfin, Plex), friends and Jam (Spotify, Apple, Jellyfin), other clients and voice. "
    "Every row below is one source, what it says, how reliable that is, and which requirement it changed or backs.",
    "<strong>Where the speed numbers come from.</strong> Spotify and Apple publish no frame or latency numbers for their apps (none was found). The only first-hand numbers are Google's Android vitals definitions (R-01 to R-03). So the speed targets in <a href=\"02-nfr.html\">02-nfr</a> are measured against Google's lines and, later, against open-source players run on the same phone (measurement M-10), never against a competitor number nobody published.",
    "<strong>What was not read</strong> is listed in section 6. Where a page was only seen as a search result, the row says so.",
]))

b.append(h2("1. Method, in plain words", "method"))
b.append(ul([
    "A claim is written with its address, the date it was read (all on " + READ + ") and its kind: <b>official</b> (the vendor's or project's own documentation), <b>vendor claim</b> (a marketing statement about its own product), <b>project README</b> (the project's own statement of what it measured), <b>forum or third party</b> (not authoritative), or <b>search result only</b> (the page itself was not opened, so only its summary was seen).",
    "A number is called <b>measured</b> only when somebody measured it. Everything else is a claim. Encore's own measurements are the M-numbers on <a href=\"02-nfr.html\">02-nfr</a>; none of them has been run yet.",
    "Each source says which requirement it feeds. A source with no requirement behind it is not on this page.",
    "Reading was done with a web search and, for the pages that matter most, a fetch of the page itself.",
]))

SRC = [
    # id, kind, address, what it says, limits, feeds
    ("R-01", "official", "https://support.google.com/googleplay/android-developer/answer/9844486",
     "Play Console help, Android vitals. A cold start of 5 seconds or more, a warm start of 2 seconds or more, a hot start of 1 second or more count as slow. \"Excessive slow frames\": more than 50 % of frames take over 16 ms. \"Excessive frozen frames\": more than 0.1 % of frames take over 700 ms. Overall bad-behaviour lines: a user-perceived crash rate of 1.09 % and an ANR rate of 0.47 % of daily users; 8 % on a single phone model.",
     "A different Google page (games vitals) derives its slow-frame limit from the target frame rate and gives 18.54 ms at 60 fps; the 16 ms line is used here because it is stricter. No bad-behaviour percentage is stated for slow start or slow rendering. The page shows no revision date.",
     "REQ-NFR-01, 02, 13, 14"),
    ("R-02", "official", "https://developer.android.com/topic/performance/vitals/render",
     "A frame must render in under 16 ms for 60 fps, 11 ms for 90 fps and 8 ms for 120 fps. A slow frame is between 16 ms and 700 ms; a frozen frame is longer than 700 ms (up to 5 s).",
     "No revision date shown. It defines the budget; it does not say how many frames may miss it.",
     "REQ-NFR-01, REQ-LST-07"),
    ("R-03", "official", "https://developer.android.com/topic/performance/vitals",
     "The core vitals and their bad-behaviour lines (crash 1.09 %, ANR 0.47 %, excessive partial wake locks 5 %). The page says apps over the limits for memory use, bitmap memory use or code optimisation may lose store visibility from February 2027.",
     "No revision date shown. Encore is not on Google Play today, so these are quality lines, not a store rule that applies to it yet.",
     "REQ-NFR-14, 25"),
    ("R-04", "official (search result only)", "https://docs.flutter.dev/perf/best-practices",
     "Flutter's own advice: measure in profile mode on a real device, never in debug mode; the performance overlay shows the UI thread and the raster thread against the frame budget (16 ms at 60 fps; half of that at 120 Hz); build long lists lazily.",
     "Only the search summary was seen; the page was not opened.",
     "REQ-LST-07, TC-LST-07"),
    ("R-05", "official", "https://support.spotify.com/us/article/jam/",
     "Spotify Jam: Premium is needed to start and host; a free user can join a Jam a Premium user hosts. Invite by QR code or link, or by bringing phones within about 1 m. Friends on the same Wi-Fi are invited without the host asking. The host can remove one person or everyone, and can switch off \"Let others change what's playing\" so that guests can only add songs. If the host leaves, the Jam ends for everyone. No maximum number of people is stated.",
     "Vendor support page. Says nothing about how the sound is kept in time.",
     "REQ-JAM-09, 12, 13, 14, 18"),
    ("R-06", "official (search result only)", "https://support.apple.com/en-us/HT212862",
     "Apple Music SharePlay: on a call everyone hears the same song with shared controls; a host on HomePod, Apple TV or CarPlay lets people in by QR code and approves each request; on the web and Apple TV a guest needs to be signed in but not subscribed.",
     "Apple's pages disagree on whether a guest needs a subscription (the call page implies they need access to the music). Only search summaries were seen.",
     "REQ-JAM-09, 18, REQ-GRP-04"),
    ("R-07", "forum and third party", "https://www.androidauthority.com/jellyfin-syncplay-explained-3530437/ and https://forum.jellyfin.org/",
     "Jellyfin SyncPlay keeps a group in step: small drift is corrected by changing the playback speed, large drift by a seek. People report it failing behind a reverse proxy until WebSocket support was switched on, and behind a CDN proxy until the proxy was turned off for that name. Sources disagree on which clients support it; the native TV and iOS clients were reported as lacking it.",
     "The drift method is a third party's description. The official page could not be read (section 6).",
     "REQ-JAM-15, REQ-NFR-11, TC-JAM-27"),
    ("R-08", "official (search result only) and blog", "https://support.plex.tv/articles/push-notifications/ and https://blog.lon.tv/2023/02/02/new-plexamp-features-guest-dj-and-nfc-tags/",
     "Plex shares a library by an email invitation the person accepts or declines; its push settings have a Friends category, and for a shared server the server's owner must switch push on. Plexamp's \"Guest DJ\" adds similar-sounding songs from sonic analysis (needs a paid plan).",
     "The Plex pages returned an error when fetched; only summaries were seen. A 2022 forum post says friend activity pushes did not exist then; the present state is unknown.",
     "REQ-JAM-22, REQ-SOC-03"),
    ("R-09", "official", "https://docs.funkwhale.audio/develop/developer/federation/index.html and https://docs.funkwhale.audio/administrator/configuration/instance-settings.html",
     "Funkwhale (a self-hosted music server with federation): a follow of a public library is accepted automatically, of a private one needs the owner's approval; servers talk by ActivityPub; the admin has switches \"Federation enabled\", \"Enable allow-listing\" and \"API requires authentication\".",
     "Describes library follows, not friends or profiles. Defaults are not stated.",
     "REQ-SOC-07, 12, 20, REQ-SRV-10"),
    ("R-10", "official", "https://www.navidrome.org/docs/usage/sharing and https://www.navidrome.org/docs/developers/subsonic-api",
     "Navidrome: sharing is one server-wide switch; a share link expires after a year unless changed; playlists are public or private, and its Subsonic endpoint returns every playlist, including other people's private ones, so the client has to hide them. Compatible with Subsonic API 1.16.1 with exceptions, and OpenSubsonic extensions are being added.",
     "The private-playlist behaviour is stated in a user's report of the endpoint (search summary); the documentation page was not read to the end.",
     "REQ-SOC-06, REQ-SRV-05, TC-SRV-05"),
    ("R-11", "official and forum", "https://opensubsonic.netlify.app/docs and https://support.symfonium.app/t/expanding-subsonic-api/1115",
     "OpenSubsonic extends the Subsonic API without breaking it (new fields, new parameters); a server lists what it supports through <code>getOpenSubsonicExtensions</code>. A commercial third-party client says it connects to the majority of Subsonic-compatible servers and to all OpenSubsonic servers.",
     "Search summaries. No current list of which clients support which extension was found. One open-source client was reported in an old thread as not yet using OpenSubsonic.",
     "REQ-CLT-07"),
    ("R-12", "official", "https://f-droid.org/2022/12/18/unifiedpush.html and https://nextcloud.com/blog/unifiedpush-android-nextcloud-talk/ and https://docs.ntfy.sh/subscribe/phone",
     "UnifiedPush has three parts: a distributor app on the phone, a push server the distributor stays connected to, and the app. The server that wants to notify sends a plain HTTP request to the push server. Nextcloud Talk and ntfy use it without Google's services. Apps that support it are still few (mostly Matrix and Mastodon clients).",
     "Search summaries. It needs the person to install a second app (the distributor), which an ordinary person will not do.",
     "REQ-JAM-22, REQ-SRV-12, decision A-4"),
    ("R-13", "official", "https://companion.home-assistant.io/docs/notifications/notification-details and https://developers.home-assistant.io/docs/android/tips/fcm_push_notification",
     "Home Assistant (self-hosted, no vendor server in the path): its phone app delivers push through Google's Firebase Cloud Messaging by default, can instead keep a WebSocket to the server (\"Local Push\"), and its Android build without Google services only uses the WebSocket. The documentation says push is the one feature that sends message content outside the user's own instance.",
     "Search summaries. Encryption of the push content over Firebase is disputed between sources and is not relied on here.",
     "REQ-JAM-22, REQ-SRV-12, decision A-4"),
    ("R-14", "official (search result only)", "https://developer.android.com/media/implement/assistant",
     "Google Assistant talks to a media app through its media session. An app that handles <code>ACTION_PLAY_FROM_SEARCH</code> (<code>onPlayFromSearch</code>) receives the spoken words as a query and a bundle of extras; with no name (\"play music on the app\") the query is empty and the app plays what it was playing.",
     "Search summary; the exact extras keys were not read.",
     "REQ-CLT-05"),
    ("R-15", "official (search result only)", "https://developer.apple.com/documentation/sirikit/media",
     "Siri: an iOS app handles <code>INPlayMediaIntent</code> in an Intents extension (resolve, confirm, handle); an app that adds it is supported on HomePod too. Developers report cases where Siri authorisation is granted and the extension is still not called.",
     "Search summary; the entitlements and plist keys were not read.",
     "REQ-CLT-04, 06"),
    ("R-16", "official (search result only)", "https://developer.amazon.com/docs/alexa/custom-skills/security-testing-for-an-alexa-skill.html and https://developer.amazon.com/docs/alexa/account-linking/requirements-account-linking.html",
     "Alexa: the skill's address must be HTTPS and must check the request signature; account linking uses OAuth 2.0 with an authorisation-code grant and a certificate from an approved authority; certification needs working test credentials for each language.",
     "General custom-skill rules; the Music Skill API's own rules were not read.",
     "REQ-CLT-06"),
    ("R-17", "official (search result only)", "https://developer.android.com/distribute/essentials/quality/tv",
     "Android TV quality: every control reachable and visibly focused with a D-pad, no touchscreen required, centre press pauses and resumes, left and right rewind and fast-forward, playing must keep the screen from going ambient, a 320x180 banner.",
     "Written mainly for video; which items apply to a music app was not decided from the page.",
     "REQ-CLT-03"),
    ("R-18", "official (search result only)", "https://faq.whatsapp.com/694350718331007/",
     "WhatsApp mutes a chat for 8 hours, 1 week or always; messages still arrive, there is no sound.",
     "Search summary of the FAQ.",
     "REQ-SOC-18"),
    ("R-19", "forum", "https://support.discord.com/hc/en-us/articles/215253258",
     "Discord's help page says a mute has a duration dropdown; the list 15 minutes, 1 hour, 8 hours, 24 hours, until turned back on comes from a community request post, not from Discord's page.",
     "Not authoritative on the list; may have changed.",
     "REQ-SOC-18"),
    ("R-20", "official", "https://support.spotify.com/us/article/privacy-and-social-controls/",
     "Spotify: followers see what you listen to by default; a Private Session hides it and ends after 6 hours of inactivity; one switch stops sharing; a list of blocked people; a switch for showing followers and following; a playlist can be made fully private.",
     "Search summary; what a block hides on a profile is not stated.",
     "REQ-SOC-06, 08, 11"),
    ("R-21", "project README", "https://github.com/badaix/snapcast",
     "Snapcast (synchronous multi-room audio): each client keeps its clock in step with the server, the server tags audio chunks with its own time, each client plays a chunk at the right moment and corrects small drift by dropping or repeating single samples. The project states a typical deviation below 0.2 ms (a fork says below 1 ms).",
     "The project's own claim for wired and wireless computers, not for phones driving Bluetooth speakers.",
     "REQ-JAM-15, REQ-GRP-05, 10, 11"),
    ("R-22", "vendor claim", "https://developer.nvidia.com/blog/ampme-connects-your-phone-with-others-to-make-one-sound-system/ and https://venturebeat.com/business/ampme-plans-to-kill-bluetooth-speakers-by-syncing-music-between-smartphones",
     "AmpMe, the best-known phones-as-one-speaker app: it first synced by audible clicks, then by ultrasound, then (\"Predictive Sync\") through a hotspot made by the host phone; the vendor says it is in perfect sync 95 % of the time. A report says each phone still needs its own internet to stream; reviews mention an echo effect and cut-outs.",
     "The 95 % is the vendor's claim; the reports are old. It is the nearest existing product to REQ-GRP-05.",
     "REQ-GRP-05, 06, 07"),
    ("R-23", "official", "https://jellyfin.org/docs/general/installation/container",
     "Jellyfin installs with a container command or a compose file, then the person opens port 8096 in a browser, where a wizard asks for the language, an administrator and the media libraries.",
     "No install time is published by Jellyfin or by anyone read here. Plex's setup page was not readable.",
     "REQ-HST-02, measurement M-11"),
    ("R-24", "project page", "https://github.com/jmshrv/finamp",
     "Finamp (a Jellyfin music player): offline downloads are its main feature, with transcoded downloads to save space; a store review reports that covers are not kept in offline mode.",
     "A project page and one review.",
     "REQ-DLD-03, REQ-NFR-15"),
    ("R-25", "official", "https://support.spotify.com/us/article/shuffle-play/ (read in full) and https://newsroom.spotify.com/2025-11-13/shuffle-update-fewer-repeats/ (read in full; dated 13 Nov 2025)",
     "Spotify's shuffle: off plays in order; on plays randomly. Premium chooses a shuffle style: <em>Fewer repeats</em> (the new default; it remembers what was recently played and picks \"the best option from multiple random sequences based on a freshness score\") or <em>Standard</em> (every track an equal chance, repeats possible). <em>Smart Shuffle</em> is a separate switch that mixes in recommendations \"that match the vibe\", each marked with a badge next to the artist name; the shuffle button cycles off, shuffle, Smart Shuffle; Smart Shuffle is for playlists and Liked Songs; on mobile free accounts it is always on; Premium turns it off under Settings, Playback, \"Include Smart Shuffle in play modes\". Both free and premium can tap a song while shuffling to play it next without reshuffling.",
     "First-hand and in full. <strong>The pages do not state</strong> the share of recommended songs, a minimum playlist size, or what the listener can do with a recommended song; the freshness formula and look-back window are not given (the support page points to an engineering post that was not read). A search summary said one in three for playlists over 15 songs; that was not on the page and is not used.",
     "REQ-REC-10 to 13"),
    ("R-26", "official, from a search summary", "https://www.navidrome.org/docs/usage/integration/external-services/ and https://www.navidrome.org/docs/developers/subsonic-api/",
     "Navidrome's similarity comes from \"agents\": ListenBrainz is on by default (similar artists, top songs, similar songs); Last.fm is optional (a key); Instant Mix uses Last.fm when a key is set and falls back to Deezer; the Subsonic calls <code>getSimilarSongs</code> and <code>getSimilarSongs2</code> take a song, album, artist or playlist and, when the outside services give too few, add songs from the library. An open issue on v0.64.2 says one fallback is skipped when the track-level lookup is empty. A plugin (AudioMuse-AI) can supply audio-based similarity.",
     "Read from a search summary, not the pages. Whether the issue is fixed was not checked.",
     "REQ-REC-04, 05, 24"),
    ("R-27", "official and community, from search summaries", "https://www.plex.tv/plexamp/ and https://forums.plex.tv/t/sonic-analysis-never-starts-dj-track-radio-and-similar-artists-unavailable-macos-plex-pass/940141",
     "Plexamp's sonic features (Sonic Adventure, sonically similar tracks, radios, Guest DJ) run on the person's own server from a neural-network analysis of each file; they are a paid feature; users report a first analysis of a large library taking days to weeks and features silently unavailable while analysis has not started. Library Radio weighs Last.fm popularity, the person's star ratings and when a track was last played.",
     "Search summaries of vendor and forum pages; the days-to-weeks is user-reported, not Plex's figure.",
     "REQ-REC-24; M-15"),
    ("R-28", "article", "https://www.nngroup.com/articles/response-times-3-important-limits/",
     "The three response-time limits (Jakob Nielsen, NN/G): about 0.1 s feels like direct manipulation; about 1 s keeps the flow of thought and a longer wait needs a sign that work is going on; about 10 s is the limit of attention, beyond it a percent-done indicator and a way to stop. NN/G's own note: the figures are long-standing guidance, not new research.",
     "Read from a search summary; the figures are well known and old.",
     "REQ-NFR-18 (the response classes)"),
    ("R-34", "official, from a search summary", "https://newsroom.spotify.com/2025-09-05/new-user-controls-personalize-listening/",
     "Spotify's newsroom (5 Sep 2025) lists new user controls over what shapes recommendations; the search summary says one is a Taste Profile in which a person can exclude songs so that one-off listens do not throw off their recommendations.",
     "From a search summary of the post, not the post; the wording of the control was not read.",
     "REQ-REC-17"),
    ("R-29", "official, from a search summary", "https://github.com/slskd/slskd/blob/master/docs/docker.md and https://github.com/slskd/slskd/blob/master/docs/config.md",
     "slskd (the Soulseek client that runs as a service): the only required setting is the Soulseek username and password (<code>SLSKD_SLSK_USERNAME</code>, <code>SLSKD_SLSK_PASSWORD</code>); its own web page ships with the login slskd / slskd and the guide advises changing it; it listens on 5030 (web page), 5031 (secure web page) and 50300 (the Soulseek network, default); forwarding 50300 on the router \"improves connectivity\"; the basic container setup <strong>has no shared folders</strong> (sharing is switched on by mounting a folder and naming it in <code>SLSKD_SHARED_DIR</code>); run it with a fixed user id or downloaded files belong to root.",
     "Read from a search summary of the official pages, not the pages. The summary did not say what a fresh install shares if nothing is set; the same summary says it found no built-in default share.",
     "REQ-INS-09, 10, 11"),
    ("R-30", "official, from a search summary", "https://docs.docker.com/subscription/desktop-license/ and https://docs.docker.com/desktop/setup/install/windows-install/",
     "Docker Desktop is free for personal use, education, non-commercial open source and companies with fewer than 250 employees and under 10 million US dollars a year; larger ones pay. On Windows it needs WSL 2 (version 2.1.5 or later), Windows 11 Pro, Enterprise or Education 23H2 or later in the supported list, a 64-bit processor with second-level address translation, 8 GB of memory and virtualisation switched on in the firmware; the page says Windows Home and Education editions run Linux containers only.",
     "A search summary of the official pages; whether Windows 11 Home is supported today was not settled by it. The terms change; the day of the install is the day to check.",
     "REQ-INS-05"),
    ("R-31", "forum threads, from a search summary", "https://groups.google.com/g/soulseek-discussion/c/ZecI5IY7dfM",
     "On Soulseek a closed listening port limits who can connect to you and gives fewer search results, but downloads usually still work because the client can connect out to a reachable peer; automatic forwarding (UPnP) can fail without saying so; a carrier-grade address translation (CGNAT) makes forwarding impossible; a VPN without forwarding keeps the port closed.",
     "Forum posts, mixed, some old; <strong>not</strong> a statement from the Soulseek project. It supports \"works, but worse\", not a number.",
     "REQ-INS-10"),
    ("R-32", "forum threads and project pages, from a search summary", "https://forums.plex.tv/t/exporting-music-playlists/812992 and https://github.com/evolve700/PlexPlaylistExport",
     "Plex has no built-in way to export a music playlist to a file; playlists, ratings and play counts live in the Plex database (a song is referred to by an id that changes on a new server); community tools export playlists to M3U, which carry the list of songs and nothing else (no ratings, no play counts). The music files themselves are ordinary files in a folder.",
     "Forum threads from 2020 to 2024, so newer versions may differ; a user reports re-import no longer works, unconfirmed.",
     "REQ-INS-07"),
    ("R-33", "official, from a search summary", "https://www.navidrome.org/docs/usage/admin/cli/pls/",
     "Navidrome lists, exports and imports M3U playlists with its <code>pls</code> command and imports M3U files it finds in the library while scanning, matching each entry to a library song.",
     "A search summary of the official page; how entries are matched when the folder is mounted at a different path was not read.",
     "REQ-INS-07, 08"),
]
rows = []
for sid, kind, url, says, limits, feeds in SRC:
    parts = []
    for u in url.split(" and "):
        parts.append(f'<a href="{u}">{u}</a>')
    feeds_html = ", ".join(f for f in feeds.split(", "))
    rows.append((f'<strong id="{sid}">{sid}</strong>', kind, "<br>".join(parts), says, limits, feeds_html))
b.append(h2("2. Sources, one row each", "sources"))
b.append('<div class="tablewrap">' + table(["#", "Kind", "Address (read " + READ + ")", "What it says", "How far to trust it", "Feeds"], rows) + "</div>")

b.append(h2("3. What each area takes from them", "areas"))
b.append(p("Two to four named references per area, what Encore takes, what it deliberately does not, and the requirement it changed. A reference is an example to learn from, not a promise to copy."))
areas = [
    ("LST, PLR (lists, player)", "Spotify, Apple Music, Android vitals (R-01 to R-04)",
     "A list of 1,000 songs must stay inside the frame budget (16 ms at 60 fps, 8 ms at 120 Hz) with no frame over 700 ms; measure in profile mode on a real phone, not in debug mode.",
     "Spotify and Apple publish no frame numbers: nothing is claimed about them.", "REQ-NFR-01, 13; REQ-LST-07; M-1, M-10"),
    ("JAM (listening together)", "Spotify Jam, Apple SharePlay, Jellyfin SyncPlay (R-05 to R-07, R-21)",
     "Host switch \"let others change what's playing\" (REQ-JAM-12), remove guests (13), the Jam ends when the host leaves (14), phones near each other can join without a code (a Bluetooth idea Encore keeps for the nearby speaker, REQ-GRP). The sync method: continuous clock sync, then small corrections by speed and large ones by a seek.",
     "A paid plan to host (Spotify), a subscription to hear (Apple): Encore is free for everyone (REQ-NFR-40). A new test: the Jam must work through the ways a server is exposed (Tailscale Funnel, a reverse proxy with and without WebSocket support), because that is where SyncPlay users report failures.", "REQ-JAM-12 to 15, 22 to 24; TC-JAM-27; REQ-NFR-11"),
    ("SOC, ACC (friends, profiles, privacy)", "Spotify privacy, Plex friends, Funkwhale federation, Navidrome playlists (R-08 to R-10, R-20)",
     "A request the other person accepts or declines; a Private Session that ends by itself; a switch that stops sharing; a list of blocked people. Federation by signed requests between servers with an on-off switch and an allow-list. A private playlist must never be returned to anybody else by any route, because Navidrome's own endpoint returns them and leaves hiding to the client.",
     "Email invitations (Plex): Encore's people are invited by link or code. No server-wide \"everything public\" switch.", "REQ-SOC-03, 06, 07, 11, 12, 19; REQ-SRV-05, 10; TC-SRV-05"),
    ("SOC, JAM (mute, notifications)", "WhatsApp, Discord, Home Assistant, Nextcloud, ntfy, Plex (R-08, R-12, R-13, R-18, R-19)",
     "Mute for a time or for good (WhatsApp: 8 hours, 1 week, always; Discord: five durations); the owner's own three are 5 minutes, an hour and for good. Push for a self-hosted server has three families: Google's Firebase through a relay, UnifiedPush through a second app, or the app's own connection kept open. Home Assistant offers the first by default and the third as an alternative; Nextcloud the second. Plex needs each server's owner to switch push on, which does not fit people on different servers: Encore's invitation is delivered by the invited person's own server.",
     "Nothing is copied: the way of delivery is decision A-4, with its costs.", "REQ-SOC-18, 19; REQ-JAM-22, 23; REQ-SRV-12; REQ-SET-06; A-4"),
    ("GRP (nearby speaker)", "AmpMe, Snapcast, Spotify in-person Jam (R-05, R-21, R-22), and the Nearby Connections and Auracast notes on req-grp",
     "The proven shape is a host's clock, timestamped audio and small corrections by resampling (Snapcast). The nearest phone product (AmpMe) still needs each phone's own internet to stream and has an echo problem; Encore's design sends the audio phone to phone so that only the host needs the internet. That is harder and stays unproven until M-6 to M-8 run.",
     "AmpMe's ultrasound and its 95 % claim are not relied on.", "REQ-GRP-05 to 08, 10, 11; M-6 to M-8"),
    ("DLD, IMP (downloads, import)", "Finamp, Jellyfin and Navidrome clients (R-24)",
     "Offline downloads are the first feature of a self-hosted music player; transcoded downloads to save space; covers must also be kept offline (the review's complaint).",
     "Nothing new is added; it confirms REQ-DLD-03 and REQ-NFR-15.", "REQ-DLD-03; REQ-NFR-15"),
    ("HST (installer, Host's pages)", "Jellyfin and Plex setup (R-23)",
     "The container or compose file, then a browser wizard (language, administrator, libraries). Neither publishes an install time.",
     "Encore's own target is measured, not borrowed: M-11 times a stranger-style install on a clean machine.", "REQ-HST-01, 02; M-11"),
    ("CLT (other clients, voice)", "OpenSubsonic and its clients, Android Assistant, Siri, Alexa, Android TV (R-11, R-14 to R-17)",
     "Android voice already runs through the media session; Siri needs an iOS app first; Alexa needs a public HTTPS address, request signing and account linking, and certification. A client-neutral API (Encore's own, ADR-R38) is the thing every other client needs; an OpenSubsonic-compatible door would let existing third-party players play the library, but they would have no friends or Jam.",
     "No iOS or TV build is planned: this is design for them, not building for them (D-79).", "REQ-CLT-01 to 08; A-5, A-6"),
    ("REC (suggestions and shuffle)", "Spotify's shuffle and Smart Shuffle, Navidrome's similarity agents, Plexamp's sonic features (R-25, R-26, R-27)",
     "Three modes with one button that cycles (off, shuffle, Smart Shuffle); two shuffle styles, one that remembers what was recently played; a badge on every suggestion; a switch to turn suggestions off; the music server's own similar-songs call as a source that needs no catalogue; audio analysis as a later, optional, measured step.",
     "Spotify's accounts and tiers (Encore has none), a vendor's secret ratios (the pages give none), and a first analysis that takes days (R-27) before anyone has measured it here.", "REQ-REC-01 to 26; M-13, M-15"),
    ("INS (installer, where it runs, what the person has)", "slskd, Docker Desktop, Soulseek's own port problem, a move from Plex, Navidrome's playlist import (R-29 to R-33, with R-23)",
     "slskd needs only a Soulseek login and ships with a default web login and no shared folders; the Windows route is Docker Desktop on WSL 2 with its licence and edition limits; a closed port works but worse; Plex's files are ordinary files and its playlists leave only as M3U lists; Navidrome imports M3U.",
     "Opening the router, switching sharing on without a yes, and any promise to move Plex ratings or play counts: no way out was found for them.", "REQ-INS-01 to 14; M-14"),
]
b.append('<div class="tablewrap">' + table(["Area", "References", "What Encore takes", "What it does not take", "Requirement"], areas) + "</div>")

b.append(h2("4. The speed lines, in one place", "speed"))
b.append(p("These are the only first-hand numbers found. They are limits below which an app is called bad by Google, not targets; Encore's targets (<a href=\"02-nfr.html\">02-nfr</a>) are stricter where they are written."))
b.append('<div class="tablewrap">' + table(["Measure", "Google's line", "Source", "Encore's target (all PROPOSAL until the owner agrees)"], [
    ("A frame while scrolling", "16 ms at 60 fps, 11 ms at 90, 8 ms at 120; more than 50 % slow frames in a session is \"excessive\"", "R-01, R-02", "At least 95 % of frames in budget (REQ-NFR-01): ten times stricter than Google's 50 % line"),
    ("A frozen frame", "over 700 ms; more than 0.1 % of frames is \"excessive\"", "R-01, R-02", "None over 700 ms (REQ-NFR-01); Google would allow 0.1 %"),
    ("A cold start", "5 s or more is slow; warm 2 s; hot 1 s", "R-01", "A usable Home with no network (REQ-NFR-02); the number is waiting for measurement M-2"),
    ("Crashes and \"app not responding\"", "1.09 % and 0.47 % of daily users are \"bad\"; 8 % of one phone model", "R-01, R-03", "REQ-NFR-14 (no state without a way out); no rate is promised before there is data"),
    ("Synchronised playback", "Snapcast states below 0.2 ms between computers; no phone figure exists", "R-21", "REQ-NFR-11 and REQ-JAM-15 (0.3 s one network, 0.7 s across the internet): the previous lead's numbers, kept until measured (M-5)"),
]) + "</div>")

b.append(h2("5. What changed in the baseline because of this page", "changes"))
b.append(ul([
    "<b>Speed.</b> REQ-NFR-01 and 02 now say which of their numbers are Google's lines and which are Encore's own. The scroll complaint (REQ-LST-07) has a named profiling method and a named tool (<code>perf_session.py</code>, scenario <code>scroll-playlist</code>).",
    "<b>Jam.</b> A new test, TC-JAM-27, runs the Jam through the supported ways of exposing a server (Funnel, a reverse proxy with and without WebSocket upgrade). REQ-JAM-22 and 23: an invitation reaches a person whose app is closed, and can be accepted or declined from the notification.",
    "<b>Friends.</b> REQ-SOC-18 (mute a friend for 5 minutes, an hour or for good: the owner's words) and REQ-SOC-19 (kept on the server so it holds on every client; muting is not blocking). REQ-SOC-20 (a Host can allow only chosen servers). REQ-SOC-06 gains a test that no route returns a private playlist to anyone else.",
    "<b>Delivery of notifications.</b> REQ-SRV-12 and decision A-4: the three families and their costs, with the advisor's pick.",
    "<b>Other clients and voice.</b> A new area, CLT (REQ-CLT-01 to 08), and a <b>Clients</b> row on every area page: what the server contract gives a browser, an iOS app, an Android TV app and a voice assistant (see <a href=\"09-architecture.html#clients\">09-architecture</a>).",
    "<b>New measurements.</b> M-10: run the same scroll on the same emulator in open-source players against a public demo server (<code>dumpsys gfxinfo</code>), if such a server exists and may be used; M-11: time a stranger-style install of Encore and of Jellyfin on a clean machine.",
    "<b>Suggestions and shuffle (D-80).</b> A new area, REC (REQ-REC-01 to 26): the carried design of <code>docs/20</code> plus the gaps found (suggestions with the catalogue off, what a suggestion is when nothing can play it, the exact modes of shuffle, search and suggestions on the server); measurements M-13 and M-15.",
    "<b>Installing (D-80).</b> A new area, INS (REQ-INS-01 to 14): one decision tree, where Encore runs (Linux, a virtual machine, a Windows laptop, a Raspberry Pi), what the person already has (a music folder, a Navidrome, Plex), which sources (YouTube, Soulseek through slskd that the installer sets up after a plain yes, lossless first with its cost shown), the same default on the button and the command for every branch; measurement M-14.",
    "<b>How long and where (D-80).</b> REQ-NFR-18 (four response classes: instant, on the phone, asks the server, a long job) and REQ-NFR-19 (eleven zones and the touch size): every control table names a zone and a class, and the lint enforces it as a ratchet.",
]))

b.append(h2("6. Not read, and not known", "unread"))
b.append(ul([
    "<b>Spotify and Apple speed.</b> No frame, start-up or latency figure was found for either. Nothing is claimed.",
    "<b>Plex's support pages</b> (push categories, sharing) returned an error when fetched: they are known only from search summaries (R-08).",
    "<b>Jellyfin's official SyncPlay page</b> returned \"not found\" at the address tried; SyncPlay is described from a third party's reference and forum posts (R-07).",
    "<b>Siri entitlements, Alexa Music Skill rules and Android Assistant extras keys</b> were not read; the CLT cards say so.",
    "<b>Competitor install times</b> and <b>competitor scroll numbers</b> do not exist in anything read; M-10 and M-11 would create them.",
    "<b>Whether a public demo server of an open-source player may be used for M-10</b> was not checked and must be before any run.",
    "<b>Spotify's Smart Shuffle ratio</b> and what a listener can do with a recommended song are not on the pages read (R-25); the engineering post on the freshness score was not read.",
    "<b>slskd, Docker Desktop, Soulseek ports, Plex and Navidrome playlist moves</b> (R-29 to R-33) are known from search summaries of the official pages, not the pages; <b>how a Soulseek account is made</b>, <b>what other Soulseek users do to a person who shares nothing</b> and <b>whether Windows 11 Home runs Docker Desktop today</b> were not settled and the INS cards say UNKNOWN.",
]))
b.append(p("The earlier measurements and surveys are in <a href=\"../09-research-and-measurements.md\">docs/09</a>; the nearby-speaker feasibility notes are on <a href=\"req-grp.html\">req-grp</a>."))

page("08-research.html", "research", "Research", "What the competition and the platforms do",
     "Speed, quality, friends, Jam, notifications, other clients and voice: what others do, with the address of every claim.",
     "<strong>DRAFT 0.1 · read " + READ + ".</strong> Every row is one source. A vendor's claim is called a claim; what could not be read is listed in section 6.",
     "".join(b))
print("research written:", len(SRC), "sources")
