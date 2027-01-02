-- Friends (REQ-SOC): two-sided links between people, blocks, and what each person lets others see.
--
-- A side of a link or block is a TEXT, not a reference: `pn_...` is a person of this server, and a person of another server will be
-- `peer:<server id>:<person id>` in the same columns. So nothing cascades by itself; the trigger below does it for a person of this server.
CREATE TABLE friend_link (
  id         TEXT NOT NULL UNIQUE,                -- fr_...: this one request
  a          TEXT NOT NULL,
  b          TEXT NOT NULL,
  state      TEXT NOT NULL CHECK (state IN ('asked', 'friends')),
  asked_by   TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  since      INTEGER,                             -- when it was accepted
  PRIMARY KEY (a, b),
  CHECK (a < b),
  CHECK (asked_by IN (a, b))
);
CREATE INDEX friend_link_b ON friend_link(b);

CREATE TABLE person_block (
  person  TEXT NOT NULL REFERENCES person(id) ON DELETE CASCADE,  -- who blocked
  blocked TEXT NOT NULL,
  at      INTEGER NOT NULL,
  PRIMARY KEY (person, blocked)
);

CREATE TRIGGER friend_of_a_removed_person AFTER DELETE ON person BEGIN
  DELETE FROM friend_link WHERE a = OLD.id OR b = OLD.id;
  DELETE FROM person_block WHERE blocked = OLD.id;
END;

-- "Let people on this server find me": NULL until the person has answered, then 0 or 1. Only 1 is a yes. (`person.federation_ok`, from the first
-- step, defaults to 1 and was never asked of anybody: it is not anyone's consent to anything and is not read.)
ALTER TABLE person ADD COLUMN findable INTEGER;

-- "What I am listening to": only me (the default), friends, or everyone on this server.
ALTER TABLE person ADD COLUMN show_listening TEXT NOT NULL DEFAULT 'me' CHECK (show_listening IN ('me', 'friends', 'server'));

-- 1 only while the last word of the playing device said it is not in private listening. A write that does not say so (an older app, which sends
-- its playback state in private listening too) leaves 0, so nothing of it is ever shown to anybody else.
ALTER TABLE playback_state ADD COLUMN shareable INTEGER NOT NULL DEFAULT 0;

-- The bell learns one more kind ('friend': somebody asks, somebody accepted, a report to whoever runs the server). As in 0039, which this step
-- must follow: a CHECK cannot be changed in place, so the table is made again with the same rows and ids.
CREATE TABLE notification_new (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  person     TEXT NOT NULL REFERENCES person(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL CHECK (kind IN ('release', 'jam', 'invite_used', 'import_done', 'playlist', 'friend')),
  title      TEXT NOT NULL,
  body       TEXT,
  route      TEXT,
  dedupe     TEXT,
  created_at INTEGER NOT NULL,
  read_at    INTEGER
);
INSERT INTO notification_new (id, person, kind, title, body, route, dedupe, created_at, read_at)
  SELECT id, person, kind, title, body, route, dedupe, created_at, read_at FROM notification;
-- The ids are the cursor a phone keeps: one already given out (and deleted since) is never given again.
DELETE FROM sqlite_sequence WHERE name = 'notification_new';
INSERT INTO sqlite_sequence (name, seq) SELECT 'notification_new', seq FROM sqlite_sequence WHERE name = 'notification';
DROP TABLE notification;
ALTER TABLE notification_new RENAME TO notification;
CREATE INDEX notification_person ON notification(person, id);
CREATE UNIQUE INDEX notification_dedupe ON notification(person, dedupe) WHERE dedupe IS NOT NULL;
