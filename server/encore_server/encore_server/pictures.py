"""The one place an uploaded picture is cleaned, for the playlist picture and the account picture alike.

A picture is the first untrusted binary the server takes, so every step is defensive and in a fixed order: the bytes are capped and
their type is read from the bytes themselves (never a header, a filename or a form field); Pillow may only use its JPEG, PNG and WebP
readers; the header is checked for animations, huge sides and decompression bombs BEFORE a pixel is decoded; the pixels are turned
upright by their EXIF orientation, converted to sRGB while the embedded colour profile is still known, transparency is composited
onto the app's dark background, the picture is centre-cropped to a square and resized to the one size the caller gives; and it is
re-encoded into a fresh JPEG, which carries no EXIF, GPS, ICC profile, comment or XMP because nothing of the original is passed to
the encoder. The original bytes are never kept.

The decode is CPU-bound and can hold tens of megabytes, so [clean_picture] runs it in a worker thread behind ONE limit of
[MAX_DECODES] decodes for the whole process, and takes that limit BEFORE a thread is taken: an upload waiting for its turn costs
no worker.

No product decision lives here: the caller gives the kind (which decides the id's prefix) and the one output size of that kind.
This module has no route and stores nothing.
"""

from __future__ import annotations

import asyncio
import secrets
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from io import BytesIO

from PIL import Image, ImageCms, ImageFile, ImageOps, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

#: The most bytes an upload may have: the API's own body limit is 4 MiB (bodylimit.API_LIMIT), and the same 4 MiB is checked here
#: again, so a caller that mounted no middleware is bounded too.
MAX_UPLOAD_BYTES = 4 * 1024 * 1024

#: What may be decoded: a side of at most 4096 px and at most 16 MP (16 MP is 48 MB as RGB, and more while it is converted).
MAX_SIDE = 4096
MAX_PIXELS = 16_000_000

#: The only readers Pillow may try: a GIF, a BMP, a TIFF or any other format is not reachable even when Pillow could read it.
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")

#: The app's dark background, #0E0E10: `EncoreColors.dark`'s `bg` (app/lib/design/tokens.dart:58; the "true black" setting makes it
#: #000000). Transparency is composited onto it, so a transparent PNG comes out as the drawing's dark square, not as black.
BACKGROUND = (0x0E, 0x0E, 0x10)

#: One sentence for every picture that cannot be shown, and one for a picture that is too big (the plans' 2.5); a person reads them.
NOT_A_PICTURE = "That picture is not one this app can show. Choose a JPEG, PNG or WebP picture."
TOO_BIG = "That picture is too big. Choose one under 4 MB."

#: Pillow's own decompression-bomb guard is set to the same 16 MP this module checks: a header over it is refused at open, before a
#: pixel is decoded, and one over twice it raises instead of warning. The warning is turned into an error only inside [clean_picture].
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
#: A truncated file is refused, never half shown.
ImageFile.LOAD_TRUNCATED_IMAGES = False


class PictureRefused(Exception):
    """The upload is not a picture this app can show.

    One kind for every reason (a wrong type, an animation, a bomb, a cut or garbage file), so a caller handles it once; `sentence`
    is the one plain sentence a person is told.
    """

    def __init__(self, sentence: str = NOT_A_PICTURE) -> None:
        super().__init__(sentence)
        self.sentence = sentence


class PictureKind(Enum):
    """What the picture is for: it decides the id's prefix (`pp_` a person, `pc_` a playlist). The size is the caller's, because
    each kind has exactly one."""

    ACCOUNT = "pp_"
    PLAYLIST = "pc_"


@dataclass(frozen=True)
class CleanPicture:
    """A picture safe to store: its id (random, never a hash of the bytes), the JPEG bytes, and the square size."""

    id: str
    jpeg: bytes
    width: int
    height: int


#: How many pictures may be decoded at once in this process: 16 MP is 48 MB as RGB and more while it is converted, and a per-person
#: rate limit does not bound how many people upload at once.
MAX_DECODES = 2

_decodes: asyncio.Semaphore | None = None
_decodes_loop: asyncio.AbstractEventLoop | None = None


def _decode_limit() -> asyncio.Semaphore:
    """The one limit shared by every upload.

    It is made for the running loop: the server has one loop, but a test process may run each test on its own, and an asyncio
    semaphore may only wait on the loop it was first waited on.
    """
    global _decodes, _decodes_loop
    loop = asyncio.get_running_loop()
    if _decodes is None or _decodes_loop is not loop:
        _decodes = asyncio.Semaphore(MAX_DECODES)
        _decodes_loop = loop
    return _decodes


async def clean_picture(data: bytes, *, kind: PictureKind, size: int) -> CleanPicture:
    """Clean one uploaded picture of `kind` into a `size` x `size` JPEG.

    The caller gives the one size of its kind (the account picture 512, the playlist picture 1024 in the plans). [PictureRefused]
    is the only failure a person's input produces; a bad `size` is the caller's bug and raises `ValueError`.
    """
    _check_size(size)
    if len(data) > MAX_UPLOAD_BYTES:
        raise PictureRefused(TOO_BIG)
    limit = _decode_limit()
    await limit.acquire()  # awaited BEFORE a worker thread: a waiting upload must not hold one of the pool's
    decode = asyncio.ensure_future(run_in_threadpool(_clean, data, kind=kind, size=size))
    try:
        return await asyncio.shield(decode)
    finally:
        if decode.done():
            limit.release()
        else:
            # The caller can be cancelled, a worker thread cannot: the place is given back when the thread is
            # really finished, never when the wait for it ends, or a cancelled upload would let a third decode in.
            decode.add_done_callback(_give_back(limit))


def _give_back(limit: asyncio.Semaphore) -> Callable[[asyncio.Future[CleanPicture]], None]:
    def done(future: asyncio.Future[CleanPicture]) -> None:
        if not future.cancelled():
            future.exception()  # read it, so a failure nobody waits for is not "never retrieved"
        limit.release()

    return done


def _check_size(size: int) -> None:
    if not 1 <= size <= MAX_SIDE:
        raise ValueError(f"a picture size must be between 1 and {MAX_SIDE}, not {size}")


def _clean(data: bytes, *, kind: PictureKind, size: int) -> CleanPicture:
    """Decode, clean and re-encode; it runs in a worker thread, never on the event loop."""
    said = _format_of(data)
    try:
        with warnings.catch_warnings():
            # A warning is not an exception a try/except can see: Pillow's bomb WARNING is made an error for this block, so a
            # crafted header is refused by the guard as well as by the explicit size check below.
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            picture = Image.open(BytesIO(data), formats=ALLOWED_FORMATS)
            try:
                _check_header(picture, said)
                picture.load()
                cleaned = _one_picture(picture, size)
            finally:
                picture.close()
    except PictureRefused:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
    ):
        # Whatever the library makes of a cut, garbage or crafted file, it is one refusal sentence, never a 500.
        raise PictureRefused() from None
    return CleanPicture(id=_new_id(kind), jpeg=_as_jpeg(cleaned), width=size, height=size)


def _format_of(data: bytes) -> str:
    """The type from the bytes alone: a Content-Type, a filename or a form field is never trusted (there is no name here)."""
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    raise PictureRefused()


def _check_header(picture: Image.Image, said: str) -> None:
    """The header only, before any pixel is decoded: the reader Pillow chose must be the one the bytes said, the picture must be
    still, and it must be small enough to decode."""
    reader = picture.format
    if said == "JPEG" and reader == "MPO":
        # A phone camera's JPEG often carries a second picture (depth, HDR) and Pillow then names it MPO. It is
        # the same JPEG reader, and only the first picture is ever decoded: nothing here seeks another frame.
        reader = "JPEG"
    if reader != said:
        raise PictureRefused()
    if said != "JPEG" and getattr(picture, "n_frames", 1) != 1:
        raise PictureRefused()
    width, height = picture.size
    if width < 1 or height < 1 or width > MAX_SIDE or height > MAX_SIDE or width * height > MAX_PIXELS:
        raise PictureRefused()


def _one_picture(picture: Image.Image, size: int) -> Image.Image:
    """One clean RGB picture of `size` x `size`, in the order the plans fix."""
    colours = _to_srgb(_upright(picture))
    square = _centre_square(_flatten(colours))
    return square.resize((size, size), Image.Resampling.LANCZOS)


def _upright(picture: Image.Image) -> Image.Image:
    """The way a person sees it: the EXIF orientation is applied. The copy is made only when there is an orientation to apply."""
    if picture.getexif().get(0x0112, 1) == 1:
        return picture
    return ImageOps.exif_transpose(picture)


def _to_srgb(picture: Image.Image) -> Image.Image:
    """The colours as sRGB: an embedded profile is APPLIED to the pixels before it is dropped (a Display P3 photo keeps its look).

    A profile the library cannot apply (a malformed one, or one whose colour space does not match the picture) falls back to the
    pixels as they are: the profile is dropped either way, and a picture is never refused for its profile.
    """
    if picture.mode in ("P", "PA"):
        # A palette is an index, not a colour: look at the colours before asking a colour profile about them.
        picture = picture.convert("RGBA" if picture.mode == "PA" or "transparency" in picture.info else "RGB")
    elif picture.mode == "1":
        picture = picture.convert("L")
    profile = picture.info.get("icc_profile")
    if not profile:
        return picture
    converted: Image.Image | None = None
    try:
        source = ImageCms.getOpenProfile(BytesIO(profile))
        target = ImageCms.createProfile("sRGB")
        output = "RGBA" if picture.mode in ("RGBA", "LA") else "RGB"
        converted = ImageCms.profileToProfile(picture, source, target, outputMode=output)
    except (ImageCms.PyCMSError, OSError, ValueError, TypeError):
        converted = None
    picture.info.pop("icc_profile", None)
    return converted if converted is not None else picture


def _flatten(picture: Image.Image) -> Image.Image:
    """Opaque RGB: transparency is composited onto [BACKGROUND] (RGBA, LA, or a palette with transparency), a wide integer
    (16-bit) picture is scaled down to 8 bits, and everything else is converted."""
    mode = picture.mode
    if mode in ("P", "PA"):
        picture = picture.convert("RGBA" if mode == "PA" or "transparency" in picture.info else "RGB")
        mode = picture.mode
    if mode in ("RGBA", "LA"):
        see_through = picture.convert("RGBA")
        ground = Image.new("RGBA", see_through.size, (*BACKGROUND, 255))
        return Image.alpha_composite(ground, see_through).convert("RGB")
    if mode in ("I", "I;16"):
        # 16 bits to 8 by scaling, not by clipping: convert("L") alone would turn every value over 255 white.
        return picture.convert("I").point(lambda value: value / 256).convert("L").convert("RGB")
    if mode == "RGB":
        return picture
    return picture.convert("RGB")


def _centre_square(picture: Image.Image) -> Image.Image:
    """The biggest centred square: the middle of a wide or tall picture is kept, nothing is stretched."""
    width, height = picture.size
    if width == height:
        return picture
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    return picture.crop((left, top, left + side, top + side))


def _as_jpeg(picture: Image.Image) -> bytes:
    """Re-encode into a fresh buffer: no EXIF, GPS, ICC, comment or XMP is passed, so none can survive."""
    picture.info.clear()
    out = BytesIO()
    picture.save(out, format="JPEG", quality=85, optimize=True)
    return out.getvalue()


def _new_id(kind: PictureKind) -> str:
    """A random id, stored beside the picture: never a hash of the bytes (two people with one picture would share an id, and
    anybody who can reproduce the cleaned picture could ask whether somebody has it)."""
    return kind.value + secrets.token_hex(16)
