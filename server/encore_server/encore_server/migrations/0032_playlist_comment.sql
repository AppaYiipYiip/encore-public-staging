-- A playlist's description: the one-line comment its page shows under the name (the Edit playlist page).
-- NULL = none. The server folds it to one line and keeps at most 300 characters (library._clean_comment);
-- existing rows keep none, so nothing has to be filled in.
ALTER TABLE playlist ADD COLUMN comment TEXT;
