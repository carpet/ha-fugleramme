"""Tests for fugleramme/gate.py's admission rules. Standard library only.

Source addresses are loopback aliases (Linux routes all of 127.0.0.0/8):
127.0.0.1 stands in for full access, 127.0.0.2 for the pictures-only address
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

FULL, PICTURES, OTHER = "127.0.0.1", "127.0.0.2", "127.0.0.3"


class PictureRequestTest(unittest.TestCase):
    def test_admits_get_and_head_of_picture_paths(self):
        for head in (
            b"GET /preview.png HTTP/1.1\r\nHost: x\r\n\r\n",
            b"HEAD /preview.png HTTP/1.1\r\n\r\n",
            b"GET /preview.png?spotlight=true&primary_language=station HTTP/1.1\r\n\r\n",
            b"GET /health HTTP/1.0\r\n\r\n",
        ):
            with self.subTest(head=head):
                self.assertTrue(gate.picture_request(head))

    def test_refuses_everything_else(self):
        for head in (
            b"GET /admin HTTP/1.1\r\n\r\n",
            b"POST /preview.png HTTP/1.1\r\n\r\n",
            b"GET /preview.png/../admin HTTP/1.1\r\n\r\n",
            b"GET //preview.png HTTP/1.1\r\n\r\n",
            b"GET http://x/admin HTTP/1.1\r\n\r\n",
            b"GET /preview.png HTTP/1.1 extra\r\n\r\n",
            b"GET /preview.png\r\n\r\n",
            # http.server ends the request line at a bare LF.
            b"GET /admin HTTP/1.0\nX: GET /preview.png HTTP/1.0\r\n\r\n",
            b"GET /api/hassio_ingress/token/admin HTTP/1.1\r\n\r\n",
            b"",
        ):
            with self.subTest(head=head):
                self.assertFalse(gate.picture_request(head))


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
            ("PICTURES_ONLY", {PICTURES}),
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

    async def test_pictures_only_address_gets_pictures(self):
        reply = await self.send(PICTURES, b"GET /preview.png?spotlight=true HTTP/1.1\r\nHost: x\r\n\r\n")
        self.assertTrue(reply.endswith(b"\r\n\r\n/preview.png?spotlight=true"), reply)
        self.assertEqual(Upstream.seen, ["GET /preview.png?spotlight=true HTTP/1.1"])

    async def test_pictures_only_address_is_refused_the_admin_page(self):
        with mock.patch.object(gate, "log") as log:
            reply = await self.send(PICTURES, b"GET /admin HTTP/1.1\r\n\r\n")
        self.assertTrue(reply.startswith(b"HTTP/1.0 403"), reply)
        self.assertEqual(Upstream.seen, [])
        log.assert_called_once()

    async def test_a_second_request_on_a_pictures_connection_is_not_forwarded(self):
        reply = await self.send(
            PICTURES,
            b"GET /preview.png HTTP/1.1\r\n\r\nGET /admin HTTP/1.1\r\n\r\n",
        )
        self.assertNotIn(b"/admin", reply)
        self.assertEqual(Upstream.seen, ["GET /preview.png HTTP/1.1"])

    async def test_other_addresses_are_closed_whatever_they_claim(self):
        with mock.patch.object(gate, "log") as log:
            reply = await self.send(OTHER, b"GET /health HTTP/1.1\r\nX-Forwarded-For: 127.0.0.1\r\n\r\n")
        self.assertEqual(reply, b"")
        self.assertEqual(Upstream.seen, [])
        log.assert_called_once()


if __name__ == "__main__":
    unittest.main()
