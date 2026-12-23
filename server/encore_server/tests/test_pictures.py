"""The shared picture-cleaning module: untrusted bytes in, one small clean JPEG out.

Every test is named after what it proves, not after the function it calls. The module has no route and stores nothing, so these tests
are its whole specification.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import struct
import subprocess
import sys
import textwrap
import zlib
from fractions import Fraction
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageCms, ImageFile

from encore_server import pictures
from encore_server.pictures import CleanPicture, PictureKind, PictureRefused


def encoded(picture: Image.Image, image_format: str = "PNG", **options: Any) -> bytes:
    out = BytesIO()
    picture.save(out, image_format, **options)
    return out.getvalue()


def solid(width: int, height: int, colour: tuple[int, ...] = (200, 30, 30), mode: str = "RGB") -> Image.Image:
    return Image.new(mode, (width, height), colour)


def clean(data: bytes, *, kind: PictureKind = PictureKind.PLAYLIST, size: int = 64) -> CleanPicture:
    """The real entry point, run on a private loop (as the server's one loop would run it)."""
    return asyncio.run(pictures.clean_picture(data, kind=kind, size=size))


def read_jpeg(result: CleanPicture) -> Image.Image:
    assert result.jpeg.startswith(b"\xff\xd8")
    return Image.open(BytesIO(result.jpeg))


def png_header(width: int, height: int) -> bytes:
    """A PNG with only a header saying this size and no picture data: it is refused from the header alone, or it fails to decode."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IEND", b"")


def jpeg_markers(data: bytes) -> set[int]:
    """The JPEG marker segments before the picture data (APP1 is EXIF or XMP, APP2 is ICC, COM is a comment)."""
    markers: set[int] = set()
    at = 2
    while at + 4 <= len(data) and data[at] == 0xFF:
        marker = data[at + 1]
        if marker in (0xDA, 0xD9):
            break
        length = struct.unpack(">H", data[at + 2 : at + 4])[0]
        markers.add(marker)
        at += 2 + length
    return markers


def with_xmp(jpeg: bytes, xmp: bytes) -> bytes:
    """A JPEG as a camera writes it: an APP1 segment after the start-of-image marker."""
    payload = b"http://ns.adobe.com/xap/1.0/\x00" + xmp
    return jpeg[:2] + b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload + jpeg[2:]


def not_srgb_profile() -> bytes:
    """A valid RGB colour profile that is not sRGB: sRGB's own with the red and green primaries swapped, so a red pixel is
    converted to green. A profile that is merely dropped would leave it red."""
    profile = ImageCms.createProfile("sRGB")
    tobytes = getattr(profile, "tobytes", None)
    raw: bytes = tobytes() if tobytes is not None else ImageCms.ImageCmsProfile(profile).tobytes()
    count = struct.unpack(">I", raw[128:132])[0]
    tags = {
        raw[132 + index * 12 : 136 + index * 12]: struct.unpack(">II", raw[136 + index * 12 : 144 + index * 12])
        for index in range(count)
    }
    swapped = bytearray(raw)
    (red_at, red_length), (green_at, green_length) = tags[b"rXYZ"], tags[b"gXYZ"]
    assert red_length == green_length
    swapped[red_at : red_at + red_length] = raw[green_at : green_at + green_length]
    swapped[green_at : green_at + green_length] = raw[red_at : red_at + red_length]
    return bytes(swapped)


def test_each_of_the_three_types_is_accepted_from_its_bytes() -> None:
    for image_format in ("JPEG", "PNG", "WEBP"):
        result = clean(encoded(solid(40, 24), image_format))
        assert result.width == result.height == 64
        assert read_jpeg(result).format == "JPEG"


def test_the_type_comes_from_the_bytes_alone() -> None:
    for not_one in (
        b"this is a text file, whatever it is called",
        b"\xff\xd8\xff" + b"starts like a JPEG and is not one",
        b"RIFF\x00\x00\x00\x00WAVEfmt ",
        encoded(solid(8, 8), "BMP"),
        encoded(solid(8, 8), "GIF"),
        encoded(solid(8, 8), "TIFF"),
    ):
        with pytest.raises(PictureRefused) as refused:
            clean(not_one)
        assert refused.value.sentence == pictures.NOT_A_PICTURE


def test_no_other_pillow_reader_is_reachable(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[Any] = []
    real_open = Image.open

    def watched(fp: Any, mode: str = "r", formats: Any = None) -> Image.Image:
        asked.append(formats)
        return real_open(fp, mode, formats)

    monkeypatch.setattr(Image, "open", watched)
    clean(encoded(solid(8, 8)))
    assert asked == [("JPEG", "PNG", "WEBP")]


def test_an_upload_of_exactly_4_mib_is_accepted_and_one_byte_more_is_refused() -> None:
    png = encoded(solid(16, 16))
    at_the_limit = png + b"\x00" * (pictures.MAX_UPLOAD_BYTES - len(png))
    assert len(at_the_limit) == pictures.MAX_UPLOAD_BYTES
    assert clean(at_the_limit).width == 64

    with pytest.raises(PictureRefused) as refused:
        clean(at_the_limit + b"\x00")
    assert refused.value.sentence == pictures.TOO_BIG


def test_a_huge_header_is_refused_before_a_pixel_is_decoded(monkeypatch: pytest.MonkeyPatch) -> None:
    decoded: list[tuple[int, int]] = []
    real_load = ImageFile.ImageFile.load

    def watched(self: ImageFile.ImageFile) -> None:
        decoded.append(self.size)
        real_load(self)

    monkeypatch.setattr(ImageFile.ImageFile, "load", watched)
    # A header far over the bomb threshold (Pillow's own guard refuses it too).
    with pytest.raises(PictureRefused):
        clean(png_header(20_000, 20_000))
    # A real picture whose side is over 4096 and which is far under the bomb threshold: only the explicit side check refuses it.
    with pytest.raises(PictureRefused):
        clean(encoded(solid(5000, 100)))
    # Many pixels but a small side (16,000,000 is the limit: this is one over it, in a thin strip).
    with pytest.raises(PictureRefused):
        clean(png_header(4096, 3907))
    assert decoded == [], "the header is checked before the picture is decoded"


def test_the_bomb_guard_is_set_to_the_same_limit_as_this_module() -> None:
    assert Image.MAX_IMAGE_PIXELS == pictures.MAX_PIXELS
    assert ImageFile.LOAD_TRUNCATED_IMAGES is False


def test_an_animated_picture_is_refused_with_the_same_one_sentence() -> None:
    frames = [solid(16, 16, (255, 0, 0)), solid(16, 16, (0, 0, 255))]
    out = BytesIO()
    frames[0].save(out, "WEBP", save_all=True, append_images=frames[1:], duration=100)

    with pytest.raises(PictureRefused) as refused:
        clean(out.getvalue())
    assert type(refused.value) is PictureRefused
    assert refused.value.sentence == pictures.NOT_A_PICTURE


def test_a_phone_mpo_photo_is_kept_as_its_first_picture() -> None:
    """A camera JPEG often carries a second picture (depth, HDR) and Pillow names that file MPO: it is a real photo."""
    main = solid(64, 48, (10, 20, 30))
    main.paste((250, 0, 0), (0, 0, 32, 48))
    out = BytesIO()
    main.save(out, "MPO", save_all=True, append_images=[solid(64, 48, (0, 250, 0))])
    mpo = out.getvalue()
    with Image.open(BytesIO(mpo)) as probe:
        assert probe.format == "MPO" and probe.n_frames == 2, "the file really is a multi-picture JPEG"

    picture = read_jpeg(clean(mpo)).convert("RGB")
    assert picture.getpixel((8, 8))[0] > picture.getpixel((56, 8))[0], "the first (main) picture is kept"


def test_a_cut_or_garbage_file_is_refused_without_a_crash() -> None:
    whole_jpeg = encoded(solid(64, 64), "JPEG")
    whole_png = encoded(solid(64, 64))
    for cut in (whole_jpeg[: len(whole_jpeg) // 2], whole_jpeg[:-2], whole_png[: len(whole_png) // 2]):
        with pytest.raises(PictureRefused):
            clean(cut)


def test_a_photo_is_turned_upright_by_its_exif_orientation() -> None:
    photo = solid(100, 100, (0, 0, 255))
    photo.paste((255, 0, 0), (0, 0, 50, 100))  # red left half, blue right half
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees clockwise to show it
    data = encoded(photo, "JPEG", exif=exif.tobytes())

    upright = read_jpeg(clean(data)).convert("RGB")
    top = upright.getpixel((32, 8))
    bottom = upright.getpixel((32, 56))
    assert top[0] > 150 and top[2] < 100, "the red half stands on top after the rotation"
    assert bottom[2] > 150 and bottom[0] < 100, "the blue half stands below"


def test_the_colours_are_converted_to_srgb_before_the_profile_is_dropped() -> None:
    red = encoded(solid(32, 32, (255, 0, 0)), "PNG", icc_profile=not_srgb_profile())
    converted = read_jpeg(clean(red)).convert("RGB").getpixel((16, 16))
    assert converted[1] > 150 and converted[0] < 100, "red became green through the profile"

    plain = read_jpeg(clean(encoded(solid(32, 32, (255, 0, 0))))).convert("RGB").getpixel((16, 16))
    assert plain[0] > 150 and plain[1] < 100, "with no profile the red stays red"


@pytest.mark.parametrize("shape", ["rgba", "la", "palette"])
def test_transparency_is_flattened_onto_the_apps_dark_background(shape: str) -> None:
    if shape == "rgba":
        picture = solid(32, 32, (255, 0, 0, 0), mode="RGBA")
    elif shape == "la":
        picture = solid(32, 32, (255, 0), mode="LA")
    else:
        picture = Image.new("P", (32, 32), 0)
        picture.putpalette([255, 0, 0] * 256)
        picture.info["transparency"] = 0

    pixel = read_jpeg(clean(encoded(picture))).convert("RGB").getpixel((16, 16))
    for got, wanted in zip(pixel, pictures.BACKGROUND, strict=True):
        assert abs(got - wanted) <= 6, f"transparent {shape} became {pixel}, not the app's dark background"


def test_a_cmyk_picture_is_converted_to_rgb() -> None:
    cmyk = encoded(solid(32, 32, (0, 255, 255, 0), mode="CMYK"), "JPEG")
    out = read_jpeg(clean(cmyk))
    assert out.mode == "RGB"
    pixel = out.getpixel((32, 32))
    assert pixel[0] > 200 and pixel[1] < 60 and pixel[2] < 60, f"cyan and yellow ink is red, not {pixel}"


def test_a_16_bit_picture_is_scaled_not_clipped() -> None:
    sixteen = encoded(solid(16, 16, 40000, mode="I;16"))
    out = read_jpeg(clean(sixteen)).convert("L")
    value = out.getpixel((16, 16))
    assert 140 <= value <= 170, f"40000 of 65535 is about 156, not {value} (255 would be a clip)"


def test_a_picture_is_centre_cropped_to_a_square() -> None:
    wide = solid(90, 30, (0, 128, 0))
    wide.paste((255, 0, 0), (0, 0, 30, 30))
    wide.paste((0, 0, 255), (60, 0, 90, 30))

    out = read_jpeg(clean(encoded(wide), size=48)).convert("RGB")
    assert out.size == (48, 48)
    middle = out.getpixel((24, 24))
    assert middle[1] > 100 and middle[0] < 60 and middle[2] < 60, f"the middle third is kept, not an edge: {middle}"


@pytest.mark.parametrize("size", [32, 512, 1024])
def test_the_output_is_one_jpeg_of_exactly_the_callers_size(size: int) -> None:
    result = clean(encoded(solid(40, 24)), size=size)
    assert (result.width, result.height) == (size, size)
    assert read_jpeg(result).size == (size, size)


def test_a_size_outside_the_limits_is_the_callers_error() -> None:
    png = encoded(solid(8, 8))
    for size in (0, -1, pictures.MAX_SIDE + 1):
        with pytest.raises(ValueError):
            clean(png, size=size)


def test_the_output_carries_no_exif_no_gps_no_icc_no_comment_and_no_xmp() -> None:
    exif = Image.Exif()
    exif[0x0112] = 1
    gps = exif.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = [Fraction(52), Fraction(30), Fraction(0)]
    source = encoded(solid(64, 64), "JPEG", exif=exif.tobytes(), icc_profile=not_srgb_profile(), comment=b"a comment")
    source = with_xmp(source, b"<x:xmpmeta xmlns:x='adobe:ns:meta/'></x:xmpmeta>")
    assert {0xE1, 0xE2, 0xFE} <= jpeg_markers(source), "the source really carries EXIF, XMP, ICC and a comment"

    result = clean(source)
    out = read_jpeg(result)
    assert "exif" not in out.info and "icc_profile" not in out.info and "comment" not in out.info and "xmp" not in out.info
    assert jpeg_markers(result.jpeg) & {0xE1, 0xE2, 0xFE} == set(), "no APP1, APP2 or COM segment survives"


def test_each_result_gets_a_new_random_id_never_a_hash_of_the_bytes() -> None:
    png = encoded(solid(16, 16))
    first, second = clean(png), clean(png)
    assert first.jpeg == second.jpeg, "the cleaning is deterministic"
    assert first.id != second.id, "the id is not"
    assert first.id.startswith("pc_") and len(first.id) == 3 + 32
    assert all(letter in "0123456789abcdef" for letter in first.id[3:])
    digest = hashlib.sha256(first.jpeg).hexdigest()
    assert first.id[3:] != digest[:32], "the id is not the content's hash"
    assert clean(png, kind=PictureKind.ACCOUNT).id.startswith("pp_")


def test_a_waiting_upload_does_not_take_a_worker_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    taken: list[int] = []
    release = asyncio.Event()

    async def fake_threadpool(func: Any, *args: Any, **kwargs: Any) -> CleanPicture:
        taken.append(1)
        await release.wait()
        return CleanPicture(id="pc_test", jpeg=b"", width=8, height=8)

    monkeypatch.setattr(pictures, "run_in_threadpool", fake_threadpool)
    png = encoded(solid(8, 8))

    async def scenario() -> None:
        tasks = [asyncio.create_task(pictures.clean_picture(png, kind=PictureKind.PLAYLIST, size=8)) for _ in range(3)]
        for _ in range(100):
            if len(taken) == 2:
                break
            await asyncio.sleep(0.01)
        assert len(taken) == 2, "the third upload waits for the shared limit, outside the thread pool"
        release.set()
        await asyncio.gather(*tasks)
        assert len(taken) == 3, "and it takes its turn once one is free"

    asyncio.run(scenario())


def test_a_cancelled_upload_keeps_its_place_until_its_worker_finishes(monkeypatch: pytest.MonkeyPatch) -> None:
    """A worker thread cannot be cancelled: after the caller is cancelled its decode still runs and still counts."""
    running = 0
    most = 0
    gate = asyncio.Event()
    workers: list[asyncio.Task] = []

    async def fake_threadpool(func: Any, *args: Any, **kwargs: Any) -> CleanPicture:
        nonlocal running, most
        running += 1
        most = max(most, running)

        async def work() -> CleanPicture:
            nonlocal running
            try:
                await gate.wait()
                return CleanPicture(id="pc_test", jpeg=b"", width=8, height=8)
            finally:
                running -= 1

        worker = asyncio.create_task(work())
        workers.append(worker)
        return await asyncio.shield(worker)

    monkeypatch.setattr(pictures, "run_in_threadpool", fake_threadpool)
    png = encoded(solid(8, 8))

    async def scenario() -> None:
        first = asyncio.create_task(pictures.clean_picture(png, kind=PictureKind.PLAYLIST, size=8))
        second = asyncio.create_task(pictures.clean_picture(png, kind=PictureKind.PLAYLIST, size=8))
        await asyncio.sleep(0.1)
        first.cancel()
        await asyncio.sleep(0.05)
        # Two more want a place, and the cancelled one's thread is still running.
        third = asyncio.create_task(pictures.clean_picture(png, kind=PictureKind.PLAYLIST, size=8))
        fourth = asyncio.create_task(pictures.clean_picture(png, kind=PictureKind.PLAYLIST, size=8))
        await asyncio.sleep(0.1)
        gate.set()
        await asyncio.gather(first, second, third, fourth, return_exceptions=True)
        await asyncio.gather(*workers)

    asyncio.run(scenario())
    assert most <= pictures.MAX_DECODES, f"{most} decodes ran at once: the cancelled one gave its place back early"


#: The most a 16 MP PNG may cost from start to finish, in MiB: the interpreter and Pillow at rest (about 40 MiB) plus the decoded
#: 16 MP picture (48 MiB as RGB) and its working copies. Measured 144.8 MiB on the test machine (Ubuntu 24.04, Python 3.12,
#: Pillow 13.0.0) and 114.4 MiB on the developer PC (Windows, Python 3.13). It is a bound on the whole child process, not a promise
#: about one allocation: one extra full 16 MP copy (48 MiB) goes over it, which is the regression it exists to catch.
PEAK_MIB = 176

_CHILD = textwrap.dedent(
    """
    import asyncio
    import json
    import sys

    from PIL import Image

    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        def peak() -> int:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
            counters = Counters()
            counters.cb = ctypes.sizeof(Counters)
            assert psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
            return counters.PeakWorkingSetSize

    else:
        if sys.platform == "linux":
            # VmHWM is the peak since exec. ru_maxrss would also count the pages a forked child shares
            # with pytest before exec, so the number would depend on whichever test ran before this one.
            def peak() -> int:
                with open("/proc/self/status", encoding="ascii") as status:
                    for line in status:
                        if line.startswith("VmHWM:"):
                            return int(line.split()[1]) * 1024  # KiB
                raise RuntimeError("no VmHWM in /proc/self/status")
        else:
            import resource

            def peak() -> int:
                return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    sys.path.insert(0, sys.argv[2])
    from encore_server import pictures

    with open(sys.argv[1], "rb") as source:
        data = source.read()
    result = asyncio.run(pictures.clean_picture(data, kind=pictures.PictureKind.PLAYLIST, size=1024))
    assert len(result.jpeg) > 1000
    print(json.dumps({"peak_mib": peak() / (1024 * 1024)}))
    """
)


def test_the_peak_memory_of_a_16_mp_png_stays_under_the_bound(tmp_path: Path) -> None:
    source = tmp_path / "16-megapixels.png"
    Image.new("RGB", (4000, 4000), (90, 120, 150)).save(source, "PNG")

    package_root = str(Path(pictures.__file__).resolve().parents[1])
    done = subprocess.run([sys.executable, "-c", _CHILD, str(source), package_root], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr
    peak = json.loads(done.stdout)["peak_mib"]
    print(f"peak {peak:.1f} MiB for a 16 MP PNG, bound {PEAK_MIB} MiB")
    assert peak < PEAK_MIB
