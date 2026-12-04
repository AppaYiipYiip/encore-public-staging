# N-54: whoever runs the server sees how it is used

*Status: asked by the owner on 4 Dec 2026; designed with the advisor (D-73); not built. Size M. Needs: P3-06 (the admin pages), P4-05 (the server counts the plays).*

## 1. What was asked

A statistics page for the admin, in the manner of Jellystat: who plays music, who uses Jam a lot; the plays the server already keeps for suggestions and the Year in Music; offline and
online; Jam figures too. On the server's admin pages in the browser, not in the app.

## 2. The rule it meets

`docs/21` sections 1 and 2: the Host "never sees members' libraries or listening"; a person's history, and what they play now, are not the Host's to see. It is the plan's privacy rule
(no decision of the owner's own was found behind it). A page of named listening would break it, so (D-73):

* **Always on the Host's page, without names:** hours played per day, week and month; how many people listened; Jams held, Jam minutes in all, people per Jam; the server's most played
  songs and artists. Devices' "last seen" is already the Host's to see.
* **A figure made from plays is shown only when at least 3 different people are behind it** (a song, an artist, and a period's totals alike). Below that the page says why: on a server of
  two, "hours this week" minus the Host's own is the other person's. The Health page's count of plays since midnight (`admin_health.py`) is brought under the same rule.
* **By name ("who plays what"):** only for a person who switched on **"Let the Host see my listening"** in their own app. Off by default; the app says exactly what is shown; switching it
  off takes the person off the page. So this half needs the app too, not only the admin pages.
* **Each person's own Year in Music** is `P4-05`, unchanged: theirs alone.
* `PRIVACY.md` and the matrix of `docs/21` describe what happens today and change only in the PR that builds this.

## 3. What the server keeps today (read in the code, 4 Dec 2026)

* A play (`play_event`): its own id, the person, the song, when, how long, the device, and a `context` (the name of what it was played from). A phone reports a play after at least 30
  seconds and half the song or four minutes; plays made without a connection are queued and sent later with their own time; private listening reports nothing.
* **Not kept:** whether a play came from a download or was streamed.
* **No Jam history at all:** a Jam's row is deleted when it ends. Jam figures can only start from the day a record is made, with nothing before it.
* **A Jam play is marked only partly** (`context` "Jam"): `B-161`. What is not marked now cannot be marked later.
* **`context` is private:** it holds names of playlists and, for a search from a car, the words searched (`B-162`). The statistics never show it.

## 4. What is added

* **A short record when a Jam ends:** when it started and ended, the most people at once, how many songs were played, how it ended, and who was in it (needed to count a person who
  switched sharing on; shown for nobody else). Never an address or a place (`P3-34`). Deleted with the person and part of their export (`P3-09`).
* **One function of the server does the counting**; the admin page draws it, and `encore stats` (`P3-08`) prints it (D-61: a button and a command). The Year in Music (`P4-05`) counts
  from the same plays.
* A setting per person on the server, set from the app, checked by the server on every figure.

## 5. Open question to the owner (does not hold the work)

"Offline and online": (a) songs played from downloads against songs streamed: the phone then has to say it with each play (a new field; unknown for the plays before it); or (b) who is
online now: the devices' "last seen" already answers that.

## 6. Acceptance

* Privacy tests on the server: no route gives the Host a figure about a person who has not switched sharing on; nothing made from fewer than 3 people is shown without a name; switching
  off removes the person.
* Export and account deletion include the Jam records.
* The figures of a test server match its plays counted by hand.
