from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scope_mcp.transports.visa import (
    VisaError,
    VisaTransport,
    parse_usb_resource,
    select_usb_resource,
)


class FakeVisaTransport(VisaTransport):
    def __init__(self, reads: list[tuple[bytes, int]]):
        super(VisaTransport, self).__init__()
        self.reads = reads
        self.read_sizes: list[int] = []

    def _read_with_status(self, size: int = 65536) -> tuple[bytes, int]:
        self.read_sizes.append(size)
        if not self.reads:
            raise VisaError("unexpected read")
        return self.reads.pop(0)


class VisaTransportTests(unittest.TestCase):
    def test_parse_usb_resource_extracts_ids_and_serial(self) -> None:
        parsed = parse_usb_resource("USB0::0x1AB1::0x044D::DHO8N282100201::INSTR")
        self.assertEqual(parsed["bus"], "USB0")
        self.assertEqual(parsed["vendor_id"], "0x1AB1")
        self.assertEqual(parsed["product_id"], "0x044D")
        self.assertEqual(parsed["serial"], "DHO8N282100201")
        self.assertEqual(parsed["interface"], "INSTR")
        self.assertTrue(parsed["is_rigol_dho_candidate"])

    def test_select_usb_resource_filters_by_serial(self) -> None:
        resources = [
            "USB0::0x1AB1::0x044D::DHO8N282100201::INSTR",
            "USB0::0x1AB1::0x044D::DHO8N282100999::INSTR",
        ]
        selected = select_usb_resource(resources, serial="DHO8N282100999")
        self.assertEqual(selected, resources[1])

    def test_select_usb_resource_requires_target_for_multiple_candidates(self) -> None:
        resources = [
            "USB0::0x1AB1::0x044D::DHO8N282100201::INSTR",
            "USB0::0x1AB1::0x044D::DHO8N282100999::INSTR",
        ]
        with self.assertRaisesRegex(VisaError, "Multiple matching USB scope resources"):
            select_usb_resource(resources)

    def test_select_usb_resource_rejects_resource_serial_mismatch(self) -> None:
        with self.assertRaisesRegex(VisaError, "does not match requested serial"):
            select_usb_resource(
                ["USB0::0x1AB1::0x044D::DHO8N282100201::INSTR"],
                resource="USB0::0x1AB1::0x044D::DHO8N282100201::INSTR",
                serial="DHO8N282100999",
            )

    def test_read_binary_block_does_not_consume_terminator_by_default(self) -> None:
        transport = FakeVisaTransport(
            [
                (b"#1", 0),
                (b"4", 0),
                (b"abcd", 0),
            ]
        )
        self.assertEqual(transport.read_binary_block(), b"abcd")
        self.assertEqual(transport.read_sizes, [2, 1, 4])

    def test_read_binary_block_can_consume_terminator_when_requested(self) -> None:
        transport = FakeVisaTransport(
            [
                (b"#1", 0),
                (b"4", 0),
                (b"abcd", 0),
                (b"\n", 0),
            ]
        )
        self.assertEqual(
            transport.read_binary_block(consume_terminator=True),
            b"abcd",
        )
        self.assertEqual(transport.read_sizes, [2, 1, 4, 1])


if __name__ == "__main__":
    unittest.main()
