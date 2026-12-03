-- A reset password change is outside SQLite, so its one-use code needs a durable claim while the music server changes the password.
-- `used_at` remains the completed/cancelled state; a non-NULL claim_token is only an unfinished request and is released if this server restarts.
ALTER TABLE reset_code ADD COLUMN claim_token TEXT;
