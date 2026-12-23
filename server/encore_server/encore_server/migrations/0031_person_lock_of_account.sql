-- A lock the owner sets is the music-server ACCOUNT's, not one row's (docs/32 AC-22): a database from before the
-- case rule may hold two rows for one account. Every row of the account is locked together, and unlocking clears
-- only the rows that lock put down - a row locked by itself keeps its own (the owner can still unlock it by name).
-- Nothing is deleted or changed in existing rows: the default says every old lock is a row's own.
ALTER TABLE person ADD COLUMN locked_by_account INTEGER NOT NULL DEFAULT 0;
