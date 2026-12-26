"""What yt-dlp's words are taken to mean. Only a "this video is gone" may be final: it is remembered and no Retry is offered for it."""

from __future__ import annotations

import pytest

from encore_server.sources.youtube.errors import classify_failure

# The words of yt-dlp's YouTube extractor (version 2026.10.26) and of YouTube as it passes them on.
CASES = [
    # A rate limit starts like a removed video. It is the server's to wait out.
    (
        "blocked",
        "ERROR: [youtube] x: Video unavailable. This content isn't available, try again later. The current session has been "
        "rate-limited by YouTube for up to an hour.",
    ),
    ("blocked", "ERROR: [youtube] x: Sign in to confirm you're not a bot. Use --cookies-from-browser"),
    ("blocked", "ERROR: Unable to download API page: HTTP Error 429: Too Many Requests"),
    ("blocked", "ERROR: [youtube] x: Video unavailable. This content isn't available, try again later."),
    # Passing failures: asked again.
    ("download_failed", "ERROR: [youtube] x: An error occurred. Please try again later."),
    ("download_failed", "ERROR: [youtube] x: Unable to download API page: HTTP Error 503: Service Unavailable"),
    (
        "download_failed",
        "ERROR: [youtube] x: Requested format is not available. Use --list-formats for a list of available formats",
    ),
    ("download_failed", "ERROR: [youtube] x: This live event will begin in a few moments."),
    ("download_failed", "ERROR: [youtube] x: Premieres in 3 hours"),
    ("download_failed", "ERROR: [youtube] x: This live stream recording is not available."),
    ("download_failed", "ERROR: unable to download webpage: the page could not be read, restricted network"),
    # An age check, which a signed-in account could pass.
    ("age_restricted", "ERROR: [youtube] x: Sign in to confirm your age. This video may be inappropriate for some users."),
    ("age_restricted", "ERROR: [youtube] x: This video is age-restricted and only available on YouTube"),
    # Gone, or never here.
    ("unavailable", "ERROR: [youtube] x: Video unavailable"),
    ("unavailable", "ERROR: [youtube] x: Video unavailable. This video has been removed by the uploader"),
    ("unavailable", "ERROR: [youtube] x: Private video. Sign in if you've been granted access to this video"),
    ("unavailable", "ERROR: [youtube] x: This video is not available"),
    ("unavailable", "ERROR: [youtube] x: The uploader has not made this video available in your country"),
    ("unavailable", "ERROR: [youtube] x: This video is not available from your location due to geo restriction"),
    ("unavailable", "ERROR: [youtube] x: This video is no longer available due to a copyright claim"),
    (
        "unavailable",
        "ERROR: [youtube] x: This video is no longer available because the YouTube account associated with this video has been terminated.",
    ),
    ("unavailable", "ERROR: [youtube] x: This video has been removed for violating YouTube's Terms of Service"),
]


@pytest.mark.parametrize(("code", "words"), CASES)
def test_only_a_video_that_is_gone_is_called_gone(code: str, words: str) -> None:
    assert classify_failure(words) == code
