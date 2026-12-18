"""Run fugleramme on 127.0.0.1:8081 and let only allowed addresses reach it.

fugleramme has no password here (Home Assistant's login guards the admin page
through Ingress), so anything that can connect could change its settings. This
gate listens on 0.0.0.0:8080 and:

- passes bytes both ways, unread, for connections from GATE_ALLOW (default:
  the Ingress proxy and the container itself);
- serves only GET or HEAD of the paths in OPEN_PATHS to the host's address on
  the Supervisor network, 172.30.32.1. Home Assistant Core connects from it,
  but so do apps with host networking and processes on the host, so it never
  reaches the admin page or anything that changes settings;
- closes connections from anywhere else at once.

Refusals are logged once an hour per address. If fugleramme exits, the gate
exits non-zero, so the app never looks up while it cannot answer.
"""

import asyncio
import os
import signal
import sys
import time
from urllib.parse import urlparse

LISTEN_PORT = 8080
TARGET = ("127.0.0.1", 8081)
DEFAULT_ALLOW = "172.30.32.2,127.0.0.1"
ALLOW = {a.strip() for a in os.environ.get("GATE_ALLOW", DEFAULT_ALLOW).split(",") if a.strip()}
READ_ONLY = {"172.30.32.1"}
# What fugleramme serves to strangers even with a password set (everything
# outside its server.py GATED set, less the admin page's own static files),
# plus /preview.png. Review against GATED whenever the pinned commit moves.
OPEN_PATHS = {
    "/",
    "/index.html",
    "/plain",
    "/state",
    "/info",
    "/collage.png",
    "/frame.png",
    "/frame.e6",
    "/paper.png",
    "/title.ttf",
    "/favicon.png",
    "/icon-512.png",
    "/apple-touch-icon.png",
    "/manifest.webmanifest",
    "/health",
    "/preview.png",
}
HEAD_TIMEOUT = 10
LOG_EVERY = 3600

FRAME = [
    "fugleramme-frame",
    "--host", TARGET[0],
    "--port", str(TARGET[1]),
    "--config", "/data/fugleramme/settings.json",
    "--output", "/data/fugleramme/frame.png",
]

_refused_at: dict[str, float] = {}


def log(msg: str) -> None:
    print(f"gate: {msg}", file=sys.stderr, flush=True)


async def pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
        if writer.can_write_eof():
            writer.write_eof()
    except (ConnectionError, OSError):
        pass


def request_line(head: bytes) -> str:
    """The request line as fugleramme's http.server handler reads it."""
    return head.split(b"\n", 1)[0].rstrip(b"\r\n").decode("latin-1")


def open_request(head: bytes) -> bool:
    """True if the request line is a GET or HEAD of a path in OPEN_PATHS,
    split and routed the way fugleramme's http.server handler does it."""
    words = request_line(head).split()
    if len(words) != 3:
        return False
    method, target, _version = words
    return method in ("GET", "HEAD") and target.startswith("/") and urlparse(target).path in OPEN_PATHS


def refuse(host: str, why: str) -> None:
    now = time.monotonic()
    if now - _refused_at.get(host, -LOG_EVERY) >= LOG_EVERY:
        _refused_at[host] = now
        log(f"refused {host} ({why}; logged once an hour)")


async def handle(client_r: asyncio.StreamReader, client_w: asyncio.StreamWriter) -> None:
    peer = client_w.get_extra_info("peername")
    host = peer[0] if peer else "?"
    if host in ALLOW:
        head = b""
    elif host in READ_ONLY:
        try:
            head = await asyncio.wait_for(client_r.readuntil(b"\r\n\r\n"), HEAD_TIMEOUT)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, TimeoutError, OSError):
            client_w.close()
            return
        if not open_request(head):
            refuse(host, f"{request_line(head)[:200]!r}: read-only address")
            client_w.write(b"HTTP/1.0 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            client_w.close()
            return
    else:
        refuse(host, "not in GATE_ALLOW")
        client_w.close()
        return
    try:
        up_r, up_w = await asyncio.open_connection(*TARGET)
    except OSError:
        client_w.close()
        return
    if head:
        # One checked request, then end of input: nothing else the client sends
        # reaches fugleramme on this connection.
        up_w.write(head)
        up_w.write_eof()
        await pipe(up_r, client_w)
    else:
        await asyncio.gather(pipe(client_r, up_w), pipe(up_r, client_w))
    for w in (up_w, client_w):
        w.close()


async def main() -> int:
    log(f"allowing {', '.join(sorted(ALLOW))}; read-only for {', '.join(sorted(READ_ONLY))}")
    child = await asyncio.create_subprocess_exec(*FRAME)
    stopping = False

    def stop(signum: int) -> None:
        nonlocal stopping
        stopping = True
        if child.returncode is None:
            child.send_signal(signum)

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop, sig)

    try:
        server = await asyncio.start_server(handle, "0.0.0.0", LISTEN_PORT)
    except OSError as err:
        log(f"cannot listen on {LISTEN_PORT}: {err}")
        child.terminate()
        await child.wait()
        return 1

    rc = await child.wait()
    server.close()
    if stopping:
        return 0
    log(f"fugleramme exited ({rc}); stopping")
    if rc == 0:
        return 1
    return 128 - rc if rc < 0 else rc


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
