-- N-56: playlists that people of this server both add to.
--
-- A member is somebody the playlist's maker let in. The row of a removed member (or of one who left) is KEPT with removed_at: it is what lets
-- the change feed tell that person's phone the playlist is gone, which it must never guess for somebody who was never in it.
CREATE TABLE playlist_member (
  playlist   TEXT NOT NULL REFERENCES playlist(id) ON DELETE CASCADE,
  person     TEXT NOT NULL REFERENCES person(id) ON DELETE CASCADE,
  joined_at  INTEGER NOT NULL,
  removed_at INTEGER,
  PRIMARY KEY (playlist, person)
);
CREATE INDEX playlist_member_person ON playlist_member(person);

-- An invitation link works for 7 days, for as many people as the maker sends it to. Only the code's hash is kept.
CREATE TABLE playlist_invite (
  code_hash  TEXT PRIMARY KEY,
  playlist   TEXT NOT NULL REFERENCES playlist(id) ON DELETE CASCADE,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  revoked_at INTEGER
);
CREATE INDEX playlist_invite_playlist ON playlist_invite(playlist);

-- The bell learns one more kind ('playlist': somebody joined yours, or you were taken out of one). A CHECK cannot be changed in place:
-- the table is made again with the same rows and ids.
CREATE TABLE notification_new (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  person     TEXT NOT NULL REFERENCES person(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL CHECK (kind IN ('release', 'jam', 'invite_used', 'import_done', 'playlist')),
  title      TEXT NOT NULL,
  body       TEXT,
  route      TEXT,
  dedupe     TEXT,
  created_at INTEGER NOT NULL,
  read_at    INTEGER
);
INSERT INTO notification_new (id, person, kind, title, body, route, dedupe, created_at, read_at)
  SELECT id, person, kind, title, body, route, dedupe, created_at, read_at FROM notification;
DROP TABLE notification;
ALTER TABLE notification_new RENAME TO notification;
CREATE INDEX notification_person ON notification(person, id);
CREATE UNIQUE INDEX notification_dedupe ON notification(person, dedupe) WHERE dedupe IS NOT NULL;
