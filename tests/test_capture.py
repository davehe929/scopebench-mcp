from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scope_mcp.capture import write_waveform_csv
from scope_mcp.models import Waveform


class CaptureTests(unittest.TestCase):
    def test_write_waveform_csv(self) -> None:
        waveform = Waveform(
            resource="USB0::TEST::INSTR",
            channel=1,
            preamble="0,0,2,0,0.001,0,0,0.1,0,0",
            x_increment_s=0.001,
            time_span_s=0.001,
            min_v=0.0,
            max_v=0.1,
            vpp_v=0.1,
            mean_v=0.05,
            raw=[0, 1],
            volts=[0.0, 0.1],
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "waveform.csv"
            write_waveform_csv(path, waveform)
            self.assertEqual(
                path.read_text(encoding="utf-8").splitlines(),
                [
                    "index,time_s,raw,voltage_v",
                    "0,0.0,0,0.0",
                    "1,0.001,1,0.1",
                ],
            )


if __name__ == "__main__":
    unittest.main()
