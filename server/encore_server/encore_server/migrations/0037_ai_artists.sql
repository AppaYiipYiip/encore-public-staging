-- Artists reported as making music with AI (docs/17 "Reported as AI", docs/18, docs/20 section 9). Everything is by the catalogue's artist NUMBER,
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

-- Which catalogue artist a held song is by, by way of its catalogue SONG number (song_ref.deezer_id). That number is a claim (a phone names it), so a
-- row is per held song, and names an artist only when the catalogue's song was shown to be that song; '' when it was not. A row counts only while the
-- ref still holds the same number, so a merged or retired ref needs nothing done here.
CREATE TABLE catalogue_song_artist (
  ref              TEXT PRIMARY KEY,               -- sr_...
  deezer_song_id   TEXT NOT NULL,
  deezer_artist_id TEXT NOT NULL,
  at               INTEGER NOT NULL
);
CREATE INDEX catalogue_song_artist_by_artist ON catalogue_song_artist (deezer_artist_id);
