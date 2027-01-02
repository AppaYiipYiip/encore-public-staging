-- A Jam invitation (the Jam card of What's new): who was asked into which Jam, by whom, and what they answered. It goes with the Jam, as everything of
-- an ended Jam does.
CREATE TABLE jam_invite (
  jam         TEXT NOT NULL REFERENCES jam(id) ON DELETE CASCADE,
  person      TEXT NOT NULL REFERENCES person(id) ON DELETE CASCADE,
  inviter     TEXT NOT NULL REFERENCES person(id) ON DELETE CASCADE,
  state       TEXT NOT NULL CHECK (state IN ('open', 'accepted', 'declined')),
  created_at  INTEGER NOT NULL,
  PRIMARY KEY (jam, person)
);
