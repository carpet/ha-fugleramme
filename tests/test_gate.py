"""Tests for fugleramme/gate.py's admission rules. Standard library only.

Source addresses are loopback aliases (Linux routes all of 127.0.0.0/8):
127.0.0.1 stands in for full access, 127.0.0.2 for the read-only address
and 127.0.0.3 for anything else.
"""

import asyncio
import importlib.util
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

GATE_PY = Path(__file__).resolve().parent.parent / "fugleramme" / "gate.py"
_spec = importlib.util.spec_from_file_location("gate", GATE_PY)
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

FULL, READ_ONLY, OTHER = "127.0.0.1", "127.0.0.2", "127.0.0.3"

# Upstream's routes at the pinned commit (fugleramme/web/server.py), split as
# the gate must split them for the read-only address.
OPEN = (
    "/", "/index.html", "/plain", "/state", "/info", "/collage.png", "/frame.png",
    "/frame.e6", "/paper.png", "/title.ttf", "/favicon.png", "/icon-512.png",
    "/apple-touch-icon.png", "/manifest.webmanifest", "/health", "/preview.png",
)
CLOSED = (
    # GATED in server.py, less /preview.png.
    "/admin", "/species", "/stations", "/update", "/detector", "/mat-test",
    "/admin/login", "/admin/logout",
    # The admin page's own static files: open upstream, of no use to Core.
    "/admin.css", "/admin/settings.js",
    # Not a route.
    "/nonexistent",
)


class OpenRequestTest(unittest.TestCase):
    def test_admits_get_and_head_of_open_routes(self):
        for path in OPEN:
            for method in ("GET", "HEAD"):
                head = f"{method} {path} HTTP/1.1\r\nHost: x\r\n\r\n".encode()
                with self.subTest(head=head):
                    self.assertTrue(gate.open_request(head))

    def test_admits_a_query_string(self):
        self.assertTrue(gate.open_request(b"GET /preview.png?spotlight=true&primary_language=station HTTP/1.1\r\n\r\n"))

    def test_refuses_closed_routes(self):
        for path in CLOSED:
            head = f"GET {path} HTTP/1.1\r\n\r\n".encode()
            with self.subTest(head=head):
                self.assertFalse(gate.open_request(head))

    def test_refuses_anything_but_get_and_head(self):
        for method in ("POST", "PUT", "DELETE", "OPTIONS", "get"):
            head = f"{method} /state HTTP/1.1\r\n\r\n".encode()
            with self.subTest(head=head):
                self.assertFalse(gate.open_request(head))

    def test_refuses_malformed_or_disguised_request_lines(self):
        for head in (
            b"GET /state/../admin HTTP/1.1\r\n\r\n",
            b"GET //state HTTP/1.1\r\n\r\n",
            b"GET http://x/admin HTTP/1.1\r\n\r\n",
            b"GET /state HTTP/1.1 extra\r\n\r\n",
            b"GET /state\r\n\r\n",
            # http.server ends the request line at a bare LF.
            b"GET /admin HTTP/1.0\nX: GET /state HTTP/1.0\r\n\r\n",
            b"GET /api/hassio_ingress/token/admin HTTP/1.1\r\n\r\n",
            b"",
        ):
            with self.subTest(head=head):
                self.assertFalse(gate.open_request(head))


class Upstream(BaseHTTPRequestHandler):
    """Records each request line and answers with its path. HTTP/1.1, so it
    would keep the connection open for a second request if it got one."""

    protocol_version = "HTTP/1.1"
    seen: list[str] = []

    def do_GET(self):
        Upstream.seen.append(self.requestline)
        body = self.path.encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class GateTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        Upstream.seen = []
        self.upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
        threading.Thread(target=self.upstream.serve_forever, daemon=True).start()
        self.addCleanup(self.upstream.server_close)
        self.addCleanup(self.upstream.shutdown)
        for name, value in (
            ("TARGET", self.upstream.server_address),
            ("ALLOW", {FULL}),
            ("READ_ONLY", {READ_ONLY}),
            ("_refused_at", {}),
        ):
            patcher = mock.patch.object(gate, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    async def asyncSetUp(self):
        self.server = await asyncio.start_server(gate.handle, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def asyncTearDown(self):
        self.server.close()
        await self.server.wait_closed()

    async def send(self, source: str, data: bytes) -> bytes:
        """The reply, or b"" if the gate closed or reset the connection."""
        r, w = await asyncio.open_connection("127.0.0.1", self.port, local_addr=(source, 0))
        try:
            w.write(data)
            await w.drain()
            return await asyncio.wait_for(r.read(), 5)
        except ConnectionResetError:
            return b""
        finally:
            w.close()

    async def test_full_access_reaches_the_admin_page(self):
        reply = await self.send(FULL, b"GET /admin HTTP/1.1\r\nConnection: close\r\n\r\n")
        self.assertTrue(reply.endswith(b"\r\n\r\n/admin"), reply)
        self.assertEqual(Upstream.seen, ["GET /admin HTTP/1.1"])

    async def test_read_only_address_gets_open_routes(self):
        for request, line, body in (
            (b"GET /preview.png?spotlight=true HTTP/1.1\r\nHost: x\r\n\r\n",
             "GET /preview.png?spotlight=true HTTP/1.1", b"/preview.png?spotlight=true"),
            (b"GET /state HTTP/1.1\r\nHost: x\r\n\r\n", "GET /state HTTP/1.1", b"/state"),
        ):
            with self.subTest(line=line):
                Upstream.seen = []
                reply = await self.send(READ_ONLY, request)
                self.assertTrue(reply.endswith(b"\r\n\r\n" + body), reply)
                self.assertEqual(Upstream.seen, [line])

    async def test_read_only_address_is_refused_the_admin_page_and_the_log_names_it(self):
        with mock.patch.object(gate, "log") as log:
            reply = await self.send(READ_ONLY, b"GET /admin HTTP/1.1\r\n\r\n")
        self.assertTrue(reply.startswith(b"HTTP/1.0 403"), reply)
        self.assertEqual(Upstream.seen, [])
        log.assert_called_once_with(
            "refused 127.0.0.2 ('GET /admin HTTP/1.1': read-only address; logged once an hour)"
        )

    async def test_a_second_request_on_a_read_only_connection_is_not_forwarded(self):
        reply = await self.send(
            READ_ONLY,
            b"GET /state HTTP/1.1\r\n\r\nGET /admin HTTP/1.1\r\n\r\n",
        )
        self.assertNotIn(b"/admin", reply)
        self.assertEqual(Upstream.seen, ["GET /state HTTP/1.1"])

    async def test_other_addresses_are_closed_whatever_they_claim(self):
        with mock.patch.object(gate, "log") as log:
            reply = await self.send(OTHER, b"GET /health HTTP/1.1\r\nX-Forwarded-For: 127.0.0.1\r\n\r\n")
        self.assertEqual(reply, b"")
        self.assertEqual(Upstream.seen, [])
        log.assert_called_once()


if __name__ == "__main__":
    unittest.main()
