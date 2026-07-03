from __future__ import annotations

import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scopebench_mcp.webcontrol import HTTPProbeResponse, probe_webcontrol


class WebControlProbeTests(unittest.TestCase):
    def test_default_http_client_probes_root_and_bounds_response(self) -> None:
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                requests.append((self.command, self.path))
                body = (
                    b"<html><title>RIGOL WebControl</title>"
                    b"<a href='control.html'>Control</a>"
                    + b"x" * 70_000
                )
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args) -> None:
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            result = probe_webcontrol(
                host="127.0.0.1",
                web_port=server.server_address[1],
            )
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertEqual(requests, [("GET", "/")])
        self.assertTrue(result["reachable"])
        self.assertTrue(result["webcontrol_detected"])
        self.assertTrue(result["body_truncated"])
        self.assertEqual(result["body_bytes_read"], 65_536)

    def test_detects_rigol_webcontrol_page_and_control_link(self) -> None:
        def fake_get(
            host: str,
            port: int,
            path: str,
            timeout_s: float,
            max_body_bytes: int,
        ) -> HTTPProbeResponse:
            self.assertEqual(host, "192.0.2.10")
            self.assertEqual(port, 8080)
            self.assertEqual(path, "/")
            self.assertEqual(timeout_s, 2.5)
            self.assertEqual(max_body_bytes, 65_536)
            return HTTPProbeResponse(
                status=200,
                reason="OK",
                headers={"content-type": "text/html; charset=utf-8"},
                body=(
                    b"<html><head><title>RIGOL Web Control</title></head>"
                    b"<body><a href='/control.html'>WebControl</a></body></html>"
                ),
                truncated=False,
            )

        result = probe_webcontrol(
            host="192.0.2.10",
            web_port=8080,
            timeout_ms=2500,
            http_get=fake_get,
        )

        self.assertTrue(result["reachable"])
        self.assertTrue(result["vendor_detected"])
        self.assertTrue(result["webcontrol_detected"])
        self.assertTrue(result["read_only"])
        self.assertEqual(result["http_status"], 200)
        self.assertEqual(result["page_title"], "RIGOL Web Control")
        self.assertEqual(
            result["control_page_url"],
            "http://192.0.2.10:8080/control.html",
        )
        self.assertIn("control page link", result["evidence"])

    def test_reachable_generic_page_is_not_reported_as_webcontrol(self) -> None:
        result = probe_webcontrol(
            host="example.test",
            http_get=lambda *args: HTTPProbeResponse(
                status=200,
                reason="OK",
                headers={"content-type": "text/html"},
                body=b"<html><title>Generic device</title><body>Hello</body></html>",
                truncated=False,
            ),
        )

        self.assertTrue(result["reachable"])
        self.assertFalse(result["vendor_detected"])
        self.assertFalse(result["webcontrol_detected"])
        self.assertIsNone(result["control_page_url"])

    def test_connection_failure_returns_structured_status(self) -> None:
        def failing_get(*args) -> HTTPProbeResponse:
            raise OSError("connection refused")

        result = probe_webcontrol(host="192.0.2.20", http_get=failing_get)

        self.assertFalse(result["reachable"])
        self.assertFalse(result["webcontrol_detected"])
        self.assertIn("connection refused", result["error"])
        self.assertEqual(result["url"], "http://192.0.2.20/")

    def test_rejects_unsafe_or_invalid_target_values(self) -> None:
        with self.assertRaisesRegex(ValueError, "host"):
            probe_webcontrol(host="http://192.0.2.10")
        with self.assertRaisesRegex(ValueError, "web_port"):
            probe_webcontrol(host="192.0.2.10", web_port=0)
        with self.assertRaisesRegex(ValueError, "timeout_ms"):
            probe_webcontrol(host="192.0.2.10", timeout_ms=0)


if __name__ == "__main__":
    unittest.main()
