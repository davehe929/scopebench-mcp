from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scope_mcp.drivers.rigol_dho import (
    identify,
    read_screen_waveform,
    read_status,
    setup_basic,
)
from scope_mcp.transports.base import BaseTransport


class FakeTransport(BaseTransport):
    def __init__(
        self,
        responses: dict[str, str] | None = None,
        binary_payload: bytes = b"",
        resource: str = "FAKE::DHO804D::INSTR",
    ):
        super().__init__()
        self.responses = responses or {}
        self.binary_payload = binary_payload
        self.resource = resource
        self.commands: list[str] = []
        self.opened = False

    def open(self) -> None:
        self.opened = True

    def close(self) -> None:
        self.opened = False

    def write(self, command: str | bytes) -> None:
        if isinstance(command, bytes):
            command = command.decode("ascii")
        self.commands.append(command.strip())

    def read(self, size: int = 65536) -> bytes:
        return b""

    def query(self, command: str, size: int = 4096) -> str:
        command = command.strip()
        self.commands.append(command)
        return self.responses[command]

    def read_binary_block(self) -> bytes:
        self.commands.append("<BINARY_BLOCK>")
        return self.binary_payload


class RigolDhoDriverTests(unittest.TestCase):
    def test_identify_queries_idn(self) -> None:
        transport = FakeTransport({"*IDN?": "RIGOL TECHNOLOGIES,DHO804D,SN,FW"})
        self.assertEqual(identify(transport), "RIGOL TECHNOLOGIES,DHO804D,SN,FW")
        self.assertEqual(transport.commands, ["*IDN?"])

    def test_read_status_queries_expected_channel_fields(self) -> None:
        responses = {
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
        }
        status = read_status(FakeTransport(responses), channel=1)
        self.assertEqual(status["trigger_status"], "RUN")
        self.assertEqual(status["channel_coupling"], "DC")

    def test_setup_basic_writes_known_sequence(self) -> None:
        transport = FakeTransport()
        setup_basic(transport, channel=1)
        self.assertEqual(transport.commands[0], ":CHANnel1:DISPlay ON")
        self.assertEqual(transport.commands[-1], ":RUN")
        self.assertIn(":TRIGger:EDGE:LEVel 0.14", transport.commands)

    def test_read_screen_waveform_converts_raw_bytes_to_volts(self) -> None:
        transport = FakeTransport(
            responses={
                ":WAVeform:PREamble?": "0,0,4,0,0.001,0,0,0.1,0,0",
            },
            binary_payload=bytes([0, 1, 2, 3]),
        )
        waveform = read_screen_waveform(transport, channel=1, points=4)
        self.assertEqual(waveform.resource, "FAKE::DHO804D::INSTR")
        self.assertEqual(waveform.raw, [0, 1, 2, 3])
        self.assertEqual(waveform.volts, [0.0, 0.1, 0.2, 0.30000000000000004])
        self.assertEqual(waveform.time_span_s, 0.003)
        self.assertEqual(waveform.vpp_v, 0.30000000000000004)
        self.assertIn(":WAVeform:DATA?", transport.commands)
        self.assertEqual(transport.commands[-1], "<BINARY_BLOCK>")


if __name__ == "__main__":
    unittest.main()
