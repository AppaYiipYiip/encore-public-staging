-- RS1-dl99: a ref whose preferred file has no music-server id, beside a file that has one, was sent to phones with no id, while `keep/progress` called it ready. Those phones hold the empty
-- id and hear of a song again only through `file_log`: tell them again, so the download that waits for it goes on. Only refs in that state; no file row changes.
INSERT INTO file_log (ref, at)
SELECT DISTINCT p.ref, CAST(strftime('%s', 'now') AS INTEGER) * 1000
FROM song_file p
WHERE p.preferred = 1 AND p.navidrome_song_id IS NULL
  AND EXISTS (SELECT 1 FROM song_file l WHERE l.ref = p.ref AND l.navidrome_song_id IS NOT NULL);
