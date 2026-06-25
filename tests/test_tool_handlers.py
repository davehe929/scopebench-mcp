from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fakes import FakeTransport
from scope_mcp.tool_handlers import (
    parse_idn,
    scope_acquire_screen,
    scope_identify,
    scope_status,
)


def make_responses() -> dict[str, str]:
    return {
        "*IDN?": "RIGOL TECHNOLOGIES,DHO804D,SN123,00.01.05",
        ":TRIGger:STATus?": "RUN",
        ":TRIGger:MODE?": "EDGE",
        ":TRIGger:EDGE:SOURce?": "CHAN1",
        ":TRIGger:EDGE:LEVel?": "0.14",
        ":TIMebase:MAIN:SCALe?": "0.001",
        ":ACQuire:MDEPth?": "AUTO",
        ":CHANnel1:DISPlay?": "1",
        ":CHANnel1:SCALe?": "0.05",
        ":CHANnel1:OFFSet?": "0",
        ":CHANnel1:COUPling?": "DC",
        ":WAVeform:PREamble?": "0,0,4,0,0.001,0,0,0.1,0,0",
    }


class ToolHandlerTests(unittest.TestCase):
    def test_parse_idn(self) -> None:
        parsed = parse_idn("RIGOL TECHNOLOGIES,DHO804D,SN123,00.01.05")
        self.assertEqual(parsed["vendor"], "RIGOL TECHNOLOGIES")
        self.assertEqual(parsed["model"], "DHO804D")
        self.assertEqual(parsed["serial"], "SN123")
        self.assertEqual(parsed["firmware"], "00.01.05")

    def test_scope_identify_uses_transport_factory(self) -> None:
        result = scope_identify(
            transport_factory=lambda target: FakeTransport(make_responses())
        )
        self.assertEqual(result["instrument"]["model"], "DHO804D")
        self.assertEqual(result["resource"], "FAKE::DHO804D::INSTR")

    def test_scope_status_returns_channel_status(self) -> None:
        result = scope_status(
            channel=1,
            transport_factory=lambda target: FakeTransport(make_responses()),
        )
        self.assertEqual(result["channel"], 1)
        self.assertEqual(result["status"]["trigger_status"], "RUN")
        self.assertEqual(result["status"]["channel_scale"], "0.05")

    def test_scope_acquire_screen_writes_capture_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = scope_acquire_screen(
                channel=1,
                points=4,
                captures_dir=tmpdir,
                capture_name="mcp_capture",
                transport_factory=lambda target: FakeTransport(
                    make_responses(),
                    binary_payload=bytes([0, 1, 2, 3]),
                ),
            )
            self.assertEqual(result["instrument"]["serial"], "SN123")
            self.assertEqual(result["points"], 4)
            self.assertEqual(result["summary"]["vpp_v"], 0.30000000000000004)

            metadata_path = Path(result["files"]["metadata"])
            csv_path = Path(result["files"]["waveform_csv"])
            preview_path = Path(result["files"]["preview_image"])
            self.assertTrue(metadata_path.exists())
            self.assertTrue(csv_path.exists())
            self.assertTrue(preview_path.exists())

            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["instrument"]["model"], "DHO804D")
            self.assertEqual(metadata["status"]["trigger_status"], "RUN")

    def test_scope_acquire_screen_rejects_large_screen_requests(self) -> None:
        with self.assertRaises(ValueError):
            scope_acquire_screen(
                points=100_001,
                transport_factory=lambda target: FakeTransport(make_responses()),
            )


if __name__ == "__main__":
    unittest.main()
