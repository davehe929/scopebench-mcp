from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from scopebench_mcp.drivers.rigol_dho import (
    autoscale,
    capture_screen_image,
    configure_acquisition,
    configure_channel,
    configure_cursor_measurement,
    configure_lan_static,
    configure_measurement_statistics,
    configure_pulse_trigger,
    configure_timebase,
    configure_trigger,
    control_acquisition,
    arm_single_and_wait,
    identify,
    prepare_memory_waveform_capture,
    read_measurements,
    read_measurement_statistics,
    read_pulse_trigger,
    read_timing_measurements,
    read_lan_status,
    read_memory_waveform,
    read_memory_waveform_chunk,
    read_screen_waveform,
    read_status,
    setup_basic,
)
from fakes import FakeTransport


class _FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class FailingBinaryTransport(FakeTransport):
    def __init__(self) -> None:
        super().__init__(binary_payload=[b"\x89PNG\r\n\x1a\nfallback"])
        self.failures_remaining = 1

    def read_binary_block(self, consume_terminator: bool = False) -> bytes:
        if self.failures_remaining:
            self.failures_remaining -= 1
            self.commands.append("<BINARY_BLOCK>")
            raise RuntimeError("simulated binary failure")
        return super().read_binary_block(consume_terminator)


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
            ":TRIGger:EDGE:SLOPe?": "POS",
            ":TRIGger:EDGE:LEVel?": "0.14",
            ":TIMebase:MAIN:SCALe?": "0.001",
            ":TIMebase:MAIN:OFFSet?": "0",
            ":ACQuire:TYPE?": "NORM",
            ":ACQuire:MDEPth?": "AUTO",
            ":CHANnel1:DISPlay?": "1",
            ":CHANnel1:SCALe?": "0.05",
            ":CHANnel1:OFFSet?": "0",
            ":CHANnel1:COUPling?": "DC",
            ":CHANnel1:PROBe?": "10",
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
        self.assertEqual(transport.binary_reads, [False])

    def test_read_screen_waveform_clamps_normal_stop_to_device_limit(self) -> None:
        transport = FakeTransport(
            responses={
                ":WAVeform:PREamble?": "0,0,1000,0,0.001,0,0,0.1,0,0",
            },
            binary_payload=bytes(1000),
        )

        waveform = read_screen_waveform(transport, channel=1, points=2000)

        self.assertEqual(len(waveform.raw), 1000)
        self.assertIn(":WAVeform:STOP 1000", transport.commands)
        self.assertNotIn(":WAVeform:STOP 2000", transport.commands)

    def test_read_screen_waveform_rejects_nonpositive_points_before_io(self) -> None:
        transport = FakeTransport()

        with self.assertRaisesRegex(ValueError, "points must be positive"):
            read_screen_waveform(transport, channel=1, points=0)

        self.assertEqual(transport.commands, [])

    def test_read_memory_waveform_requires_stop_state_by_default(self) -> None:
        transport = FakeTransport({":TRIGger:STATus?": "RUN"})
        with self.assertRaisesRegex(Exception, "requires STOP state"):
            read_memory_waveform(transport, channel=1, points=4)
        self.assertEqual(transport.commands, ["*CLS", ":TRIGger:STATus?"])

    def test_read_memory_waveform_stops_when_explicitly_allowed(self) -> None:
        transport = FakeTransport(
            responses={
                ":TRIGger:STATus?": "RUN",
                ":WAVeform:PREamble?": "0,2,4,1,0.000001,0,0,0.02,0,0",
                ":SYSTem:ERRor?": '0,"No error"',
            },
            binary_payload=bytes([10, 20, 30, 40]),
        )
        waveform = read_memory_waveform(
            transport,
            channel=1,
            start=3,
            points=4,
            stop_before_capture=True,
        )
        self.assertEqual(waveform.raw, [10, 20, 30, 40])
        self.assertEqual(waveform.time_span_s, 0.000003)
        self.assertEqual(
            transport.commands,
            [
                "*CLS",
                ":TRIGger:STATus?",
                ":STOP",
                ":WAVeform:SOURce CHANnel1",
                ":WAVeform:MODE RAW",
                ":WAVeform:FORMat BYTE",
                ":WAVeform:STARt 3",
                ":WAVeform:STOP 6",
                ":WAVeform:PREamble?",
                ":WAVeform:DATA?",
                "<BINARY_BLOCK>",
                ":SYSTem:ERRor?",
            ],
        )
        self.assertEqual(transport.binary_reads, [False])

    def test_prepare_memory_waveform_capture_queries_actual_depth(self) -> None:
        transport = FakeTransport(
            responses={
                ":TRIGger:STATus?": "STOP",
                ":ACQuire:MDEPth?": "1.000E+6",
                ":SYSTem:ERRor?": '0,"No error"',
            }
        )

        available_points = prepare_memory_waveform_capture(
            transport,
            channel=2,
        )

        self.assertEqual(available_points, 1_000_000)
        self.assertEqual(
            transport.commands,
            [
                "*CLS",
                ":TRIGger:STATus?",
                ":WAVeform:SOURce CHANnel2",
                ":WAVeform:MODE RAW",
                ":WAVeform:FORMat BYTE",
                ":ACQuire:MDEPth?",
                ":SYSTem:ERRor?",
            ],
        )

    def test_read_memory_waveform_chunk_verifies_stop_and_exact_payload(self) -> None:
        transport = FakeTransport(
            responses={
                ":TRIGger:STATus?": ["STOP", "STOP"],
                ":WAVeform:PREamble?": "0,2,4,1,0.000001,0,0,0.02,0,0",
                ":SYSTem:ERRor?": '0,"No error"',
            },
            binary_payload=bytes([10, 20, 30, 40]),
        )

        waveform = read_memory_waveform_chunk(
            transport,
            channel=1,
            start=100_001,
            points=4,
        )

        self.assertEqual(waveform.raw, [10, 20, 30, 40])
        self.assertEqual(transport.binary_reads, [False])
        self.assertIn(":WAVeform:STARt 100001", transport.commands)
        self.assertIn(":WAVeform:STOP 100004", transport.commands)
        self.assertEqual(transport.commands.count(":TRIGger:STATus?"), 2)

    def test_read_memory_waveform_chunk_rejects_payload_length_mismatch(self) -> None:
        transport = FakeTransport(
            responses={
                ":TRIGger:STATus?": ["STOP", "STOP"],
                ":WAVeform:PREamble?": "0,2,4,1,0.000001,0,0,0.02,0,0",
                ":SYSTem:ERRor?": '0,"No error"',
            },
            binary_payload=bytes([10, 20, 30]),
        )

        with self.assertRaisesRegex(Exception, "payload length"):
            read_memory_waveform_chunk(
                transport,
                channel=1,
                start=1,
                points=4,
            )

    def test_configure_channel_writes_commands_and_checks_errors(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '0,"No error"'})
        configure_channel(
            transport,
            channel=1,
            enabled=True,
            coupling="dc",
            scale_v_per_div=0.1,
            offset_v=-0.02,
            probe_ratio=10,
        )
        self.assertEqual(
            transport.commands,
            [
                "*CLS",
                ":CHANnel1:DISPlay ON",
                ":CHANnel1:COUPling DC",
                ":CHANnel1:PROBe 10",
                ":CHANnel1:SCALe 0.1",
                ":CHANnel1:OFFSet -0.02",
                ":SYSTem:ERRor?",
            ],
        )

    def test_configure_channel_rejects_non_finite_offset_before_io(self) -> None:
        transport = FakeTransport()
        with self.assertRaisesRegex(ValueError, "offset_v must be a finite number"):
            configure_channel(transport, channel=1, offset_v=float("nan"))
        self.assertEqual(transport.commands, [])

    def test_configure_channel_disables_display_after_parameter_writes(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '0,"No error"'})

        configure_channel(
            transport,
            channel=2,
            enabled=False,
            coupling="dc",
            scale_v_per_div=0.05,
            offset_v=0,
            probe_ratio=1,
        )

        self.assertEqual(
            transport.commands,
            [
                "*CLS",
                ":CHANnel2:COUPling DC",
                ":CHANnel2:PROBe 1",
                ":CHANnel2:SCALe 0.05",
                ":CHANnel2:OFFSet 0",
                ":CHANnel2:DISPlay OFF",
                ":SYSTem:ERRor?",
            ],
        )

    def test_configure_timebase_trigger_and_acquisition(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '0,"No error"'})
        configure_timebase(transport, scale_s_per_div=0.002, offset_s=0)
        configure_trigger(transport, source_channel=1, level_v=0.14, slope="positive")
        configure_acquisition(
            transport,
            acquisition_type="average",
            memory_depth="AUTO",
            averages=16,
        )
        self.assertIn(":TIMebase:MAIN:SCALe 0.002", transport.commands)
        self.assertIn(":TRIGger:EDGE:SOURce CHANnel1", transport.commands)
        self.assertIn(":TRIGger:EDGE:SLOPe POSitive", transport.commands)
        self.assertIn(":ACQuire:TYPE AVERage", transport.commands)
        self.assertIn(":ACQuire:AVERages 16", transport.commands)

    def test_configure_pulse_trigger_greater_uses_lower_width(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '0,"No error"'})

        configure_pulse_trigger(
            transport,
            source_channel=2,
            polarity="negative",
            condition="greater_than",
            width_s=3e-6,
            level_v=0.2,
        )

        self.assertEqual(
            transport.commands,
            [
                "*CLS",
                ":TRIGger:MODE PULSe",
                ":TRIGger:PULSe:SOURce CHANnel2",
                ":TRIGger:PULSe:POLarity NEGative",
                ":TRIGger:PULSe:WHEN GREater",
                ":TRIGger:PULSe:LWIDth 3e-06",
                ":TRIGger:PULSe:LEVel 0.2",
                ":SYSTem:ERRor?",
            ],
        )

    def test_configure_pulse_trigger_less_and_between_width_commands(self) -> None:
        less = FakeTransport({":SYSTem:ERRor?": '0,"No error"'})
        configure_pulse_trigger(
            less,
            condition="less_than",
            width_s=4e-6,
        )
        self.assertIn(":TRIGger:PULSe:UWIDth 4e-06", less.commands)
        self.assertNotIn(":TRIGger:PULSe:LWIDth 4e-06", less.commands)

        between = FakeTransport({":SYSTem:ERRor?": '0,"No error"'})
        configure_pulse_trigger(
            between,
            condition="between",
            lower_width_s=2e-6,
            upper_width_s=5e-6,
        )
        self.assertLess(
            between.commands.index(":TRIGger:PULSe:LWIDth 2e-06"),
            between.commands.index(":TRIGger:PULSe:UWIDth 5e-06"),
        )

    def test_read_pulse_trigger_returns_semantic_readback(self) -> None:
        transport = FakeTransport(
            {
                ":TRIGger:MODE?": "PULS",
                ":TRIGger:PULSe:SOURce?": "CHAN2",
                ":TRIGger:PULSe:POLarity?": "NEG",
                ":TRIGger:PULSe:WHEN?": "GLES",
                ":TRIGger:PULSe:LWIDth?": "2.000000E-6",
                ":TRIGger:PULSe:UWIDth?": "5.000000E-6",
                ":TRIGger:PULSe:LEVel?": "2.000000E-1",
            }
        )

        result = read_pulse_trigger(transport)

        self.assertEqual(result["mode"], "pulse_width")
        self.assertEqual(result["source_channel"], 2)
        self.assertEqual(result["polarity"], "negative")
        self.assertEqual(result["condition"], "between")
        self.assertEqual(result["limits"]["lower"]["value"], 2e-6)
        self.assertEqual(result["limits"]["upper"]["value"], 5e-6)
        self.assertEqual(result["level"]["value"], 0.2)

    def test_read_pulse_trigger_rejects_non_pulse_mode(self) -> None:
        transport = FakeTransport({":TRIGger:MODE?": "EDGE"})

        with self.assertRaisesRegex(Exception, "Expected pulse trigger mode"):
            read_pulse_trigger(transport)

    def test_configure_pulse_trigger_rejects_invalid_options_before_io(self) -> None:
        invalid_calls = [
            {"condition": "greater_than"},
            {"condition": "less_than", "width_s": 0},
            {
                "condition": "between",
                "lower_width_s": 5e-6,
                "upper_width_s": 2e-6,
            },
            {
                "condition": "between",
                "width_s": 3e-6,
                "lower_width_s": 2e-6,
                "upper_width_s": 5e-6,
            },
            {"condition": "outside", "width_s": 3e-6},
            {"condition": "greater_than", "width_s": 3e-6, "level_v": True},
        ]
        for kwargs in invalid_calls:
            with self.subTest(kwargs=kwargs):
                transport = FakeTransport()
                with self.assertRaises(ValueError):
                    configure_pulse_trigger(transport, **kwargs)
                self.assertEqual(transport.commands, [])

    def test_configure_timebase_rejects_non_finite_offset_before_io(self) -> None:
        transport = FakeTransport()
        with self.assertRaisesRegex(ValueError, "offset_s must be a finite number"):
            configure_timebase(transport, offset_s=float("inf"))
        self.assertEqual(transport.commands, [])

    def test_configure_channel_raises_on_error_queue(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '-100,"Command error"'})
        with self.assertRaisesRegex(Exception, "SCPI errors"):
            configure_channel(transport, channel=1, scale_v_per_div=0.1)

    def test_control_acquisition_writes_command_and_checks_errors(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '0,"No error"'})
        control_acquisition(transport, "single")
        self.assertEqual(
            transport.commands,
            [
                "*CLS",
                ":SINGle",
                ":SYSTem:ERRor?",
            ],
        )

    def test_control_acquisition_rejects_unknown_action(self) -> None:
        with self.assertRaisesRegex(ValueError, "action"):
            control_acquisition(FakeTransport(), "pause")

    def test_control_acquisition_raises_on_error_queue(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '-100,"Command error"'})
        with self.assertRaisesRegex(Exception, "SCPI errors"):
            control_acquisition(transport, "run")

    def test_arm_single_waits_for_stop_and_records_transitions(self) -> None:
        transport = FakeTransport(
            {
                ":SYSTem:ERRor?": '0,"No error"',
                ":TRIGger:SWEep?": "SING",
                ":TRIGger:STATus?": ["WAIT", "WAIT", "TD", "STOP"],
            }
        )
        clock = _FakeClock()

        result = arm_single_and_wait(
            transport,
            timeout_s=1.0,
            poll_interval_s=0.1,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        )

        self.assertTrue(result.triggered)
        self.assertFalse(result.timed_out)
        self.assertAlmostEqual(result.elapsed_s, 0.3)
        self.assertEqual(
            [item["status"] for item in result.state_transitions],
            ["WAIT", "TD", "STOP"],
        )
        self.assertFalse(result.timeout_stop_sent)
        self.assertEqual(result.sweep_mode, "SING")
        self.assertTrue(result.observed_active_state)
        self.assertEqual(transport.commands.count(":SINGle"), 1)

    def test_arm_single_confirms_immediate_stop_without_active_state(self) -> None:
        transport = FakeTransport(
            {
                ":SYSTem:ERRor?": '0,"No error"',
                ":TRIGger:SWEep?": "SING",
                ":TRIGger:STATus?": ["STOP", "STOP", "STOP"],
            }
        )
        clock = _FakeClock()

        result = arm_single_and_wait(
            transport,
            timeout_s=1.0,
            poll_interval_s=0.1,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        )

        self.assertTrue(result.triggered)
        self.assertFalse(result.observed_active_state)
        self.assertAlmostEqual(result.elapsed_s, 0.2)
        self.assertEqual(transport.commands.count(":TRIGger:STATus?"), 3)

    def test_arm_single_stops_acquisition_on_timeout(self) -> None:
        transport = FakeTransport(
            {
                ":SYSTem:ERRor?": '0,"No error"',
                ":TRIGger:SWEep?": "SING",
                ":TRIGger:STATus?": ["WAIT", "WAIT", "WAIT"],
            }
        )
        clock = _FakeClock()

        result = arm_single_and_wait(
            transport,
            timeout_s=0.2,
            poll_interval_s=0.1,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        )

        self.assertFalse(result.triggered)
        self.assertTrue(result.timed_out)
        self.assertEqual(result.last_status, "WAIT")
        self.assertTrue(result.timeout_stop_sent)
        self.assertIn(":STOP", transport.commands)

    def test_arm_single_rejects_unexpected_trigger_status(self) -> None:
        transport = FakeTransport(
            {
                ":SYSTem:ERRor?": '0,"No error"',
                ":TRIGger:SWEep?": "SING",
                ":TRIGger:STATus?": "UNKNOWN",
            }
        )
        with self.assertRaisesRegex(Exception, "Unexpected trigger status"):
            arm_single_and_wait(transport)

    def test_arm_single_validates_wait_options_before_io(self) -> None:
        transport = FakeTransport()
        with self.assertRaisesRegex(ValueError, "timeout_s"):
            arm_single_and_wait(transport, timeout_s=0, poll_interval_s=0.1)
        with self.assertRaisesRegex(ValueError, "poll_interval_s"):
            arm_single_and_wait(transport, timeout_s=1, poll_interval_s=0)
        self.assertEqual(transport.commands, [])

    def test_autoscale_writes_command_and_checks_errors(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '0,"No error"'})
        autoscale(transport, wait_s=0)
        self.assertEqual(
            transport.commands,
            [
                "*CLS",
                ":AUToset",
                ":SYSTem:ERRor?",
            ],
        )

    def test_autoscale_rejects_negative_wait(self) -> None:
        with self.assertRaisesRegex(ValueError, "wait_s"):
            autoscale(FakeTransport(), wait_s=-1)

    def test_autoscale_raises_on_error_queue(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '-100,"Command error"'})
        with self.assertRaisesRegex(Exception, "SCPI errors"):
            autoscale(transport, wait_s=0)

    def test_read_measurements_queries_expected_items(self) -> None:
        transport = FakeTransport(
            {
                ":MEASure:ITEM? FREQuency,CHANnel1": "1.000000E+03",
                ":MEASure:ITEM? VPP,CHANnel1": "2.500000E+00",
                ":MEASure:ITEM? VRMS,CHANnel1": "7.070000E-01",
            }
        )
        result = read_measurements(
            transport,
            channel=1,
            measurements=["frequency", "vpp", "rms"],
        )
        self.assertEqual(result["frequency"]["value"], 1000.0)
        self.assertEqual(result["frequency"]["unit"], "Hz")
        self.assertEqual(result["vpp"]["value"], 2.5)
        self.assertEqual(result["rms"]["unit"], "V")
        self.assertEqual(
            transport.commands,
            [
                ":MEASure:ITEM? FREQuency,CHANnel1",
                ":MEASure:ITEM? VPP,CHANnel1",
                ":MEASure:ITEM? VRMS,CHANnel1",
            ],
        )

    def test_read_measurements_marks_invalid_sentinel(self) -> None:
        transport = FakeTransport(
            {":MEASure:ITEM? FREQuency,CHANnel1": "9.900000E+37"}
        )
        result = read_measurements(
            transport,
            channel=1,
            measurements=["frequency"],
        )
        self.assertFalse(result["frequency"]["valid"])
        self.assertEqual(result["frequency"]["value"], 9.9e37)

    def test_read_measurements_rejects_unknown_item(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported measurement"):
            read_measurements(
                FakeTransport(),
                channel=1,
                measurements=["not_a_measurement"],
            )

    def test_start_measurement_statistics_configures_fresh_session(self) -> None:
        transport = FakeTransport(
            {
                ":MEASure:STATistic:DISPlay?": "1",
                ":MEASure:STATistic:COUNt?": "1000",
                ":SYSTem:ERRor?": '0,"No error"',
            }
        )

        result = configure_measurement_statistics(
            transport,
            action="start",
            channel=1,
            measurement="vpp",
            sample_count=1000,
        )

        self.assertTrue(result["display_enabled"])
        self.assertEqual(result["configured_count"], 1000)
        self.assertEqual(result["measurement"], "vpp")
        self.assertEqual(result["reset_scope"], "all_active_statistics")
        self.assertEqual(
            transport.commands,
            [
                "*CLS",
                ":MEASure:STATistic:COUNt 1000",
                ":MEASure:STATistic:ITEM VPP,CHANnel1",
                ":MEASure:STATistic:DISPlay ON",
                ":MEASure:STATistic:RESet",
                ":MEASure:STATistic:DISPlay?",
                ":MEASure:STATistic:COUNt?",
                ":SYSTem:ERRor?",
            ],
        )

    def test_read_measurement_statistics_returns_six_result_types(self) -> None:
        transport = FakeTransport(
            {
                ":MEASure:STATistic:DISPlay?": "1",
                ":MEASure:STATistic:COUNt?": "1000",
                ":MEASure:STATistic:ITEM? CURRent,VPP,CHANnel1": "3.000000E-1",
                ":MEASure:STATistic:ITEM? MINimum,VPP,CHANnel1": "2.900000E-1",
                ":MEASure:STATistic:ITEM? MAXimum,VPP,CHANnel1": "3.100000E-1",
                ":MEASure:STATistic:ITEM? AVERages,VPP,CHANnel1": "3.010000E-1",
                ":MEASure:STATistic:ITEM? DEViation,VPP,CHANnel1": "2.000000E-3",
                ":MEASure:STATistic:ITEM? CNT,VPP,CHANnel1": "2.500000E+2",
            }
        )

        result = read_measurement_statistics(
            transport,
            channel=1,
            measurement="vpp",
        )

        self.assertEqual(result["configured_count"], 1000)
        self.assertEqual(result["statistics"]["current"]["value"], 0.3)
        self.assertEqual(result["statistics"]["minimum"]["unit"], "V")
        self.assertEqual(result["statistics"]["maximum"]["value"], 0.31)
        self.assertEqual(result["statistics"]["average"]["value"], 0.301)
        self.assertEqual(result["statistics"]["stddev"]["value"], 0.002)
        self.assertEqual(result["statistics"]["count"]["value"], 250)
        self.assertEqual(result["statistics"]["count"]["unit"], "count")
        self.assertEqual(
            transport.commands,
            [
                ":MEASure:STATistic:DISPlay?",
                ":MEASure:STATistic:COUNt?",
                ":MEASure:STATistic:ITEM? CURRent,VPP,CHANnel1",
                ":MEASure:STATistic:ITEM? MINimum,VPP,CHANnel1",
                ":MEASure:STATistic:ITEM? MAXimum,VPP,CHANnel1",
                ":MEASure:STATistic:ITEM? AVERages,VPP,CHANnel1",
                ":MEASure:STATistic:ITEM? DEViation,VPP,CHANnel1",
                ":MEASure:STATistic:ITEM? CNT,VPP,CHANnel1",
            ],
        )

    def test_measurement_statistics_reset_and_stop_are_explicit(self) -> None:
        reset_transport = FakeTransport(
            {
                ":MEASure:STATistic:DISPlay?": "1",
                ":MEASure:STATistic:COUNt?": "1000",
                ":SYSTem:ERRor?": '0,"No error"',
            }
        )
        stop_transport = FakeTransport(
            {
                ":MEASure:STATistic:DISPlay?": "0",
                ":MEASure:STATistic:COUNt?": "1000",
                ":SYSTem:ERRor?": '0,"No error"',
            }
        )

        reset = configure_measurement_statistics(
            reset_transport,
            action="reset",
            channel=1,
            measurement="frequency",
            sample_count=1000,
        )
        stopped = configure_measurement_statistics(
            stop_transport,
            action="stop",
            channel=1,
            measurement="frequency",
            sample_count=1000,
        )

        self.assertEqual(reset["reset_scope"], "all_active_statistics")
        self.assertFalse(stopped["display_enabled"])
        self.assertIn(":MEASure:STATistic:RESet", reset_transport.commands)
        self.assertEqual(
            stop_transport.commands[1],
            ":MEASure:STATistic:DISPlay OFF",
        )

    def test_measurement_statistics_validates_before_io(self) -> None:
        transport = FakeTransport()
        with self.assertRaisesRegex(ValueError, "action"):
            configure_measurement_statistics(
                transport,
                action="wait",
                channel=1,
                measurement="vpp",
                sample_count=1000,
            )
        with self.assertRaisesRegex(ValueError, "sample_count"):
            configure_measurement_statistics(
                transport,
                action="start",
                channel=1,
                measurement="vpp",
                sample_count=1,
            )
        self.assertEqual(transport.commands, [])

    def test_read_timing_measurements_queries_two_sources(self) -> None:
        transport = FakeTransport(
            {
                ":MEASure:ITEM? RRDelay,CHANnel1,CHANnel2": "2.500000E-6",
                ":MEASure:ITEM? FFPHase,CHANnel1,CHANnel2": "9.000000E+1",
            }
        )
        result = read_timing_measurements(
            transport,
            source_channel_a=1,
            source_channel_b=2,
            measurements=["rr_delay", "ff-phase"],
        )
        self.assertEqual(result["rr_delay"]["value"], 2.5e-6)
        self.assertEqual(result["rr_delay"]["unit"], "s")
        self.assertEqual(result["ff_phase"]["value"], 90.0)
        self.assertEqual(result["ff_phase"]["unit"], "deg")
        self.assertEqual(
            transport.commands,
            [
                ":MEASure:ITEM? RRDelay,CHANnel1,CHANnel2",
                ":MEASure:ITEM? FFPHase,CHANnel1,CHANnel2",
            ],
        )

    def test_timing_measurements_validate_before_io(self) -> None:
        transport = FakeTransport()
        with self.assertRaisesRegex(ValueError, "source_channel_b"):
            read_timing_measurements(
                transport,
                source_channel_a=1,
                source_channel_b=5,
            )
        with self.assertRaisesRegex(ValueError, "different channels"):
            read_timing_measurements(
                transport,
                source_channel_a=1,
                source_channel_b=1,
            )
        with self.assertRaisesRegex(ValueError, "Unsupported timing measurement"):
            read_timing_measurements(
                transport,
                source_channel_a=1,
                source_channel_b=2,
                measurements=["frequency"],
            )
        self.assertEqual(transport.commands, [])

    def test_configure_manual_time_cursors_and_read_back(self) -> None:
        transport = FakeTransport(
            {
                ":SYSTem:ERRor?": '0,"No error"',
                ":CURSor:MODE?": "MAN",
                ":CURSor:MANual:TYPE?": "TIME",
                ":CURSor:MANual:SOURce?": "CHAN1",
                ":CURSor:MANual:CAX?": "-5.000000E-4",
                ":CURSor:MANual:CBX?": "5.000000E-4",
                ":CURSor:MANual:AXValue?": "-5.000000E-4",
                ":CURSor:MANual:BXValue?": "5.000000E-4",
                ":CURSor:MANual:XDELta?": "1.000000E-3",
                ":CURSor:MANual:IXDelta?": "1.000000E+3",
            }
        )

        result = configure_cursor_measurement(
            transport,
            mode="manual",
            axis="time",
            source_channel=1,
            cursor_a=-0.0005,
            cursor_b=0.0005,
            settle_s=0,
        )

        self.assertEqual(result["mode"], "manual")
        self.assertEqual(result["axis"], "time")
        self.assertEqual(result["source_a"], "CHAN1")
        self.assertEqual(result["position_a"]["unit"], "s")
        self.assertEqual(result["delta_x"]["value"], 0.001)
        self.assertEqual(result["inverse_delta_x"]["value"], 1000.0)
        self.assertEqual(
            transport.commands[:7],
            [
                "*CLS",
                ":CURSor:MODE MANual",
                ":CURSor:MANual:TYPE TIME",
                ":CURSor:MANual:SOURce CHANnel1",
                ":CURSor:MANual:CAX -0.0005",
                ":CURSor:MANual:CBX 0.0005",
                ":SYSTem:ERRor?",
            ],
        )

    def test_configure_manual_amplitude_cursors_and_read_back(self) -> None:
        transport = FakeTransport(
            {
                ":SYSTem:ERRor?": '0,"No error"',
                ":CURSor:MODE?": "MAN",
                ":CURSor:MANual:TYPE?": "AMPL",
                ":CURSor:MANual:SOURce?": "CHAN2",
                ":CURSor:MANual:CAY?": "-1.000000E-1",
                ":CURSor:MANual:CBY?": "2.000000E-1",
                ":CURSor:MANual:AYValue?": "-1.000000E-1",
                ":CURSor:MANual:BYValue?": "2.000000E-1",
                ":CURSor:MANual:YDELta?": "3.000000E-1",
            }
        )

        result = configure_cursor_measurement(
            transport,
            mode="manual",
            axis="amplitude",
            source_channel=2,
            cursor_a=-0.1,
            cursor_b=0.2,
            settle_s=0,
        )

        self.assertEqual(result["axis"], "amplitude")
        self.assertEqual(result["source_a"], "CHAN2")
        self.assertEqual(result["position_b"]["unit"], "V")
        self.assertEqual(result["delta_y"]["value"], 0.3)
        self.assertNotIn("delta_x", result)

    def test_configure_track_cursors_returns_both_coordinates(self) -> None:
        transport = FakeTransport(
            {
                ":SYSTem:ERRor?": '0,"No error"',
                ":CURSor:MODE?": "TRAC",
                ":CURSor:TRACk:MODE?": "X",
                ":CURSor:TRACk:SOURce1?": "CHAN1",
                ":CURSor:TRACk:SOURce2?": "CHAN2",
                ":CURSor:TRACk:CAX?": "-2.000000E-4",
                ":CURSor:TRACk:CBX?": "3.000000E-4",
                ":CURSor:TRACk:AXValue?": "-2.000000E-4",
                ":CURSor:TRACk:AYValue?": "1.000000E-1",
                ":CURSor:TRACk:BXValue?": "3.000000E-4",
                ":CURSor:TRACk:BYValue?": "2.500000E-1",
                ":CURSor:TRACk:XDELta?": "5.000000E-4",
                ":CURSor:TRACk:IXDelta?": "2.000000E+3",
                ":CURSor:TRACk:YDELta?": "1.500000E-1",
            }
        )

        sleeps: list[float] = []
        result = configure_cursor_measurement(
            transport,
            mode="track",
            axis="time",
            source_channel=1,
            source_channel_b=2,
            cursor_a=-0.0002,
            cursor_b=0.0003,
            settle_s=0.5,
            sleep=sleeps.append,
        )

        self.assertEqual(result["mode"], "track")
        self.assertEqual(result["source_a"], "CHAN1")
        self.assertEqual(result["source_b"], "CHAN2")
        self.assertEqual(result["cursor_a"]["y"]["value"], 0.1)
        self.assertEqual(result["delta_x"]["value"], 0.0005)
        self.assertEqual(result["delta_y"]["value"], 0.15)
        self.assertEqual(sleeps, [0.5])

    def test_configure_cursor_rejects_invalid_inputs_before_io(self) -> None:
        transport = FakeTransport()
        with self.assertRaisesRegex(ValueError, "mode"):
            configure_cursor_measurement(transport, mode="xy")
        with self.assertRaisesRegex(ValueError, "axis"):
            configure_cursor_measurement(transport, axis="diagonal")
        with self.assertRaisesRegex(ValueError, "finite"):
            configure_cursor_measurement(transport, cursor_a=float("nan"))
        with self.assertRaisesRegex(ValueError, "settle_s"):
            configure_cursor_measurement(transport, settle_s=-0.1)
        self.assertEqual(transport.commands, [])

    def test_configure_lan_static_applies_and_checks_errors(self) -> None:
        transport = FakeTransport({":SYSTem:ERRor?": '0,"No error"'})
        configure_lan_static(
            transport,
            ip_address="192.168.42.3",
            subnet_mask="255.255.255.0",
            gateway="192.168.42.2",
            dns="0.0.0.0",
        )
        self.assertEqual(
            transport.commands,
            [
                "*CLS",
                ":LAN:DHCP OFF",
                ":LAN:AUToip OFF",
                ":LAN:MANual ON",
                ":LAN:IPADdress 192.168.42.3",
                ":LAN:SMASk 255.255.255.0",
                ":LAN:GATeway 192.168.42.2",
                ":LAN:DNS 0.0.0.0",
                ":LAN:APPLy",
                ":SYSTem:ERRor?",
            ],
        )

    def test_configure_lan_static_rejects_invalid_ip(self) -> None:
        with self.assertRaisesRegex(ValueError, "ip_address"):
            configure_lan_static(
                FakeTransport(),
                ip_address="192.168.42.999",
                subnet_mask="255.255.255.0",
            )

    def test_read_lan_status_queries_expected_fields(self) -> None:
        transport = FakeTransport(
            {
                ":LAN:STATus?": "CONNECTED",
                ":LAN:DHCP?": "0",
                ":LAN:AUToip?": "0",
                ":LAN:MANual?": "1",
                ":LAN:IPADdress?": "192.168.42.3",
                ":LAN:SMASk?": "255.255.255.0",
                ":LAN:GATeway?": "192.168.42.2",
                ":LAN:DNS?": "0.0.0.0",
                ":LAN:MAC?": "02:00:00:00:00:01",
            }
        )
        status = read_lan_status(transport)
        self.assertEqual(status["status"], "CONNECTED")
        self.assertEqual(status["ip_address"], "192.168.42.3")
        self.assertEqual(status["mac"], "02:00:00:00:00:01")

    def test_capture_screen_image_prefers_display_png(self) -> None:
        transport = FakeTransport(binary_payload=b"\x89PNG\r\n\x1a\nfake")
        image, method = capture_screen_image(transport)
        self.assertEqual(image, b"\x89PNG\r\n\x1a\nfake")
        self.assertEqual(method, "display_png")
        self.assertEqual(transport.commands, [":DISPlay:DATA? PNG", "<BINARY_BLOCK>"])
        self.assertEqual(transport.binary_reads, [False])

    def test_capture_screen_image_falls_back_after_failure(self) -> None:
        transport = FailingBinaryTransport()
        image, method = capture_screen_image(transport)
        self.assertEqual(image, b"\x89PNG\r\n\x1a\nfallback")
        self.assertEqual(method, "display")
        self.assertEqual(
            transport.commands,
            [
                ":DISPlay:DATA? PNG",
                "<BINARY_BLOCK>",
                ":DISPlay:DATA?",
                "<BINARY_BLOCK>",
            ],
        )

    def test_capture_screen_image_rejects_unknown_method(self) -> None:
        with self.assertRaisesRegex(ValueError, "screenshot method"):
            capture_screen_image(FakeTransport(), method="unknown")


if __name__ == "__main__":
    unittest.main()
