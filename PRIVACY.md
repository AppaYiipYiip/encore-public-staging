# Privacy

Encore has no central service run by this project. Your music, playlists, likes and listening history are stored on **your own server**
(the "Host" is whoever runs it). The app is built to talk to your own server; two small features are still asked from the phone directly
(see below), and that is listed here instead of hidden.

The tables below are written from Encore's own server and app code (`git grep` for the hosts finds every place); if a change adds an outside host, this page must name it. Programs that run beside Encore behave on their own and are listed in the section after the tables.

## What leaves your server

Only when the matching feature is in use. Nothing here carries an account, a name or a listening history.

| Outside service | Called by | What is sent | When | Can the Host switch it off? |
|-----------------|-----------|--------------|------|-----------------------------|
| YouTube and YouTube Music (`music.youtube.com`, `www.youtube.com` and Google's video hosts) | the server | the song title and artist name, to find a song you do not have; then the audio is fetched from **the Host's internet address** (YouTube sees the Host's address, never a member's) | when someone plays or saves a song the server does not have | yes: `ENCORE_YOUTUBE=0` (default: on) |
| Spotify (`open.spotify.com`) and YouTube playlists | the server | the public playlist link you paste, to read its public page | only when someone imports a playlist | not needed unless used |
| Deezer (`api.deezer.com`), the server's **cover finder** | the server | the first artist and the title of songs that have no picture yet and a known length, up to 300 per pass, once per album, retried after a week; a song that already holds a catalogue number is asked by that number first (once per song), and only when that finds no picture the way it was before (by the first artist and the title). This includes songs from the Host's own collection | in the background, after the library changes | no: the catalogue is always on |
| Deezer (`api.deezer.com`), the server's **album pass** (which album a song is on; built in N-34 slice 2) | the server | the first artist and the title of songs that have no album, then the catalogue's own numbers of the albums its answer names (to read each album and its songs): up to 200 songs per pass, a song the catalogue could not place at most once a week, a song that was placed never again. This includes songs from the Host's own collection, and nothing about a person. Asked from **the Host's internet address**, never the phone's | in the background, once an hour | yes: `ENCORE_ALBUM_PASS=0` stops this pass and the keeper's album question and nothing else (the pictures and the catalogue's pages go on); the catalogue itself is always on (default: this pass on) |
| Deezer (`api.deezer.com`), the server's **keeper**, when it saves a song that has no album (which album the song is on; built in N-34 slice 3) | the server | the first artist and the title of the song being saved, then the catalogue's own numbers of the albums its answer names (to read each album and its songs): once for each song the server saves that has no album, never for a song that already has one or that the catalogue has already answered for in the last week, never for a channel's name. Songs saved from the Host's own collection are not saved again, so they are not asked here. Nothing about a person. Asked from **the Host's internet address**, never the phone's | in the background, only when a song is saved; a catalogue that cannot be reached is skipped at once; a slow one can hold a save for about 10 seconds plus one request's own timeout (8 seconds), after which the song is saved without an album | yes: `ENCORE_ALBUM_PASS=0` stops this question (the song is saved as before, without an album) and the pass above; the catalogue itself is always on (default: this pass on) |
| Deezer (`api.deezer.com`), the server's **artist-picture finder** | the server | one artist name and the title of one of its songs, for an artist the music server has no picture for and whose songs this server itself saved (never songs of the Host's own collection): at most 20 artists and 3 songs each per pass, retried after a week | in the background, once an hour | no: the catalogue is always on |
| Deezer (`api.deezer.com`), the server's **catalogue pages** (search, an artist, an album, a genre; built in P2-12 slice 1, **the app does not use them yet**: until it does, the phone asks Deezer itself, see below) | the server | the words a person typed in search, or the number of the artist, album or genre they opened, asked **from the Host's internet address** (never the phone's), nothing that names the person; at most 30 outside requests a minute for one person; every answer is remembered on the server, in a file of its own (`catalogue-cache.db`, never backed up, safe to delete), under a hash: the words typed are not kept and not written in the log | only when an app asks | no: the catalogue is always on |
| Deezer (`api.deezer.com`), the server's **artist of a held song** (for "Reported as AI") | the server | the catalogue's own number of a song the server holds, once per song, newest first | in the background, while any artist is marked | no: the catalogue is always on |
| LRCLIB (`lrclib.net`), the server's **lyrics** (REQ-PLR-15; built) | the server | the artist, title, album and length of the song whose lyrics someone opened (or that a download asks for), asked **from the Host's internet address**, never the phone's; no person, address or song id, and the User-Agent names the software (`Encore/0.1`), not the install; at most 12 outside looks a minute for one person, at most 2 at once, and 3 failures in a row rest it for a minute; the answers are kept per song on the server | only when an app asks for a song's lyrics | yes: `ENCORE_LYRICS=0` (default: on); the server then opens no connection to LRCLIB at all, the add-on page and `encore addon lyrics off` do the same, and the app is not offered the feature |
| PyPI (`pypi.org`) | the server | a request for the newest `yt-dlp`, once a day (nothing about people) | in the background | yes: `ENCORE_AUTO_TOOLS=0` |
| GitHub (`github.com`, the releases of `yt-dlp/ejs`) | the server | a request for the script that fits the `yt-dlp` it runs (nothing about people or songs) | only after the server has updated `yt-dlp` by itself and the script in its image no longer fits | yes: `ENCORE_AUTO_TOOLS=0` |

Every request this server makes to Deezer, whichever of the four above asks, goes through **one gate**: at most 20 requests in 5 seconds in all (Deezer's own published limit is about 50), at most 4 at once, a person's request before background work, and a rest of 30 seconds (doubling up to 10 minutes) after Deezer refuses or throttles a request, during which the server asks nothing and says so in words. A catalogue that could not be asked is never taken for "there is nothing".

## What leaves the phone

Today the **app itself** calls two public catalogues directly, so each sees the phone's internet address and the words involved:

* **Deezer** (`api.deezer.com`): the words typed in search, to show artist and album results and pictures.
* **LRCLIB** (`lrclib.net`): the song title, artist, album and length, to fetch lyrics. Only on a plain music server, which has no Encore server to ask; on an Encore server the server asks LRCLIB (the row above) and the phone never does (REQ-PLR-15).

* **Pictures.** On an Encore server the phone asks **your server** for a picture that lives outside (`/encore/picture`); the server fetches it from **Deezer's picture host** (`cdn-images.dzcdn.net`) or **YouTube's picture host** (`i.ytimg.com`) from the Host's internet address. A plain music server has no such door: there the phone still loads those addresses itself, so those hosts see the phone's address.

Moving the remaining calls to the server (so the phone only ever talks to your own server) is planned and tracked in the roadmap: the server side of the Deezer part is built (the row above), the app does not use it yet. The lyrics call is already served by the Encore server; only a plain music server keeps the phone's own LRCLIB client, because there is no Encore server there to ask.

## Programs that run beside Encore

The stack runs **Navidrome** as the music library. Encore's `compose.yaml` turns Navidrome's usage statistics off (`ND_ENABLEINSIGHTSCOLLECTOR=false`) and sets nothing else about its outside calls. By Navidrome's own defaults it also looks up artist information and pictures at **Deezer** and **ListenBrainz** (artist names are sent; Last.fm only if the Host adds a Last.fm key), and its login screen fetches a background picture from **Unsplash**. The Host can switch all of this off with `ND_ENABLEEXTERNALSERVICES=false` (see Navidrome's documentation); Encore does not set it today.

Add-ons a Host chooses to run beside Encore (for example the Soulseek and Lidarr add-ons) contact their own networks; they are not part of the default stack.

**Higher-quality songs from Soulseek** (off until the Host reads the warning and takes the responsibility; the server records who accepted, when and which wording). The Soulseek program (slskd) is downloaded only when the Host chooses Encore's own (an install from before this change may already hold it), and it runs nothing and opens no connection until then; its container can read the music folder and cannot change it. While it is on, slskd (Encore's own, or the Host's at the address they typed) talks to the Soulseek server and to other Soulseek users from the server's internet address, which they can see, under the account the Host chose. The artist and title of each song the Host picks are searched there. With Encore's own slskd, others can list and copy what the Host chose to share (nothing, the songs from Soulseek, one folder, or the music library), and of it only files whose name ends like a music file (.flac, .mp3, .m4a, .ogg, .opus, .aac, .wav, .aiff, .wma, .alac, .ape, .wv and a few more); anything else in those folders, and hidden files and folders, is left out. It goes by the name alone: a file that is not music and is named like it would be offered. They also see the names of the folders. At most 2 copies go out at once, at 500 KiB/s. Encore keeps the account's password and counts of searches, finds, refusals, waits and ban messages on the server; none of that is sent anywhere.

## Friends on other Encore servers

If you turn on "Friends on other Encore servers": only what each feature needs, and only after both people agree (see `docs/13-devices-jam-and-friends-across-servers.md`).

## The Host

Encore is designed so that the Host has no screen showing what members listen to or what is in their libraries
(`docs/21-security-privacy-and-roles.md`). The Host does run the machine, so they can technically reach its data: join a server whose
Host you trust. If the Host uses Tailscale Funnel for a public address, that traffic also passes through Tailscale's network; see Tailscale's own policy.

If the Host connects a music server they already run, Encore keeps that server's administrator name and password in its database, so that it can sign in; they are in Encore's backups, which are locked with the backup key. Encore changes nothing on that server.
