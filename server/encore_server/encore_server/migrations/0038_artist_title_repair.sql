-- The previous identity of a song rewritten by the one-time artist/title repair (N-26 slice 5).
-- The repair is undone from these rows, and from the database copy taken before it writes.
-- No foreign key: this is an undo record, it keeps no song alive, and the janitor drops the row of a ref it retires.

CREATE TABLE artist_title_repair (
  ref               TEXT PRIMARY KEY,
  title             TEXT NOT NULL,
  artists           TEXT NOT NULL,
  norm_key          TEXT NOT NULL,
  artist_basis      TEXT,
  uploader          TEXT,
  lyrics_kind       TEXT,
  lyrics_body       TEXT,
  lyrics_source     TEXT,
  lyrics_fetched_at INTEGER,
  lyrics_retry_at   INTEGER,
  lyrics_misses     INTEGER,
  at                INTEGER NOT NULL
);
