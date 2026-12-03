-- P2-09: when the listening of the device that holds the one-device lease was started (server clock). The newest start holds the lease.
ALTER TABLE playback_state ADD COLUMN active_since INTEGER NOT NULL DEFAULT 0;
-- Before this step the first write of any device made it the holder, so no row says who really plays: nobody holds anything until a claim.
UPDATE playback_state SET active_device = NULL, playing = 0;
