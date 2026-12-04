# N-55: every new app file is tested by itself before anyone gets it

*Status: asked by the owner on 4 Dec 2026; not built. Size M.*

## 1. What was asked

"These checks need to be automated when building the apks; I don't think I, or users, would appreciate this delay." On 4 Dec 2026 a new app file was checked by hand before the owner got it: some hours of an agent's work.
That check is the right one; a person waiting for it is not.

## 2. What is checked (the hand-made run of 4 Dec 2026, which found `B-163`)

On a test phone, against a server of the **previous** release:

1. Install the previous app file; sign in; download a playlist; play one song with the network and one without, each past half.
2. Install the new file **over** it. It opens still signed in; every downloaded file is the same file (path, size, time); no download is queued again; the play history is there.
3. A downloaded song plays with the network off; a play made then is kept and reaches the server when the network is back.
4. A song can be downloaded.

Then the server is updated to the new release **by the old `encore` command**, on a copy of an install:

5. Every song's file facts the phone compares (file id, size, format, rate, length) are the same before and after, and no music file changed.
6. After the server has made its audio keys the phone adopts them and downloads nothing again.

## 3. Where it runs and what it gates

* On the build service, on an emulator, for every release candidate; the server is made in the same run from the previous release and filled with synthetic music. **No person's data and no home machine is part of it.**
* **No app file is handed out or published unless it passed**: the release pipeline (`P5-01`) takes the result as a condition.
* The signing certificate of the file is checked against the expected one in the same run (a file signed with another key cannot update anybody).
* It must finish while a person would not notice: the aim is under 30 minutes, run on its own after the merge.
* The old and the new app are built in the same run with the same throwaway key when the real key is not available to a run (the update rule is the same), and the real file's certificate is checked separately.

## 4. Reuse

The pieces exist as scripts: `tools/journeys/ui.py` drives the screen; the phone's download rows, play history and files are read from a rooted emulator; the server's songs are read with the server's own `refs.get_ref`.
`P0-09` (one command starts a full test setup) is the natural base.
