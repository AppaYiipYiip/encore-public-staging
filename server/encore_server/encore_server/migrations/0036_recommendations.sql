-- Suggestions (docs/17 `recs/home`, `recs/feedback`; docs/20; P4-01).

-- What a person said no to. By NAME, not by ref: it has to cover catalogue songs that have no ref (B-126 makes none for them), and a name survives
-- songs being merged. 'song' = this song is never suggested; 'artist' = this artist is never suggested; 'block' = never suggested either, and the app
-- also skips the artist in the person's own lists (REQ-REC-28). The one exception to "by name" is a song whose artist is not known: its name does not
-- say which song it is, so it is kept by `ref`.
CREATE TABLE rec_hidden (
  id     TEXT PRIMARY KEY,                         -- rh_...
  person TEXT NOT NULL REFERENCES person(id) ON DELETE CASCADE,
  kind   TEXT NOT NULL CHECK (kind IN ('song', 'artist', 'block')),
  key    TEXT NOT NULL,                            -- the folded artist name, or artist|title|version for a song
  artist TEXT NOT NULL,
  title  TEXT,
  ref    TEXT,                                     -- only for a song whose artist is not known (followed through ref_merge when read)
  at     INTEGER NOT NULL,
  UNIQUE (person, kind, key)
);

-- The shelves made for a person, remade by the server's own pass. Derived data only: deleting a row just makes it be built again.
CREATE TABLE rec_build (
  person     TEXT PRIMARY KEY REFERENCES person(id) ON DELETE CASCADE,
  built_at   INTEGER NOT NULL,
  plays_seen INTEGER NOT NULL DEFAULT 0,           -- how many plays the person had then: 20 more make it due again
  retry_at   INTEGER,                              -- the catalogue could not be asked (or the build failed): not before this
  body       TEXT                                  -- json (shelves.py); null while no build has succeeded
);
