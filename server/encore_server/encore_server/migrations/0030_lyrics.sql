-- Lyrics on the server (REQ-PLR-15, docs/23 section 3, docs/11 ADR-R38): what the lyrics service said about a song, kept per song reference
-- so every client gets the same words and a miss is asked about again on a sensible schedule (AUDIT F22), not after a fixed day.

-- No foreign key, like ref_recheck: this is a cache, it keeps no song alive, and the janitor and the merge drop its rows
-- (ref_janitor.NOT_POINTERS and refmerge._merge_pair). A foreign key would make a merge re-point a cache.
CREATE TABLE lyrics (
  ref        TEXT PRIMARY KEY,
  kind       TEXT NOT NULL CHECK (kind IN ('synced', 'plain', 'instrumental', 'none')),
  body       TEXT,                                -- synced: json [{ms, text}]; plain: json string; otherwise null
  source     TEXT NOT NULL,                       -- where it came from (lrclib)
  fetched_at INTEGER NOT NULL,                    -- ms: when the service was last asked
  retry_at   INTEGER,                             -- ms: when to ask again (null: never needed)
  misses     INTEGER NOT NULL DEFAULT 0           -- in a row, for a growing pause
);
