"""Publish the local Encore server through DNS-SD (docs/11 ADR-R40)."""

from __future__ import annotations

import json
import logging
import os
import signal
import socket
import time
from collections.abc import Callable
from typing import cast
from urllib.request import urlopen

from zeroconf import ServiceInfo, Zeroconf

log = logging.getLogger("encore_server.discovery")
SERVICE_TYPE = "_encore._tcp.local."
API_VERSION = "1"


def _add_address(found: list[bytes], ip: str) -> None:
    if ip.startswith("127.") or ip in {"0.0.0.0", ""}:
        return
    packed = socket.inet_aton(ip)
    if packed not in found:
        found.append(packed)


def _lan_addresses() -> list[bytes]:
    """IPv4 addresses a phone on this network could use. The TXT record names none of them."""
    found: list[bytes] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            # UDP connect chooses the source address of the default route and sends nothing.
            probe.connect(("192.0.2.1", 9))
            _add_address(found, probe.getsockname()[0])
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            host = info[4][0]
            if isinstance(host, str):
                _add_address(found, host)
    except OSError:
        pass
    if not found:
        raise OSError("This computer has no local network address to announce")
    return found


def _info(port: int, name: str, get: Callable[[str], bytes] | None = None) -> ServiceInfo:
    """Read the public server identity and build a minimal local announcement."""
    read = get or _read_url
    body = json.loads(read(f"http://127.0.0.1:{port}/encore/api/v1/info"))
    identity = body.get("data", body) if isinstance(body, dict) else {}
    if not isinstance(identity, dict):
        raise ValueError("The server has no identity key yet")
    server_id = identity.get("serverId")
    if not isinstance(server_id, str) or not server_id:
        raise ValueError("The server has no identity key yet")
    host = f"encore-{server_id[:12].lower()}.local."
    display = name.strip() or "My music server"
    return ServiceInfo(
        SERVICE_TYPE,
        f"{display}.{SERVICE_TYPE}",
        addresses=_lan_addresses(),
        port=port,
        properties={b"id": server_id.encode(), b"name": display.encode(), b"api": API_VERSION.encode()},
        server=host,
    )


def _read_url(url: str) -> bytes:
    with urlopen(url, timeout=3) as response:  # noqa: S310 - fixed loopback URL above
        return cast(bytes, response.read(64 * 1024))


def publish(port: int, name: str) -> None:
    """Announce on the host network until stopped; no TCP/HTTP listener is opened."""
    stopping = False

    def stop(_signum: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    info: ServiceInfo | None = None
    while not stopping and info is None:
        try:
            info = _info(port, name)
        except (OSError, ValueError, json.JSONDecodeError):
            log.info("Encore local discovery is waiting for the server to start")
            time.sleep(2)
    if stopping or info is None:
        return
    with Zeroconf() as zeroconf:
        zeroconf.register_service(info)
        log.info("Encore local discovery is announcing on this network")
        while not stopping:
            time.sleep(1)
        zeroconf.unregister_service(info)


def main() -> None:
    publish(int(os.environ.get("ENCORE_PORT", "4533")), os.environ.get("ENCORE_SERVER_NAME", "My music server"))


if __name__ == "__main__":
    main()
