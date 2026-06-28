from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import json

from scope_mcp.capture import (
    render_waveform_preview_png,
    write_capture_report,
    write_multichannel_capture_report,
    write_screenshot_report,
    write_waveform_csv,
)
from scope_mcp.models import Waveform


def make_waveform() -> Waveform:
    return Waveform(
        resource="USB0::TEST::INSTR",
        channel=1,
        preamble="0,0,4,0,0.001,0,0,0.1,0,0",
        x_increment_s=0.001,
        time_span_s=0.003,
        min_v=0.0,
        max_v=0.3,
        vpp_v=0.3,
        mean_v=0.15,
        raw=[0, 1, 2, 3],
        volts=[0.0, 0.1, 0.2, 0.3],
    )


def make_channel_2_waveform() -> Waveform:
    waveform = make_waveform()
    waveform.channel = 2
    waveform.raw = [3, 2, 1, 0]
    waveform.volts = [0.3, 0.2, 0.1, 0.0]
    return waveform


class CaptureTests(unittest.TestCase):
    def test_write_waveform_csv(self) -> None:
        waveform = make_waveform()
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "waveform.csv"
            write_waveform_csv(path, waveform)
            self.assertEqual(
                path.read_text(encoding="utf-8").splitlines(),
                [
                    "index,time_s,raw,voltage_v",
                    "0,0.0,0,0.0",
                    "1,0.001,1,0.1",
                    "2,0.002,2,0.2",
                    "3,0.003,3,0.3",
                ],
            )

    def test_render_waveform_preview_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "preview.png"
            render_waveform_preview_png(path, make_waveform(), width=120, height=80)
            data = path.read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertIn(b"IHDR", data)
            self.assertIn(b"IDAT", data)

    def test_write_capture_report_outputs_evidence_package(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            report = write_capture_report(
                Path(tmpdir),
                make_waveform(),
                capture_name="test_capture",
                instrument={
                    "vendor": "RIGOL TECHNOLOGIES",
                    "model": "DHO804D",
                    "serial": "SN",
                    "firmware": "FW",
                },
                status={"trigger_status": "RUN"},
                screen_image=b"\x89PNG\r\n\x1a\nfake",
                screenshot_method="display_png",
            )
            directory = Path(tmpdir) / "test_capture"
            metadata_path = directory / "metadata.json"
            csv_path = directory / "waveform.csv"
            preview_path = directory / "preview.png"
            screen_path = directory / "screen.png"

            self.assertEqual(report.points, 4)
            self.assertEqual(report.summary["vpp_v"], 0.3)
            self.assertEqual(Path(report.files.metadata), metadata_path)
            self.assertTrue(metadata_path.exists())
            self.assertTrue(csv_path.exists())
            self.assertTrue(preview_path.exists())
            self.assertTrue(screen_path.exists())
            self.assertEqual(screen_path.read_bytes(), b"\x89PNG\r\n\x1a\nfake")

            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["schema_version"], 1)
            self.assertEqual(metadata["instrument"]["model"], "DHO804D")
            self.assertEqual(metadata["status"]["trigger_status"], "RUN")
            self.assertEqual(metadata["source"]["channel"], 1)
            self.assertEqual(metadata["waveform"]["points"], 4)
            self.assertEqual(metadata["summary"]["mean_v"], 0.15)
            self.assertEqual(metadata["files"]["waveform_csv"], str(csv_path))
            self.assertEqual(metadata["files"]["preview_image"], str(preview_path))
            self.assertEqual(metadata["files"]["screen_image"], str(screen_path))
            self.assertEqual(metadata["screen_image"]["method"], "display_png")

    def test_write_screenshot_report_outputs_image_and_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            files = write_screenshot_report(
                Path(tmpdir),
                b"\x89PNG\r\n\x1a\nfake",
                capture_name="screen_only",
                instrument={"model": "DHO804D"},
                resource="USB0::SN::INSTR",
                screenshot_method="display_png",
            )
            metadata_path = Path(files["metadata"])
            screen_path = Path(files["screen_image"])
            self.assertEqual(screen_path.read_bytes(), b"\x89PNG\r\n\x1a\nfake")
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["instrument"]["model"], "DHO804D")
            self.assertEqual(metadata["source"]["resource"], "USB0::SN::INSTR")
            self.assertEqual(metadata["screen_image"]["method"], "display_png")

    def test_write_multichannel_capture_report_outputs_event_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            report = write_multichannel_capture_report(
                Path(tmpdir),
                [make_waveform(), make_channel_2_waveform()],
                capture_name="multi_capture",
                instrument={"model": "DHO804D", "serial": "SN"},
                status={"trigger_status": "STOP"},
                screen_image=b"\x89PNG\r\n\x1a\nfake",
                screenshot_method="display_png",
                operation={"type": "single_trigger_multichannel_capture"},
            )

            directory = Path(tmpdir) / "multi_capture"
            metadata = json.loads(
                (directory / "metadata.json").read_text(encoding="utf-8")
            )

            self.assertEqual(report["channels"], [1, 2])
            self.assertEqual(len(report["channel_results"]), 2)
            self.assertEqual(metadata["capture_type"], "multichannel_waveform")
            self.assertEqual(metadata["channels"], [1, 2])
            self.assertEqual(metadata["operation"]["type"], "single_trigger_multichannel_capture")
            self.assertEqual(metadata["alignment"]["points"], 4)
            self.assertEqual(metadata["alignment"]["x_increment_s"], 0.001)
            self.assertTrue((directory / "ch1" / "waveform.csv").exists())
            self.assertTrue((directory / "ch1" / "preview.png").exists())
            self.assertTrue((directory / "ch2" / "waveform.csv").exists())
            self.assertTrue((directory / "ch2" / "preview.png").exists())
            self.assertEqual(
                Path(report["files"]["screen_image"]).read_bytes(),
                b"\x89PNG\r\n\x1a\nfake",
            )


if __name__ == "__main__":
    unittest.main()
