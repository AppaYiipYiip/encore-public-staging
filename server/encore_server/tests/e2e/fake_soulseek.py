"""A stand-in for the Soulseek server, for `slskd_e2e.sh`: just enough of its sign-in for the real slskd, on a network with no route to anywhere.

Messages are `length, code, payload`, numbers little-endian, a string is its length and its bytes. What happens depends on the name:

* a name that starts with `taken` is refused as a wrong password, which is also what a name somebody else holds looks like;
* a name that starts with `kick` is signed in and then told that the account signed in elsewhere;
* anybody else is signed in. Nothing else is answered.
"""

from __future__ import annotations

import asyncio
import hashlib
import struct

LOGIN, KICKED = 1, 41


def text(value: str) -> bytes:
    raw = value.encode()
    return struct.pack("<I", len(raw)) + raw


def message(code: int, payload: bytes = b"") -> bytes:
    return struct.pack("<II", len(payload) + 4, code) + payload


def read_text(payload: bytes, at: int) -> tuple[str, int]:
    (size,) = struct.unpack_from("<I", payload, at)
    return payload[at + 4 : at + 4 + size].decode("utf-8", "replace"), at + 4 + size


async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while True:
            (size,) = struct.unpack("<I", await reader.readexactly(4))
            body = await reader.readexactly(size)
            (code,) = struct.unpack_from("<I", body)
            if code != LOGIN:
                continue
            name, at = read_text(body, 4)
            password, _ = read_text(body, at)
            print(f"sign-in: {name}", flush=True)
            if name.startswith("taken"):
                writer.write(message(LOGIN, b"\x00" + text("INVALIDPASS")))
                await writer.drain()
                return
            digest = hashlib.md5(password.encode()).hexdigest()  # noqa: S324 - what the protocol sends
            writer.write(message(LOGIN, b"\x01" + text("welcome") + bytes([2, 0, 0, 127]) + text(digest) + b"\x00"))
            await writer.drain()
            if name.startswith("kick"):
                await asyncio.sleep(4)
                writer.write(message(KICKED))
                await writer.drain()
                return
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        writer.close()


async def main() -> None:
    server = await asyncio.start_server(serve, "0.0.0.0", 2271)  # noqa: S104 - inside a network with no route out
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
