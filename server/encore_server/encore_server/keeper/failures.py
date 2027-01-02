"""Why a song was not kept, in the words of the person who reads it (P2-22 part 1, docs/17 "Keep progress").

The scheduler stores a failure as the keeper raised it (`work_item.error`); this turns it into one short sentence and says whether trying again
can help. Two readers: the **Host** (role `owner`) can act on the cause, so the sentence names it; a **member** can do nothing about a server
setting, so the sentence says what happened to the song and nothing about how the server is set up.
"""

from __future__ import annotations

from dataclasses import dataclass

from .keeper import (
    GIVE_UP,
    LOW_DISK_AFTER,
    LOW_DISK_BEFORE,
    MUSIC_SERVER_DID_NOT_FIND,
    NOT_ANSWERING_BEFORE,
    NOT_IN_MUSIC_FOLDER,
    RESTING,
    STORAGE_FULL,
    TOO_LONG_AFTER,
    TOO_LONG_BEFORE,
)


@dataclass(frozen=True)
class Failure:
    reason: str
    #: Whether asking again can work. False for what will not change however often it is tried (the song is gone, too long, too big).
    retry: bool
    #: A few words for a list of many songs; `reason` is the whole sentence.
    short: str = "Server problem"


#: A keeper error code (a key of `GIVE_UP`) -> (what a member reads, what the Host reads). Every code must be here: a test fails when one is missing.
_BY_CODE = {
    "not_found": ("Not found.", "No upload of this song was found on YouTube."),
    "unavailable": (
        "Not available.",
        "YouTube has no copy of this song that can be fetched (it was removed, or it is blocked where this server is). Asking again will not change that.",
    ),
    # The Host is told what would fix it, because Retry cannot (owner, 7 Nov 2026: "if it cannot be downloaded even if we try we should not show the
    # Retry button, just let the admin know that they need a Google sign-in to fix the issue"). The sign-in is an option that is not built (D-67).
    "age_restricted": (
        "Needs an age check.",
        "The only copy on YouTube needs an age check, which this server cannot pass. Only a YouTube account signed in on the server could (not built yet); asking again will not.",
    ),
    "too_big": (
        "Too big to keep.",
        "The file is bigger than this server's limit for keeping a song. You can raise it on the Storage page of your server.",
    ),
    "wrong_length": (
        "Not the right song.",
        "The file found is not this song: its length is far from the song's. Nothing was kept; asking again will not change it.",
    ),
    "gone_in_playlist": (
        "Not found.",
        "The playlist's own video is no longer on YouTube, and no other upload of this song was found.",
    ),
}
_SHORT = {
    "not_found": "Not found on YouTube",
    "unavailable": "Removed or blocked on YouTube",
    "age_restricted": "Needs an age check",
    "too_big": "File too big",
    "wrong_length": "Only a different recording found",
    "gone_in_playlist": "The playlist's video is gone",
}
_TOO_LONG = (
    "Too long to keep.",
    "Longer than this server's limit for keeping a song, so it can be played but is not kept. You can raise the limit on the Storage page of your server.",
)
_NOT_IN_FOLDER = ("Could not be saved.", "The saved file is not inside the music folder, so the music server cannot see it.")
_NOT_SEEN = (
    "The server could not finish saving it.",
    "The music server has not found the saved file. Check that its library includes the music folder.",
)
_OTHER = "Something went wrong on the server."


#: The give-up codes as the phone groups them (docs/17 "Keep progress"): why the server **cannot** get a song, however often it is asked.
_CANNOT = {
    "age_restricted": "age_restricted",
    "unavailable": "removed",
    "gone_in_playlist": "removed",
    "not_found": "not_found",
    "wrong_length": "not_found",  # nothing acceptable matched: the only file found is another recording
    "too_big": "other",
}


def cannot_code(error: str | None) -> str | None:
    """`age_restricted`, `removed`, `not_found` or `other` for a stored error that asking again will not change (the failures [describe_failure]
    answers with `retry` false), `None` for anything that may pass. It says nothing about how the server is set up: a member may read it, as they
    already read the same three reasons on a ref (`unavailable`, `missing.py`)."""
    text = (error or "").strip()
    for code, stored in GIVE_UP.items():
        if text == stored:
            return _CANNOT.get(code, "other")
    if text == NOT_IN_MUSIC_FOLDER or (text.startswith(TOO_LONG_BEFORE) and text.endswith(TOO_LONG_AFTER)):
        return "other"
    return None


def describe_failure(error: str | None, *, host: bool) -> Failure:
    """The sentence for a failed keep, from the error the scheduler stored (`None` when it stored none)."""
    text = (error or "").strip()
    for code, stored in GIVE_UP.items():
        if text == stored:
            return Failure(_BY_CODE[code][1 if host else 0], False, _SHORT[code])
    if (
        text.startswith(TOO_LONG_BEFORE)
        and text.endswith(TOO_LONG_AFTER)
        and text[len(TOO_LONG_BEFORE) : -len(TOO_LONG_AFTER)].isdigit()
    ):
        return Failure(_TOO_LONG[1 if host else 0], False, "Too long to keep")
    if text == NOT_IN_MUSIC_FOLDER:
        return Failure(_NOT_IN_FOLDER[1 if host else 0], False, "Could not be saved")
    if text == MUSIC_SERVER_DID_NOT_FIND:
        return Failure(_NOT_SEEN[1 if host else 0], True, "Not saved yet")
    if host and text:
        return Failure(f"Something went wrong: {text[:200].rstrip('.')}.", True)
    return Failure(_OTHER, True)


def describe_wait(error: str | None, *, host: bool) -> str | None:
    """Why a song that is still queued is waiting, from the error the scheduler stored with it (`None` when there is nothing worth saying).
    The Host reads the cause; a member the plain fact, and nothing at all for what is the server's own business."""
    text = (error or "").strip()
    if not text:
        return None
    if text == RESTING:
        return "YouTube is resting."
    if text.startswith(NOT_ANSWERING_BEFORE):
        return "YouTube is not answering."
    if text.startswith(LOW_DISK_BEFORE) and text.endswith(LOW_DISK_AFTER):
        return "The server's disk is nearly full, so nothing more is kept for now." if host else "The server has no room for now."
    if text == STORAGE_FULL:
        return (
            "The storage limit you set for Encore is reached, so nothing more is kept. Raise it on the Storage page of your server."
            if host
            else "The server is full."
        )
    if text == MUSIC_SERVER_DID_NOT_FIND:
        return _NOT_SEEN[1] if host else "The server could not finish saving it yet."
    return f"Something went wrong, trying again: {text[:200].rstrip('.')}." if host else None


def not_fetched() -> Failure:
    """A wanted song that nothing is fetching and that has no record of a try (it was added before the server could keep, or its record
    was cleared): honest, and a Retry starts it."""
    return Failure("The server has not fetched this song yet.", True, "Not fetched yet")


def file_lost() -> Failure:
    """The server kept this song once and no longer has its file (a rescan dropped it, the file was deleted)."""
    return Failure("The server no longer has this song's file.", True, "File lost on the server")
