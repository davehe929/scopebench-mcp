from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scope_mcp.transports.visa import VisaError, VisaTransport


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
