# 20 — Recommendations: a profile per person (design for P4-01)

> **In short.** How a profile per person makes Home suggestions: the signals and their weights, where candidates come from, the rows and their ranking, the cost, the privacy and how to know it is good. **Built in this server: song radio (section 7) and the "Made for you" shelves (section 8).** Smart Shuffle in the app and its screens are not built.

Owner: "each one has his own … recommendation system profile tailored to him". Constraints: runs on a Raspberry Pi class machine, no
machine-learning service, no listening data leaves the server, works for a person with 5 plays and for one with 50,000, and every
suggestion is playable (owned or from YouTube).

## 1. What the profile is made of (all per person, from `play_event`, `library_item`, feedback)

| Signal | Weight | Notes |
|--------|--------|-------|
| Played ≥ 70 % of a song | +1 | the main signal |
| Played < 30 s then skipped | −1 | only when the person chose the song or it came from a suggestion |
| Liked / saved album / followed artist | +3 / +2 / +4 | |
| Added to a playlist | +2 | |
| "Not for me" (song / artist) | −10 / hide artist | never shown again unless undone |
| Imported playlists and the first-run artist picks (A5) | +2 per artist | cold start |
Two time scales: **recent taste** (half-life 30 days) and **long-term taste** (half-life 1 year). The profile = artist affinities,
tag/genre affinities (Deezer genres, MusicBrainz tags), and how adventurous the person is (share of plays on new artists).

## 2. Where candidates come from (cheap, public, cached)

1. **Related artists** of the person's top artists: Deezer `/artist/{id}/related` (no key), ListenBrainz similar-artists data
   (public); cached 30 days on the server, shared by everyone.
2. **Top songs** of those artists (Deezer `/artist/{id}/top`).
3. **New releases** of followed and top artists (Deezer `/artist/{id}/albums`, newest first), checked daily.
4. **The person's own past** ("Rediscover": loved long ago, not played for 3+ months; "Deeper cuts": album tracks they never played
   from albums they love).
5. **Country charts** (Deezer `/chart` for the server's country) only for cold start.
Never "what other people on this server play": it would leak friends' listening (`21`).

## 3. Ranking and the rows

`score = affinity(artist or tags) × freshness × (novelty fit to the person) − recently-played penalty − skip history`, then diversity
(≤ 2 songs per artist per row, no song in two rows), then **playability** (owned/kept first; catalogue songs must resolve).

| Row | Content | Refresh |
|-----|---------|---------|
| Made for you (2–6 mixes) | clusters of the person's taste (artists that are often played together), 30 songs each, ~40 % new to them | nightly |
| Because you play *X* | for the top 3 recent artists, related artists' best songs | nightly |
| New from artists you love | releases from the last 4 weeks, unseen first; one entry in the in-app bell per release, and no phone notification unless the person switches one on (`11` ADR-R44) | daily |
| Rediscover / Deeper cuts | from the person's own past | weekly |
| Radio (from any song/artist) | seed's artist + related artists' top songs + matching songs from the library | on demand, ≤ 2 s |
| Smart shuffle | while shuffling a playlist, about 1 in 5 songs is a suggestion, marked, one tap to keep or skip | live |
Every item carries its reason ("Because you play Opeth").

## 4. Cost and schedule

Nightly per person + incrementally after 20 new plays; CPU ≤ 2 s per person on a Pi 4 for a 10,000-play history (measure in P4-01);
external calls only for artists not in the cache (≤ 100 per person per night); the app caches rows for offline.

## 5. Privacy

The profile is the person's alone; the Host sees only on/off and counts; friends see nothing unless the person shares activity.
Honest limit: asking Deezer for an artist's related artists tells Deezer that *someone at this server's address* is interested in
that artist (not who); caching shared by the whole server blurs it further. Written in the privacy text.

## 6. How we know it is good

* Offline: on real histories (the owner's and test people's), recommend from history up to day *d* and measure how many of the songs
  played in the following week were in the rows (hit rate), against a baseline of "related artists only".
* Online: per row, share of shown items played ≥ 30 s and saved.
* The owner's verdict after a week of his own listening (P4 exit criterion).

## 7. Song radio: what is built, and the source chosen

"Start radio" in a song's menu (`GET recs/radio`, `17`; `recs.py`). **The source is the catalogue's own artist radio** (Deezer `/artist/{id}/radio`, the ready-made engine of P4-20 for this one feature): one request gives a mix of the artist and artists like it, where the plan of section 2 (related artists, then each one's top songs) costs a request per artist. Later pages take the radio of each related artist. The server adds songs it already has by the artists of a page (every third place), keeps at most three songs of an artist and none twice in a row, and leaves out what it knows it cannot get. Nothing about the person leaves the server: only an artist's name or a catalogue id is asked.

**It uses nothing of the listening profile** (sections 1 to 3), except that it leaves out what the person said no to or blocks.

Not done: a radio does not go on by itself after the app is restarted or the music moves to another device (the songs already queued still play); none in a Jam.

## 8. "Made for you": what is built, and where it differs from sections 1 to 6

The contract is `17` "Made for you"; the code is `taste.py`, `shelves.py`, `rec_worker.py` and `rec_feedback.py`, ported from the earlier service (`server/legacy/encore-recs`). **The source is Deezer only**, through the server's one gate (artist radio, best songs, releases): no new outside service. Without the catalogue the shelves come from the library alone.

| Sections 1 to 6 | Built |
|---|---|
| Weights | As section 1, with these readings: a short play counts against an artist only when it was offered (context `recs:` or `radio:`); a saved release counts once; a playlist counts once for each artist in it; a follow counts when the artist photos have a name for the followed artist; "Not for me" on a song takes the song away and is no weight against its artist |
| Two time scales | Both are computed; an artist's score is their sum |
| Genres, adventurousness, first-run picks | Genre affinities as a ranking signal, adventurousness and first-run picks are not built. Mood playlists (`moods` on Home) read the genre tag already stored on a file, and the catalogue album `genre_id` from the releases listing the pass already asks; a song with no clear genre is left out |
| Candidates | Related artists come from the radio of each favourite artist, not `/related`; no country charts (a person with nothing yet is offered songs of the server's own folder) |
| Rows | As section 3, plus mood playlists named Calm, Energetic, Sad and Focus; all are remade together (20 hours, or 20 new plays). No bell entry for a new release |
| "Not in your library yet" | Not built: with YouTube off a song the server does not have is not shown |
| How we know it is good (6) | Not measured |

## 9. Artists reported as AI

The research is the AI music study of 26 December 2026; what is built is the first, small slice of it (`17` "Reported as AI"; `ai_artists.py`).

**What is shipped.** `server/encore_server/encore_server/data/ai_artists.json`: for each artist the catalogue (Deezer) artist number, one link that shows it, and the date it was checked. No names. It travels with the server, so no home asks anybody which artists are AI.

**What it takes to be on it** (every rule must hold):

1. The artist is on [Soul Over AI](https://github.com/xoundbyte/soul-over-ai) (CC BY 4.0), has releases listed for Apple Music there, and is not marked as using AI for only part of their work.
2. **The right artist:** exactly one Deezer page of that name has most of its releases (at least two, and three in five) among the ones Apple lists for them.
3. **Two signals:** a plain song upload (not a music video) from the artist's own listed YouTube channel, of one of those releases, carries YouTube's own "Made with AI" label. The label alone never marks anybody, and neither does the list alone, also where the list says the artist said so themselves (stricter than the study).
4. **Brakes:** an artist with 10,000 or more Deezer fans, one Deezer gives a full radio, one whose Deezer page holds a release from before 2024, or one whose page number is much older than its releases (an older act's page can get new songs under its name, also after its own were taken down) is held back. Deezer gives numbers in order: pages below 270,000,000 were mostly releasing before 2024, so none of them is on the list without a person looking.

The rules miss many AI artists, on purpose: the cheaper mistake. **A missing label does not mean that people made the music.** YouTube is asked from the machine that prepares the file, at most ten look-ups in a run, spaced; no server does it. A wrong entry is taken off the file, and until then "not AI" (the person's or the owner's) takes the label away.

**Not built:** a scheduled job or a download of the list (it changes with a server update), YouTube's label for songs as they are played, other lists, and any listening to the sound.

