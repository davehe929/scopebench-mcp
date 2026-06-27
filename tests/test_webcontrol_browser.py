from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scope_mcp.tool_handlers import scope_webcontrol_capture
from scope_mcp.webcontrol_browser import BrowserPanelCapture


class WebControlBrowserTests(unittest.TestCase):
    def test_capture_discovers_panel_and_writes_evidence(self) -> None:
        probe_calls = []
        capture_calls = []

        def probe(*, host: str, web_port: int, timeout_ms: int) -> dict:
            probe_calls.append((host, web_port, timeout_ms))
            return {
                "transport": "lan",
                "host": host,
                "web_port": web_port,
                "url": f"http://{host}/",
                "reachable": True,
                "webcontrol_detected": True,
                "control_page_url": f"http://{host}/control.html",
                "read_only": True,
            }

        def capture(
            *,
            url: str,
            timeout_ms: int,
            settle_ms: int,
            browser_channel: str,
        ) -> BrowserPanelCapture:
            capture_calls.append((url, timeout_ms, settle_ms, browser_channel))
            return BrowserPanelCapture(
                image=b"\x89PNG\r\n\x1a\nFAKE",
                page_url=url,
                page_title="",
                selector="#pic",
                width=1024,
                height=600,
                browser_channel=browser_channel,
                decoded_packets=42,
                keyframes_observed=1,
            )

        with tempfile.TemporaryDirectory() as temp_dir:
            result = scope_webcontrol_capture(
                host="192.0.2.10",
                web_port=80,
                timeout_ms=12_000,
                settle_ms=1500,
                browser_channel="msedge",
                captures_dir=temp_dir,
                capture_name="webcontrol_test",
                webcontrol_probe=probe,
                browser_capture=capture,
            )

            panel_path = Path(result["files"]["remote_panel_image"])
            metadata_path = Path(result["files"]["metadata"])
            self.assertEqual(panel_path.read_bytes(), b"\x89PNG\r\n\x1a\nFAKE")
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

        self.assertEqual(probe_calls, [("192.0.2.10", 80, 12_000)])
        self.assertEqual(
            capture_calls,
            [("http://192.0.2.10/control.html", 12_000, 1500, "msedge")],
        )
        self.assertEqual(result["panel"]["width"], 1024)
        self.assertEqual(result["panel"]["height"], 600)
        self.assertEqual(result["panel"]["decoded_packets"], 42)
        self.assertEqual(result["panel"]["keyframes_observed"], 1)
        self.assertTrue(result["read_only"])
        self.assertEqual(metadata["source"]["control_page_url"], result["page_url"])
        self.assertEqual(metadata["remote_panel"]["selector"], "#pic")
        self.assertEqual(metadata["remote_panel"]["decoded_packets"], 42)
        self.assertEqual(metadata["remote_panel"]["keyframes_observed"], 1)
        self.assertTrue(metadata["read_only"])

    def test_capture_rejects_page_without_webcontrol_evidence(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "WebControl"):
            scope_webcontrol_capture(
                host="192.0.2.10",
                webcontrol_probe=lambda **kwargs: {
                    "reachable": True,
                    "webcontrol_detected": False,
                    "control_page_url": None,
                },
                browser_capture=lambda **kwargs: self.fail("capture should not run"),
            )

    def test_capture_validates_settle_time_before_browser_launch(self) -> None:
        with self.assertRaisesRegex(ValueError, "settle_ms"):
            scope_webcontrol_capture(host="192.0.2.10", settle_ms=-1)

    def test_capture_validates_browser_channel_before_probe(self) -> None:
        with self.assertRaisesRegex(ValueError, "browser_channel"):
            scope_webcontrol_capture(
                host="192.0.2.10",
                browser_channel="unknown",
            )

    def test_capture_rejects_cross_origin_control_page(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "requested scope HTTP origin"):
            scope_webcontrol_capture(
                host="192.0.2.10",
                webcontrol_probe=lambda **kwargs: {
                    "reachable": True,
                    "webcontrol_detected": True,
                    "control_page_url": "http://example.test/control.html",
                },
                browser_capture=lambda **kwargs: self.fail("capture should not run"),
            )

    def test_capture_rejects_cross_origin_browser_redirect(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "requested scope HTTP origin"):
            scope_webcontrol_capture(
                host="192.0.2.10",
                webcontrol_probe=lambda **kwargs: {
                    "reachable": True,
                    "webcontrol_detected": True,
                    "control_page_url": "http://192.0.2.10/control.html",
                },
                browser_capture=lambda **kwargs: BrowserPanelCapture(
                    image=b"\x89PNG\r\n\x1a\nFAKE",
                    page_url="http://example.test/control.html",
                    page_title="",
                    selector="#pic",
                    width=1024,
                    height=600,
                    browser_channel="chromium",
                    decoded_packets=10,
                    keyframes_observed=1,
                ),
            )


if __name__ == "__main__":
    unittest.main()
