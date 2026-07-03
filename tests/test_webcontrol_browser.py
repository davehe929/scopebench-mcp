from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scopebench_mcp.tool_handlers import (
    scope_webcontrol_capture,
    scope_webcontrol_input,
)
from scopebench_mcp.webcontrol_browser import (
    BrowserPanelCapture,
    BrowserPanelInteraction,
    validate_webcontrol_action,
)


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

    def test_input_requires_explicit_confirmation_before_probe(self) -> None:
        with self.assertRaisesRegex(ValueError, "confirm_input"):
            scope_webcontrol_input(
                host="192.0.2.10",
                action="click",
                x=100,
                y=200,
                expected_effect="Open the channel menu",
                webcontrol_probe=lambda **kwargs: self.fail("probe should not run"),
            )

    def test_input_requires_expected_effect_before_probe(self) -> None:
        with self.assertRaisesRegex(ValueError, "expected_effect"):
            scope_webcontrol_input(
                host="192.0.2.10",
                action="click",
                x=100,
                y=200,
                expected_effect="  ",
                confirm_input=True,
                webcontrol_probe=lambda **kwargs: self.fail("probe should not run"),
            )

    def test_input_rejects_invalid_action_before_probe(self) -> None:
        with self.assertRaisesRegex(ValueError, "action"):
            scope_webcontrol_input(
                host="192.0.2.10",
                action="keypress",
                x=100,
                y=200,
                expected_effect="Send a key",
                confirm_input=True,
                webcontrol_probe=lambda **kwargs: self.fail("probe should not run"),
            )

    def test_input_drag_requires_destination_before_probe(self) -> None:
        with self.assertRaisesRegex(ValueError, "end_x and end_y"):
            scope_webcontrol_input(
                host="192.0.2.10",
                action="drag",
                x=100,
                y=200,
                expected_effect="Move a control",
                confirm_input=True,
                webcontrol_probe=lambda **kwargs: self.fail("probe should not run"),
            )

    def test_input_rejects_destination_for_click(self) -> None:
        with self.assertRaisesRegex(ValueError, "only valid for drag"):
            validate_webcontrol_action("click", 100, 200, 300, 400, 500)

    def test_input_rejects_negative_coordinate(self) -> None:
        with self.assertRaisesRegex(ValueError, "must not be negative"):
            validate_webcontrol_action("tap", -1, 200, None, None, 500)

    def test_input_rejects_unbounded_drag_duration(self) -> None:
        with self.assertRaisesRegex(ValueError, "duration_ms"):
            validate_webcontrol_action("drag", 1, 2, 3, 4, 10_000)

    def test_input_rejects_cross_origin_control_page(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "requested scope HTTP origin"):
            scope_webcontrol_input(
                host="192.0.2.10",
                action="click",
                x=100,
                y=200,
                expected_effect="Open a menu",
                confirm_input=True,
                webcontrol_probe=lambda **kwargs: {
                    "reachable": True,
                    "webcontrol_detected": True,
                    "control_page_url": "http://example.test/control.html",
                },
                browser_interaction=lambda **kwargs: self.fail(
                    "interaction should not run"
                ),
            )

    def test_input_rejects_stale_post_action_evidence(self) -> None:
        def probe(**kwargs) -> dict:
            return {
                "reachable": True,
                "webcontrol_detected": True,
                "control_page_url": "http://192.0.2.10/control.html",
            }

        def interact(**kwargs) -> BrowserPanelInteraction:
            return BrowserPanelInteraction(
                before_image=b"\x89PNG\r\n\x1a\nBEFORE",
                after_image=b"\x89PNG\r\n\x1a\nAFTER",
                page_url=kwargs["url"],
                page_title="",
                selector="#pic",
                width=1024,
                height=600,
                browser_channel=kwargs["browser_channel"],
                action=kwargs["action"],
                start_x=kwargs["x"],
                start_y=kwargs["y"],
                end_x=None,
                end_y=None,
                duration_ms=0,
                decoded_packets_before=10,
                decoded_packets_after=10,
                keyframes_before=1,
                keyframes_after=1,
            )

        with self.assertRaisesRegex(RuntimeError, "post-action keyframe"):
            scope_webcontrol_input(
                host="192.0.2.10",
                action="click",
                x=100,
                y=200,
                expected_effect="Open a menu",
                confirm_input=True,
                webcontrol_probe=probe,
                browser_interaction=interact,
            )

    def test_input_writes_before_after_evidence(self) -> None:
        probe_calls = []
        interaction_calls = []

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

        def interact(**kwargs) -> BrowserPanelInteraction:
            interaction_calls.append(kwargs)
            return BrowserPanelInteraction(
                before_image=b"\x89PNG\r\n\x1a\nBEFORE",
                after_image=b"\x89PNG\r\n\x1a\nAFTER",
                page_url=kwargs["url"],
                page_title="RIGOL Web Control",
                selector="#pic",
                width=1024,
                height=600,
                browser_channel=kwargs["browser_channel"],
                action=kwargs["action"],
                start_x=kwargs["x"],
                start_y=kwargs["y"],
                end_x=kwargs["end_x"],
                end_y=kwargs["end_y"],
                duration_ms=kwargs["duration_ms"],
                decoded_packets_before=42,
                decoded_packets_after=63,
                keyframes_before=2,
                keyframes_after=3,
            )

        with tempfile.TemporaryDirectory() as temp_dir:
            result = scope_webcontrol_input(
                host="192.0.2.10",
                action="drag",
                x=100,
                y=200,
                end_x=300,
                end_y=250,
                duration_ms=750,
                expected_effect="Move the horizontal position control",
                confirm_input=True,
                web_port=80,
                timeout_ms=12_000,
                settle_ms=500,
                browser_channel="msedge",
                captures_dir=temp_dir,
                capture_name="webcontrol_input_test",
                webcontrol_probe=probe,
                browser_interaction=interact,
            )

            before_path = Path(result["files"]["before_panel_image"])
            after_path = Path(result["files"]["after_panel_image"])
            metadata_path = Path(result["files"]["metadata"])
            self.assertEqual(
                before_path.read_bytes(), b"\x89PNG\r\n\x1a\nBEFORE"
            )
            self.assertEqual(after_path.read_bytes(), b"\x89PNG\r\n\x1a\nAFTER")
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

        self.assertEqual(probe_calls, [("192.0.2.10", 80, 12_000)])
        self.assertEqual(len(interaction_calls), 1)
        self.assertEqual(interaction_calls[0]["action"], "drag")
        self.assertEqual(interaction_calls[0]["end_x"], 300)
        self.assertEqual(
            result["action"]["expected_effect"],
            "Move the horizontal position control",
        )
        self.assertTrue(result["action"]["confirmed"])
        self.assertFalse(result["read_only"])
        self.assertEqual(result["panel"]["keyframes_after"], 3)
        self.assertEqual(metadata["action"]["type"], "drag")
        self.assertEqual(
            metadata["action"]["expected_effect"],
            "Move the horizontal position control",
        )
        self.assertTrue(metadata["action"]["confirmed"])
        self.assertNotEqual(
            metadata["evidence"]["before_sha256"],
            metadata["evidence"]["after_sha256"],
        )


if __name__ == "__main__":
    unittest.main()
