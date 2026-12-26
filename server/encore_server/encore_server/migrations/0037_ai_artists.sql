-- Artists reported as making music with AI (docs/17 "Reported as AI", docs/18, docs/20 section 8). Everything is by the catalogue's artist NUMBER,
-- never by name.

-- "No AI music", one per person, off until they switch it on. Only the person sees it.
ALTER TABLE person ADD COLUMN no_ai_music INTEGER NOT NULL DEFAULT 0;

-- What people answered where the shipped list is wrong or silent: 'ai' or 'not_ai'. No person: the server owner's answer for everybody.
CREATE TABLE ai_override (
  id      TEXT PRIMARY KEY,                        -- ai_...
  person  TEXT REFERENCES person(id) ON DELETE CASCADE,
  artist  TEXT NOT NULL,                           -- the catalogue's artist number
  verdict TEXT NOT NULL CHECK (verdict IN ('ai', 'not_ai')),
  name    TEXT,                                    -- only to show the list back; never matched
  at      INTEGER NOT NULL
);
-- two indexes, because SQLite counts every NULL person as different from every other
CREATE UNIQUE INDEX ai_override_person ON ai_override (person, artist) WHERE person IS NOT NULL;
CREATE UNIQUE INDEX ai_override_server ON ai_override (artist) WHERE person IS NULL;

-- Which catalogue artist a catalogue SONG is by, for the songs this server holds (song_ref.deezer_id). Keyed by the song's catalogue number, not by
-- a ref: merges and the janitor have nothing to do here. '' = the catalogue does not know the song.
CREATE TABLE catalogue_song_artist (
  deezer_song_id   TEXT PRIMARY KEY,
  deezer_artist_id TEXT NOT NULL,
  at               INTEGER NOT NULL
);
CREATE INDEX catalogue_song_artist_by_artist ON catalogue_song_artist (deezer_artist_id);
