-- P4-02 slice 2a: Jams. The rules' whole state is one JSON value per Jam (encore_server/jam.py); the rest is what must be found without
-- reading it. The join code is stored only as a keyed hash.
CREATE TABLE jam (
  id          TEXT PRIMARY KEY,
  state       TEXT NOT NULL,
  code_hash   TEXT UNIQUE,                       -- NULL once the Jam has ended
  created_at  INTEGER NOT NULL,
  command_at  INTEGER NOT NULL,                  -- the last command (idle expiry, slice 2b)
  ended_at    INTEGER
);

-- Who is in which Jam, kept in step with the state on every write. A person of this server is in one Jam at most.
CREATE TABLE jam_member (
  person  TEXT PRIMARY KEY,
  jam     TEXT NOT NULL REFERENCES jam(id) ON DELETE CASCADE
);
CREATE INDEX jam_member_jam ON jam_member(jam);

-- A command sent twice does one thing: the same body under the same id answers the Jam as it is, another body is refused.
CREATE TABLE jam_operation (
  jam           TEXT NOT NULL REFERENCES jam(id) ON DELETE CASCADE,
  device        TEXT NOT NULL,
  operation_id  TEXT NOT NULL,
  command_hash  TEXT NOT NULL,
  rev           INTEGER NOT NULL,
  PRIMARY KEY (jam, device, operation_id)
);
