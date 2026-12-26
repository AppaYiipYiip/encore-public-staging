"""What can go wrong fetching from YouTube, as codes (docs/17: `song_unavailable`, `source_busy`, ...)."""

from __future__ import annotations

#: The bytes asked for: the best audio-only stream, Opus where YouTube has it (the library's own format).
FORMAT = "bestaudio[acodec=opus]/bestaudio"


class DownloadError(Exception):
    """`code` is one of: not_found (the search ANSWERED and nothing acceptable matched), unavailable, age_restricted (the upload is gone, or needs an age check),
    search_failed (the search itself could not be made: says nothing about the song), blocked, too_big, timeout, download_failed, disk_full, no_library."""

    def __init__(self, code: str, message: str = "", account: str | None = None) -> None:
        super().__init__(message or code)
        self.code = code
        #: The YouTube account the run used (a refusal is that account's, not the whole server's), if any.
        self.account = account


#: What YouTube and yt-dlp say when the video is gone, or is not offered where this server is. Whole phrases: "unavailable", "not available" and "removed"
#: alone also stand in failures that pass ("503: Service Unavailable", "Requested format is not available"), and `unavailable` is remembered and never retried.
_GONE_PHRASES = (
    "video unavailable",
    "video is unavailable",
    "this video is not available",
    "this content is not available",
    "video is no longer available",
    "private video",
    "has been removed",
    "has been terminated",
    "not available in your country",
    "not available from your location",
    "has not made this video available",
    "copyright",
)


def classify_failure(stderr: str) -> str:
    s = stderr.lower()
    # Asked first: "Sign in to confirm your age" shares its start with the bot check ("Sign in to confirm you're not a bot"), but it is
    # about one video. Calling it a block made an import rest for the whole server because of one song (2026-10-18).
    if "confirm your age" in s or "age-restrict" in s or "age restrict" in s:
        return "age_restricted"
    # Before the phrases of a gone video: YouTube's rate limit reads "Video unavailable. This content isn't available, try again later. The current
    # session has been rate-limited", and a long download of a playlist is exactly what meets it.
    if (
        "rate-limited" in s
        or "content isn't available, try again later" in s
        or "sign in to confirm" in s
        or "not a bot" in s
        or "http error 429" in s
    ):
        return "blocked"
    if any(phrase in s for phrase in _GONE_PHRASES):
        return "unavailable"
    if "larger than max-filesize" in s or "max-filesize" in s:
        return "too_big"
    if "timeout" in s:
        return "timeout"
    return "download_failed"
