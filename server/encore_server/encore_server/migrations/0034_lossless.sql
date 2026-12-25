-- P4-04: the lossless copies the Host asked for, one row per song. The state is kept here so that a restart carries on where it was, a second click does not
-- start a second download, and the `encore` command (another process) can ask for one.
CREATE TABLE lossless_want (
  ref          TEXT PRIMARY KEY REFERENCES song_ref(id) ON DELETE CASCADE,
  state        TEXT NOT NULL CHECK (state IN ('queued', 'searching', 'downloading', 'checking', 'adding', 'done', 'failed')),
  words        TEXT NOT NULL DEFAULT '',            -- what the Host is told about it, in one plain sentence
  detail       TEXT NOT NULL DEFAULT '{}',          -- json: the search id, the candidates, the transfer, the file placed (never a key)
  requested_by TEXT NOT NULL,                       -- the owner's person id, or `command`
  created_at   INTEGER NOT NULL,
  updated_at   INTEGER NOT NULL,
  since        INTEGER NOT NULL                     -- when the present state began (the time limits count from here)
);
CREATE INDEX lossless_want_state ON lossless_want(state, created_at);
