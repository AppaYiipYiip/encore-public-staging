-- The one photo this server settled for each artist of the library, sent to the phones with the artist list (docs/18).
-- `waiting`: asked and not settled (no song to prove with yet, or the picture could not be fetched). `unproven`: the songs prove nobody;
-- the phone is told nothing and keeps its own look-up. `none`: settled, there is no photo (two artists share the name, or the one of this
-- name has no picture). `rev` grows with every change a phone must hear of.
CREATE TABLE artist_photo (
  artist_id    TEXT PRIMARY KEY,                    -- the music server's own id for the artist
  name         TEXT NOT NULL,                       -- as the music server spelled it when settled
  state        TEXT NOT NULL CHECK (state IN ('waiting', 'unproven', 'photo', 'none')),
  photo_id     TEXT,                                -- `ap_<hash of the picture>`, the file's name and the cover id; only for `photo`
  rules        TEXT NOT NULL,                       -- the matching rules that decided it
  tried_at     INTEGER NOT NULL,
  rev          INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX artist_photo_rev ON artist_photo (rev);
