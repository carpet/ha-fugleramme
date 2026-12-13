"""Run fugleramme on 127.0.0.1:8081 and let only allowed addresses reach it.

fugleramme has no password here (Home Assistant's login guards the admin page
through Ingress), so anything that can connect could change its settings. This
gate listens on 0.0.0.0:8080 and passes bytes both ways, unread, for
connections from GATE_ALLOW only (default: Ingress, Home Assistant Core and
the container itself). Others are closed at once and logged once an hour per
address. If fugleramme exits, the gate exits non-zero, so the app never looks
up while it cannot answer.
"""

import asyncio
import os
import signal
import sys
import time

LISTEN_PORT = 8080
TARGET = ("127.0.0.1", 8081)
DEFAULT_ALLOW = "172.30.32.2,172.30.32.1,127.0.0.1"
ALLOW = {a.strip() for a in os.environ.get("GATE_ALLOW", DEFAULT_ALLOW).split(",") if a.strip()}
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


async def handle(client_r: asyncio.StreamReader, client_w: asyncio.StreamWriter) -> None:
    peer = client_w.get_extra_info("peername")
    host = peer[0] if peer else "?"
    if host not in ALLOW:
        now = time.monotonic()
        if now - _refused_at.get(host, -LOG_EVERY) >= LOG_EVERY:
            _refused_at[host] = now
            log(f"refused {host} (not in GATE_ALLOW; logged once an hour)")
        client_w.close()
        return
    try:
        up_r, up_w = await asyncio.open_connection(*TARGET)
    except OSError:
        client_w.close()
        return
    await asyncio.gather(pipe(client_r, up_w), pipe(up_r, client_w))
    for w in (up_w, client_w):
        w.close()


async def main() -> int:
    log(f"allowing {', '.join(sorted(ALLOW))}")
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
