# Between servers: what homes could do together, what breaks first, and the smallest honest slice

**What this is.** Research and design only (coding freeze, D-77): nothing here is built and nothing here is scope. The brief, from the owner: *"also having the server communicate with other servers for cross server jam and idk what else"*.

Read for this report: `docs/13-devices-jam-and-friends-across-servers.md`, `docs/11-decision-log.md` (ADR-R16, R17, R18, R25, R28, the server-identity ADR), `docs/10-decisions-needed.md` (D-13, D-15, D-16, D-69, D-78), `docs/03a-user-stories.md` (US-72 to US-74), `docs/08-roadmap.md` (P4-07 to P4-10, P4-19), `docs/requirements/req-jam.html`, `docs/requirements/req-soc.html`, `docs/requirements/02-nfr.html` (REQ-NFR-11), `PRIVACY.md`, `docs/21-security-privacy-and-roles.md`, `docs/17-api-and-sync-contract.md`, `docs/04-architecture.md`, `docs/tasks/P4-full-feature-set.md`. Outside pages I opened on 22 Dec 2026 are named in §6. Every claim I could not check is marked **remembered, not checked**.

## The summary in one screen

* **The direction is right.** One account per person, and each home server acting for its people (ADR-R17, `docs/11:123-129`), is the only shape that keeps the app thin and needs no central service. Keep it.
* **`docs/13` is a product sketch, not a protocol.** The dangerous parts are open blockers in the P4-09 review (`docs/tasks/P4-full-feature-set.md:548-563`) or not written down at all: what a peer may fetch, how a key survives a reinstall, what a grant may move, how two versions agree.
* **Real homes fail on plumbing before features**: no public address, one side only inside a tailnet, a sleeping PC, two server versions, clocks. The design names some of these and has a rule for almost none.
* **A friend's server is a whole trust boundary, not a person.** One hostile or hacked server can reach into the home network (server-side request forgery), fill the disk, impersonate the friend, and keep what it saw. `docs/13` says too little about each.
* **Audio between homes is where bandwidth, YouTube pacing and legal exposure all stack.** It should be the last thing built, not the thing the Jam needs first.
* **Recommended first slice:** friend link and profile, text and pictures only, no audio; then Jam control with each home playing its own copy; then one capped audio grant. Say **NO** to library browsing, file copying by default, backups, fetch offload and any directory.
* **Seven questions are open** (§7); the most important is what a Jam may do with a friend's upload and with a child's account.

## 1. What is already decided and planned

| Topic | Where | What it says |
|---|---|---|
| One account per person; the app talks only to its own server; home servers relay | `docs/11:123-129` (ADR-R17), `docs/13:70-86`, US-74 (`docs/03a:177`) | The app never gets a second account or another server's address; the other server never sees the phone |
| Federation is opt-in at three levels | `docs/11:115-121` (ADR-R16), `docs/13:100-110`, `docs/10:28` (D-13), `docs/10:95` (D-69) | Host switch (off by default since D-69), each person, each relationship; no directory, no search |
| Setup order and public address | `docs/11:131-133` (ADR-R18), `docs/13:120` | Away-from-home page before the friends page; **both servers need a public address** (Funnel or Caddy) |
| Away from home uses the machine's own Tailscale | `docs/11:206-213` (ADR-R25) | `encore funnel on` picks the next free public https port |
| Invitation links carry a reachable address | `docs/11:231-235` (ADR-R28) | https counts as reachable; a home or Tailscale address does not |
| Server identity is an Ed25519 key | `docs/11:497-499` (D1), `docs/13:117-118` | `serverId` is a hash of the key; the same key is the federation key, not a second one; keys pinned on first contact |
| What may cross | `docs/13:122-124`, `PRIVACY.md:43-45` | Display names, avatars, chosen activity, Jam state and descriptors, Jam audio, an explicit share; "never a library, a history, a profile or a playlist by itself" |
| Jam model | `docs/13:126-163`, REQ-JAM-15 (`req-jam.html:321`), REQ-JAM-18 (`req-jam.html:348`), REQ-JAM-24 (`req-jam.html:487`) | Host server keeps state and clock; guest server relays; portable descriptor; each phone asks its own server; ±1.5 s version rule |
| Friends and profiles in the baseline | REQ-SOC-03 (`req-soc.html:289`), REQ-SOC-07 (`321`), REQ-SOC-12 (`365`), REQ-SOC-20 (`438`) | Codes only, no name search; three levels of consent; an optional Host allow-list |
| Routes and vocabulary | `docs/17:70` (federation routes), `docs/17:27` (`federation_disabled`, `peer_unreachable`), `docs/21:37` | Server-to-server routes are public-address only |
| The plan | `docs/08:77-80` (P4-19, P4-09, P4-08, P4-10), `docs/08:181` (P4-07) | Security review first, then friends, then relay, then cross-server Jam |

**Not decided:** whether a person with no server joins a Jam (D-15, `docs/10:29`); whether a peer may keep copies (D-16, off, `docs/10:30`); and everything in the next two sections.

**Two contradictions to fix while the pages are still drafts:**
1. `docs/13:113` says the friend code holds `person@server address` and a one-time code; the P4-09 review requires the code to carry the server id so a first-contact attacker cannot choose the key (`docs/tasks/P4-full-feature-set.md:555`). One of the two is wrong.
2. `docs/13:124` says a profile never crosses by itself; D-78 and REQ-SOC-07 (`req-soc.html:321`) now let profile content set to *Friends* cross. The requirement page says it amends `docs/13`; `docs/13` has not been amended.

## 2. What would actually fail for real households

**No public address, or carrier NAT.** Most homes cannot accept an inbound connection: the line is behind carrier-grade NAT, the router will not forward a port, or the ISP blocks it. ADR-R16 accepts this ("needs public addresses on both sides", `docs/11:121`), and `docs/04:168` notes Funnel works behind CGNAT. But then the promise "add a friend with a code" quietly depends on a Tailscale account, a tailnet admin, and a Funnel that is **in beta**, only listens on ports 443, 8443 and 10000, only uses `*.ts.net` names, and is subject to "non-configurable bandwidth limits" (Tailscale's Funnel page, checked 22 Dec 2026). That is fine as the guided option; it is not fine as an unstated prerequisite of a core feature.

**One side only on Tailscale.** If both homes are in the same tailnet, the tailnet address works. If only one is, the other cannot reach it: a `serve` address is tailnet-only, and the Design says nothing about this state. A tailnet can also be shared with other people, which is why `docs/21:43` refuses to call Tailscale's range "home". The friend flow must say, in words, which of the two addresses the other side can actually open, and refuse before sending a request into nothing.

**Address changes.** Funnel picks "the next free public https port" (`docs/11:211`). A port change, a new tailnet name, or a dynamic IPv4 breaks every stored friendship address. D3 (`docs/11:499`) gives phones a way to learn a server's new addresses; nothing gives a *peer server* that way. Re-sharing a code after every router reboot is not a product.

**Sleeping PCs.** A household server is a desktop or a laptop that sleeps, and a phone's server-side work dies with it. `docs/13:171` (H3) covers only the *guest's* server being offline. There is no rule for the host's server sleeping mid-Jam, for a friend request waiting days, or for a Jam invitation to a server that is off; the live channel reconnects with a jittered pause (`docs/11:225-227`), which is not a queue. "Ends for everybody" is the only honest default, and it should be written.

**Different server versions.** The discovery answer carries `apiVersion` (`docs/11:121`), and the review asks for "versions listed in the discovery answer" (`docs/tasks/P4-full-feature-set.md:558`). Nothing says what v1 does when talking to v2: no minimum version, no deprecation window, no "this feature is not on your friend's server" sentence, no rule for unknown commands in a Jam (ignore or refuse?). Compare Matrix, which publishes a version endpoint and keeps old signing keys (§6).

**A song not on the other server: who fetches it, who pays.**
* The design (`docs/13:141-151`): each phone asks only its own server. That server plays its own file, else streams the same YouTube video id, else fetches from the peer for this Jam under a grant and keeps it in a temporary cache.
* Hooks that are real: the home that owns the file **uploads** it; the other home **downloads** it; the requesting home also pays its own YouTube downloads; each home uses its own YouTube allowance (`docs/13:151`).
* What is missing: a byte budget is only a proposal (`docs/tasks/P4-full-feature-set.md:556`), the cache has no cap (`:559`), and nobody has said what happens when the source home is resting after a YouTube refusal (`docs/04:151-152`) while the Jam needs the song now. The descriptor's `ytmVideoId` also tells the peer exactly what the adder has, which is a privacy leak as much as a convenience.
* Arithmetic, not measurement: a 4-minute song at 96-128 kbps is 2.9-3.8 MB per listener. A 1 Mbit/s upload carries about 8 such streams at 128 kbps in theory, a 0.5 Mbit/s line (the documented minimum, `docs/04:167`) about 4, and real Wi-Fi and TCP overhead take some. A guest's server fetching from the host is one more listener on that line.
* YouTube pacing: background look-ups are spaced 3-8 s, 4 by default, with a planned cap of 120 an hour (`docs/04:147-148`). A Jam full of songs nobody has will wait minutes, and the person sees a spinner, not the reason.

**Clocks.** Phones measure their offset to their own server; servers measure theirs to the host server (`docs/13:137-139`, H7 at `:175`). If the host server's clock is wrong (a VM without NTP, a stepped clock), every phone inherits the error. No rule bounds server clock skew, and signed requests need one (a date window is proposed, `docs/tasks/P4-full-feature-set.md:558`, not written).

**Audio sync across the internet, with numbers.**

| Number | Value | Where it comes from |
|---|---|---|
| A press reaches another device | ≤ 0.3 s on one network, ≤ 0.7 s between two internet connections | REQ-NFR-11; targets of the previous lead, kept until measured |
| Measured press | 13 to 91 ms between two emulators on one network | REQ-NFR-11; never measured over the internet |
| A song sounds together on every phone | within 3 s cold, within 1 s warm | REQ-JAM-15; measured 3.9 s (misses) and 1.5 s (misses) on the old emulator, never over the internet |
| Output latency of the phone itself | 45 ms (low-latency Android), 20 ms round trip (pro audio); Bluetooth earbuds add about 100-250 ms | Third-party measurements cited in `docs/requirements/02-nfr.html` |
| Best published computer-to-computer sync | below 0.2 ms | Snapcast's own claim, same page; a project claim, not a test |
| A musical offset people hear | about 20-30 ms as a flam (tight ensemble is 10-20 ms) | **Remembered, not checked** |
| Typical internet round trip | 20-60 ms in one country, 100-250 ms across the world, 40-120 ms on mobile | **Remembered, not checked** |
| Jitter buffer | 100-500 ms typical | **Remembered, not checked** |
| Clock drift of a phone crystal | 20-50 ppm, so 1.7-4.3 s a day | **Remembered, not checked** |
| Opus stream at 96-128 kbps | 2.9-3.8 MB per 4-minute song per listener | Arithmetic |
| 500-song Jam cache at 128 kbps | about 1.9 GB | Arithmetic on REQ-JAM-20's limit (500 songs) |

What the table says: the errors add (phone→server offset, server→server offset, each device's output latency, the jitter buffer). The design measures offsets but does not correct per-device output latency, and cannot: earbuds alone are 100-250 ms. Sample-accurate is impossible; what is possible is a shared **start time** with a lead of a second or two, everyone starting the same song at the same wall-clock instant, and a visible "in step / out of step" per person. The 3 s and 1 s targets are plausible only that way, and only after a real internet measurement, which does not exist yet.

## 3. Security and privacy: a hostile or hacked friend server

A friendship is held by two servers, so the peer is a whole program, not a person. If it is hostile, or hacked by someone else, here is what it can try.

| Attack | What the design says | What is missing |
|---|---|---|
| **Request forgery into the home network** (make my server fetch a router's page, a NAS, a cloud metadata address) | Only the friend code is named, as a blocker (`docs/tasks/P4-full-feature-set.md:554`): https host name only, no redirects, every resolved address public | Every other peer-supplied URL is the same hole: avatar, cover, `origin.server` in a descriptor, the server named in a shared link. All of them need one egress gate, and `docs/13` mentions none |
| **Impersonation / key substitution** | Keys pinned on first contact (`docs/13:118`); a changed key is a different server, re-friend (`docs/tasks/P4-full-feature-set.md:555`) | First contact is trusted on first use; no key rotation or revocation; no fingerprint a person can compare; the UI shows a display name, not a key. A hostile server can call itself by a friend's name |
| **Flooding / disk and CPU exhaustion** | "Rate limits per remote server" (`docs/13:119-120`) | No numbers anywhere, no global cap, no per-friend cap. A Jam holds 500 songs and 32 people (REQ-JAM-20); each entry can force a YouTube look-up, a transcode and a cache write, and the cache is uncapped (about 1.9 GB per Jam by arithmetic). A hacked peer can also flood events over the relay |
| **Leaking listening history** | Never a history, a library or a profile by itself (`docs/13:124`); logs on our server hold no title tied to a person (`docs/21:29`) | What crosses is still revealing: what I play now, what I add to a Jam and when, the video id in every descriptor, my server's public address, my online hours. The other Home's logs, database and backups are outside my control; there is no retention period, no deletion request, and removing a friend deletes grants (`docs/21:118`), not what was logged |
| **Children** | Explicit songs is a per-person switch the owner can lock (`docs/21:109`) | It is stored and **not enforced** (audit B-6), no rule exists between servers, and there is no age model at all. A child's name and picture can reach an adult's server; a Jam code is the only permission needed |
| **Replay and request smuggling** | Signed requests; date and nonce proposed (`docs/tasks/P4-full-feature-set.md:558`) | No freshness window, no body-size limit, no rule for proxies, no anti-replay storage stated in `docs/13` |
| **Malicious content** | Pinned keys, scoped grants | Avatar and cover decoding (decompression bombs), huge JSON, unicode look-alike names, path shapes in refs: none named |
| **The Jam-only guest seat** (D-15) | A seat on the host's server, no account, gone when the Jam ends (`docs/13:133-135`; `docs/10:29`) | A stranger's phone then talks to the host's server; P4-25 has "its own threat model" (`docs/tasks/P4-full-feature-set.md:698`) and it is not written yet |

Two structural points. First, **every "resolve it on the receiver's server" feature is an SSRF surface**, so the egress gate must be one shared component with a test per caller, not a rule in the friend-code handler. Second, **the design never says what the other Host can keep.** `docs/21` is about our Host; a peer's Host is a different person with root on their machine, and the report should say so to the person: "your friend's server can keep what you share with them".

## 4. Legal exposure (I am not a lawyer)

Plainly: **I am not a lawyer, and this is not legal advice.**

* **Copyright.** Sending audio from one household to another is not obviously private use. It can look like a public performance or a distribution of someone else's recording, and the files often come from YouTube, whose terms do not allow downloading, let alone re-streaming (**remembered, not checked** for the exact clause; the project already fetches from YouTube, which is the Host's own exposure). A transcode to Opus creates no new licence.
* **Why the design's mitigations are not a defence.** H9 (`docs/13:177`) says: only songs in a live Jam, only invited people, transcoded, never stored by the guest, and a Host switch. Those reduce duration and audience; they do not create a licence, and "never stored" is already untrue for the temporary Jam cache (`docs/13:147`).
* **Who is exposed.** The Host who runs the server, not the project: there is no central service (`PRIVACY.md:3`). The software's authors can still be criticised for shipping it; the Host is the one serving files.
* **Personal data.** Profiles, pictures, listening activity and invitations cross between households. Each Host is the controller of their own server; there is no joint arrangement, no deletion across peers, no record of consent beyond a friend link. Children's data makes this sharper (§3).
* **What the project can do without a lawyer:** make every cross-server feature off by default, never copy files unless the sender says so (D-16 already), write down what crosses and for how long, keep no more logs than needed, and get a real opinion before cross-server audio is released, not after.

## 5. "What else" servers could do together, ranked

Worth is for an ordinary person: 5 = would use weekly, 1 = nice idea. Cost is engineering size; risk is privacy, security and legal together.

| What | Worth | Cost | Risk | Verdict |
|---|---|---|---|---|
| Friend link, profile name and picture, "listening now" if shared | 5 | M | Medium (privacy) | **Yes, first** |
| Send a song or playlist as a link, played from the receiver's own sources | 4 | S-M | Low (no audio crosses) | **Yes, second** |
| Jam control across servers, each home playing its own copy | 4 | M-L | Medium | **Yes, third** |
| Compare taste or a year in music, from aggregates only | 3 | M | Medium | Later |
| Collaborative playlists across servers | 3 | M | Low-medium | Later, after the two above |
| Cross-server Jam audio grants (the file moves) | 5 | L | High (bandwidth, legal) | **Last, one capped grant** |
| Jam-only guest seat for someone with no server | 3 | M | High (a stranger's phone) | Owner's call (D-15) |
| A listening room where one home streams to many | 3 | M | High (upload, legal) | **No for now** |
| Browse a friend's library | 2 | L | High (privacy) | **No**; the design already forbids it |
| Keep copies of a friend's files | 3 | M | High (legal) | **No by default** (D-16) |
| Use a friend's server as backup or as a YouTube fetcher | 1 | S | High (their IP, their disk) | **No** |
| A global directory or search across servers | 2 | L | High | **No**; the design already rejects it |
| Cross-server administration | 1 | M | High | **No**; only the Host of a server manages it |

The pattern: metadata features are cheap and useful; the value collapses exactly when audio moves, and that is where the risk is.

## 6. How comparable projects do federation

Checked on 22 Dec 2026 unless marked otherwise.

* **Funkwhale** ([federation docs](https://docs.funkwhale.audio/developer/federation/index.html)): ActivityPub as the protocol, with HTTP signatures, WebFinger and ActivityStreams. A person follows another actor or a **library**; a public library is fetched freely, a restricted one only by a signed request from an actor whose Follow was approved. Audio is fetched over the network as a file, with access checks on each request. It is a mirror-and-fetch model, not a relay. Does it do real-time listening together? **Remembered, not checked**: no.
* **Jellyfin** ([networking](https://jellyfin.org/docs/general/post-install/networking/)): no federation at all. One server; auto-discovery only on the local subnet; remote access is a port forward, a reverse proxy or a VPN, done by the admin. Encore is in this family plus the friends layer.
* **Plex** ([remote access](https://support.plex.tv/articles/200289506-remote-access/)): a central account at plex.tv is required for remote access; the router is configured by UPnP or NAT-PMP, or a port is forwarded by hand. The relay fallback is **remembered, not checked** here (the repository cites Plex's pages in `docs/11:480`). The account does what Encore's key does.
* **Matrix** ([server-server API](https://spec.matrix.org/latest/server-server-api/)): homeservers are found by name through `.well-known/matrix/server` or SRV records; TLS is CA-signed; each server publishes Ed25519 keys with versions and keeps old keys, and other servers can notarise them; requests are signed; room state is replicated in full to every server in the room; ACLs and rate limits exist. Its security page already admits that a new owner of a domain can masquerade as the old one.

The lesson for Encore: everyone who works for ordinary people chooses one of **an account directory** (Plex), **manual addressing** (Jellyfin), or **a heavy replicated protocol** (Matrix, Funkwhale). Encore's relay is closest to email - a simple envelope between servers - but email has DNS as a global directory and decades of abuse handling. Encore has neither, which is why the identity key, the egress gate and the limits matter more here than the features.

## 7. Recommended smallest first slice, and questions for the owner

**Slice 1 - a friend, text only (no Jam, no audio).** A one-time QR/link that carries an https host name, the server id and the code; the receiving server fetches only the peer's `.well-known`, never a URL from the payload; signed requests; a friend list with name and picture; removal that stops everything. Acceptance: two test servers become friends in ≤ 30 s; a wrong signature, a replayed request, a redirect, an address literal and a changed key are each refused with a sentence. This is P4-09's proposed first slices (`docs/tasks/P4-full-feature-set.md:563`) with the SSRF gate and the version answer as part of it.

**Slice 2 - Jam control, no audio.** Join by code, see the queue, add, remove, skip, pause; the host server keeps the clock; each phone plays from its own server only; a guest with no copy hears nothing and is told why. Acceptance: measured press latency p50/p95 over two real internet connections; two-server clock offset error measured and reported.

**Slice 3 - one audio grant.** One song, one peer, one Jam, a byte budget, minutes of life, revocation checked mid-stream, Opus, a capped cache. Acceptance: two real households on real lines, with upload use shown, and the cache deleted when the Jam ends.

**Do not build yet:** shares of playlists or files, the guest seat, any multi-peer Jam, anything that fetches a peer URL outside the one egress gate.

**Open questions, each with a recommended answer** (the advisor decides them at review unless the owner does, D-59 and D-88):

| Question | Why it matters | What I would answer |
|---|---|---|
| When a friend's song is not on your server, may a Jam use their home's upload to get it? | It is the friend's line and money, not just yours | Ask per Jam, show it, and cap it |
| What should happen when the Jam host's server sleeps or loses power? | It is the normal case at home | End the Jam for everybody with one sentence; keep the queue so it can be restarted |
| May a child account use cross-server friends or Jam at all? | Explicit songs is not enforced today, and the peer Host is a stranger | Off for minors until an age rule and enforcement exist |
| Is one Host switch enough (friends and cross-server Jam together), or two? | D-69 reads as one switch; H9 assumes the Host can disable Jams alone | Two switches: friends, and Jam |
| Do you still want the Jam-only guest seat (D-15) in the first version? | It lets a stranger's phone onto the Host's server | Later, with its own threat model |
| When two people on one server befriend the same remote person, is that one link or two? | It decides what removing a friend stops | One per person, not per server |
| Should the other server's name and a key-derived mark always show beside a friend's name? | Display names are easy to copy | Yes |
