# N-56: playlists that people on one server can both edit

*Status: proposed 5 December 2026 from the owner's question; not built. Size M.*

## 1. What was asked

D-68 (3 December): a friend asks for Jam and for playlists both can edit. The owner, 5 December: "how about shared playlists, where is
that going ?"

## 2. Where it stood

Only inside `P4-10`, with members on this or other servers, behind friends on other servers (`P4-09`). People who have an account on the
same server need none of that. Today a playlist belongs to one person, and another person's id is answered as not found (`../34` CF-39).
The server's table already has a `collaborative` column (`migrations/0001_initial.sql`) and the phone reads it; nothing sets it and there
are no members.

## 3. Requirements (D-75)

Spotify's side: [its support page on collaborative playlists](https://support.spotify.com/us/article/collaborative-playlists/), read
5 December 2026. "Today" for every row: not there (section 2).

| # | Must | From | Already there, to be used | Proof |
|---|------|------|---------------------------|-------|
| S1 | Whoever made a playlist can let other people of the server add songs to it, remove them and change the order | D-68; Spotify's page | the playlist page and its edit operations | Two accounts, two phones: each adds, removes and reorders; both see it |
| S2 | "Invite collaborators" in the playlist's three dots gives a link that works for 7 days | Spotify's page | the way invitations to a server already travel as links | The link opens on the other phone and the playlist is in their library; after 7 days, or withdrawn, it is refused in words |
| S3 | The maker can remove a person, and a person can leave. Only the maker renames or deletes it | removing: Spotify's page; leaving and who may rename or delete: our proposal | the same page | Server tests; a removed person's phone loses it and is told |
| S4 | Each song shows who added it | our proposal, as in a Jam (P4-02 R7) | the song row | Widget test |
| S5 | A change made without a connection is kept when it returns; both people's additions stay | `../34` CF-13, built for one person's two devices | the outbox | The sync tests extended to two people; each new conflict gets its row in `../34` |
| S6 | Only that playlist is shared: not the library, likes or other playlists | `../21` | | A member's requests for anything else of the maker's are refused |

Not taken now: reactions on songs in a shared playlist
([Spotify added them in June 2026](https://www.androidauthority.com/spotify-track-reactions-collaborative-playlists-3677785/)).

## 4. Where it sits

In Now, right after `P0-09`, at the head of the block for a friend that the owner moved up on 3 December (D-68): behind the Jam and
behind the work he moved up on 4 December (placed by the advisor, 5 December, D-59). `P4-10` keeps members on other servers and builds on
this.
