-- Which catalogue artist a library artist is (P2-12 slice 3, N-14): decided once on the server and remembered for everybody, so
-- a phone or a browser asks once instead of guessing for itself on every visit.
CREATE TABLE artist_catalogue (
  artist_id    TEXT PRIMARY KEY,                  -- the music server's own id for the artist
  name         TEXT NOT NULL,                     -- as the music server spelled it when this was decided
  catalogue_id TEXT,                              -- NULL: the catalogue has no such artist
  -- how it was decided: the only artist of that name; the one whose releases match the library's albums; else the best known
  -- (a guess); none. 'song' and 'host' are kept for a proof by a song and for a Host's own choice (not built).
  basis        TEXT NOT NULL CHECK (basis IN ('only', 'overlap', 'fans', 'none', 'song', 'host')),
  albums       TEXT NOT NULL,                     -- a hash of the library's album names then: a guess is looked at again when it changes
  decided_at   INTEGER NOT NULL,
  recheck_at   INTEGER NOT NULL
);
