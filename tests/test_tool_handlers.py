from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fakes import FakeTransport
from scopebench_mcp.tool_handlers import (
    parse_idn,
    scope_acquire_memory,
    scope_acquire_screen,
    scope_autoscale,
    scope_capture_pulse,
    scope_capture_single,
    scope_configure_acquisition,
    scope_configure_channel,
    scope_configure_lan_static,
    scope_configure_pulse_trigger,
    scope_configure_timebase,
    scope_configure_trigger,
    scope_control,
    scope_cursor_measure,
    scope_identify,
    scope_list,
    scope_measure,
    scope_measure_statistics,
    scope_measure_timing,
    scope_network_status,
    scope_screenshot,
    scope_status,
    scope_webcontrol_status,
)


def make_responses() -> dict[str, str]:
    return {
        "*IDN?": "RIGOL TECHNOLOGIES,DHO804D,SN123,00.01.05",
        ":TRIGger:STATus?": "RUN",
        ":TRIGger:SWEep?": "SING",
        ":TRIGger:MODE?": "EDGE",
        ":TRIGger:EDGE:SOURce?": "CHAN1",
        ":TRIGger:EDGE:SLOPe?": "POS",
        ":TRIGger:EDGE:LEVel?": "0.14",
        ":TRIGger:PULSe:SOURce?": "CHAN1",
        ":TRIGger:PULSe:POLarity?": "POS",
        ":TRIGger:PULSe:WHEN?": "GRE",
        ":TRIGger:PULSe:LWIDth?": "3.000000E-6",
        ":TRIGger:PULSe:UWIDth?": "5.000000E-6",
        ":TRIGger:PULSe:LEVel?": "1.400000E-1",
        ":TIMebase:MAIN:SCALe?": "0.001",
        ":TIMebase:MAIN:OFFSet?": "0",
        ":ACQuire:TYPE?": "NORM",
        ":ACQuire:MDEPth?": "AUTO",
        ":CHANnel1:DISPlay?": "1",
        ":CHANnel1:SCALe?": "0.05",
        ":CHANnel1:OFFSet?": "0",
        ":CHANnel1:COUPling?": "DC",
        ":CHANnel1:PROBe?": "10",
        ":SYSTem:ERRor?": '0,"No error"',
        ":LAN:STATus?": "CONNECTED",
        ":LAN:DHCP?": "0",
        ":LAN:AUToip?": "0",
        ":LAN:MANual?": "1",
        ":LAN:IPADdress?": "192.168.42.3",
        ":LAN:SMASk?": "255.255.255.0",
        ":LAN:GATeway?": "192.168.42.2",
        ":LAN:DNS?": "0.0.0.0",
        ":LAN:MAC?": "02:00:00:00:00:01",
        ":WAVeform:PREamble?": "0,0,4,0,0.001,0,0,0.1,0,0",
        ":MEASure:ITEM? FREQuency,CHANnel1": "1.000000E+03",
        ":MEASure:ITEM? PERiod,CHANnel1": "1.000000E-03",
        ":MEASure:ITEM? VPP,CHANnel1": "2.500000E+00",
        ":MEASure:ITEM? VAVG,CHANnel1": "1.000000E-01",
        ":MEASure:ITEM? VRMS,CHANnel1": "7.070000E-01",
        ":MEASure:ITEM? PDUTy,CHANnel1": "5.000000E-01",
        ":MEASure:ITEM? RTIMe,CHANnel1": "9.900000E+37",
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


class _FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class ToolHandlerTests(unittest.TestCase):
    def test_parse_idn(self) -> None:
        parsed = parse_idn("RIGOL TECHNOLOGIES,DHO804D,SN123,00.01.05")
        self.assertEqual(parsed["vendor"], "RIGOL TECHNOLOGIES")
        self.assertEqual(parsed["model"], "DHO804D")
        self.assertEqual(parsed["serial"], "SN123")
        self.assertEqual(parsed["firmware"], "00.01.05")

    def test_scope_webcontrol_status_uses_read_only_probe(self) -> None:
        calls = []

        def probe(*, host: str, web_port: int, timeout_ms: int) -> dict:
            calls.append((host, web_port, timeout_ms))
            return {
                "transport": "lan",
                "host": host,
                "web_port": web_port,
                "reachable": True,
                "webcontrol_detected": True,
                "read_only": True,
            }

        result = scope_webcontrol_status(
            host="192.0.2.10",
            web_port=8080,
            timeout_ms=2500,
            webcontrol_probe=probe,
        )

        self.assertEqual(calls, [("192.0.2.10", 8080, 2500)])
        self.assertTrue(result["read_only"])

    def test_scope_webcontrol_status_requires_host(self) -> None:
        with self.assertRaisesRegex(ValueError, "host"):
            scope_webcontrol_status(host="")

    def test_scope_identify_uses_transport_factory(self) -> None:
        result = scope_identify(
            transport_factory=lambda target: FakeTransport(make_responses())
        )
        self.assertEqual(result["instrument"]["model"], "DHO804D")
        self.assertEqual(result["resource"], "FAKE::DHO804D::INSTR")

    def test_scope_list_lan_returns_unverified_configured_target(self) -> None:
        result = scope_list(transport="lan", host="192.0.2.10", port=5555)
        self.assertFalse(result["verified"])
        self.assertEqual(
            result["note"],
            "LAN scope_list returns configured targets only; it does not open or verify the connection in v0.",
        )
        self.assertEqual(
            result["resources"],
            [{"host": "192.0.2.10", "port": 5555, "verified": False}],
        )

    def test_scope_list_lan_without_host_is_unverified_error(self) -> None:
        result = scope_list(transport="lan")
        self.assertFalse(result["verified"])
        self.assertEqual(result["resources"], [])
        self.assertIn("requires an explicit host", result["error"])

    def test_scope_list_usb_returns_parsed_resource_metadata(self) -> None:
        result = scope_list(
            resource_lister=lambda: [
                "USB0::0x1AB1::0x044D::DHO8TEST000001::INSTR",
                "USB0::0x1234::0x5678::OTHER::INSTR",
            ]
        )
        self.assertEqual(result["transport"], "usb")
        self.assertEqual(result["resources"][0]["serial"], "DHO8TEST000001")
        self.assertEqual(result["resources"][0]["vendor_id"], "0x1AB1")
        self.assertTrue(result["resources"][0]["is_rigol_dho_candidate"])
        self.assertFalse(result["resources"][1]["is_rigol_dho_candidate"])

    def test_scope_identify_selects_usb_resource_by_serial(self) -> None:
        targets = []

        def factory(target: dict) -> FakeTransport:
            targets.append(target)
            return FakeTransport(
                make_responses() | {"*IDN?": "RIGOL TECHNOLOGIES,DHO804D,SN_B,FW"},
                resource=target["resource"],
            )

        result = scope_identify(
            serial="SN_B",
            resource_lister=lambda: [
                "USB0::0x1AB1::0x044D::SN_A::INSTR",
                "USB0::0x1AB1::0x044D::SN_B::INSTR",
            ],
            transport_factory=factory,
        )
        self.assertEqual(targets[0]["resource"], "USB0::0x1AB1::0x044D::SN_B::INSTR")
        self.assertEqual(result["instrument"]["serial"], "SN_B")

    def test_scope_identify_rejects_idn_serial_mismatch(self) -> None:
        with self.assertRaisesRegex(ValueError, "does not match requested serial"):
            scope_identify(
                resource="USB0::0x1AB1::0x044D::SN_A::INSTR",
                serial="SN_A",
                transport_factory=lambda target: FakeTransport(
                    make_responses()
                    | {"*IDN?": "RIGOL TECHNOLOGIES,DHO804D,SN_B,FW"},
                    resource=target["resource"],
                ),
            )

    def test_scope_identify_rejects_multiple_usb_candidates_without_target(self) -> None:
        with self.assertRaisesRegex(ValueError, "specify resource or serial"):
            scope_identify(
                resource_lister=lambda: [
                    "USB0::0x1AB1::0x044D::SN_A::INSTR",
                    "USB0::0x1AB1::0x044D::SN_B::INSTR",
                ],
                transport_factory=lambda target: FakeTransport(make_responses()),
            )

    def test_fake_transport_reports_unexpected_query(self) -> None:
        with self.assertRaisesRegex(KeyError, "unexpected query"):
            FakeTransport().query(":UNKNOWN?")

    def test_scope_status_returns_channel_status(self) -> None:
        result = scope_status(
            channel=1,
            transport_factory=lambda target: FakeTransport(make_responses()),
        )
        self.assertEqual(result["channel"], 1)
        self.assertEqual(result["status"]["trigger_status"], "RUN")
        self.assertEqual(result["status"]["channel_scale"], "0.05")

    def test_scope_configure_channel_writes_and_reads_back(self) -> None:
        responses = make_responses() | {":CHANnel1:OFFSet?": "-2.000000E-2"}
        transport = FakeTransport(responses)
        result = scope_configure_channel(
            channel=1,
            enabled=True,
            coupling="dc",
            scale_v_per_div=0.1,
            offset_v=-0.02,
            probe_ratio=10,
            transport_factory=lambda target: transport,
        )
        self.assertEqual(result["status"]["channel_coupling"], "DC")
        self.assertEqual(
            result["position"],
            {
                "axis": "vertical",
                "requested": {"value": -0.02, "unit": "V"},
                "readback": {
                    "value": -0.02,
                    "unit": "V",
                    "raw": "-2.000000E-2",
                    "valid": True,
                },
            },
        )
        self.assertIn(":CHANnel1:SCALe 0.1", transport.commands)
        self.assertIn(":CHANnel1:OFFSet -0.02", transport.commands)
        self.assertIn(":SYSTem:ERRor?", transport.commands)

    def test_scope_configure_timebase_trigger_and_acquisition_handlers(self) -> None:
        responses = make_responses() | {":TIMebase:MAIN:OFFSet?": "0.000000E+0"}
        transport = FakeTransport(responses)
        timebase_result = scope_configure_timebase(
            scale_s_per_div=0.002,
            offset_s=0.0,
            transport_factory=lambda target: transport,
        )
        scope_configure_trigger(
            source_channel=1,
            level_v=0.14,
            slope="positive",
            transport_factory=lambda target: transport,
        )
        result = scope_configure_acquisition(
            acquisition_type="normal",
            memory_depth="AUTO",
            transport_factory=lambda target: transport,
        )
        self.assertEqual(result["status"]["acq_depth"], "AUTO")
        self.assertEqual(
            timebase_result["position"],
            {
                "axis": "horizontal",
                "requested": {"value": 0.0, "unit": "s"},
                "readback": {
                    "value": 0.0,
                    "unit": "s",
                    "raw": "0.000000E+0",
                    "valid": True,
                },
            },
        )
        self.assertIn(":TIMebase:MAIN:SCALe 0.002", transport.commands)
        self.assertIn(":TRIGger:EDGE:LEVel 0.14", transport.commands)
        self.assertIn(":ACQuire:TYPE NORMal", transport.commands)

    def test_scope_configure_pulse_trigger_returns_strict_readback(self) -> None:
        responses = make_responses() | {":TRIGger:MODE?": "PULS"}
        transport = FakeTransport(responses)

        result = scope_configure_pulse_trigger(
            condition="greater_than",
            width_s=3e-6,
            level_v=0.14,
            transport_factory=lambda target: transport,
        )

        self.assertEqual(result["pulse_trigger"]["mode"], "pulse_width")
        self.assertEqual(result["pulse_trigger"]["condition"], "greater_than")
        self.assertEqual(
            result["pulse_trigger"]["limits"]["lower"]["value"], 3e-6
        )
        self.assertIsNone(result["pulse_trigger"]["limits"]["upper"])
        self.assertIn(":TRIGger:PULSe:WHEN GREater", transport.commands)
        self.assertIn(":TRIGger:PULSe:LWIDth 3e-06", transport.commands)

    def test_scope_configure_pulse_trigger_validates_before_opening(self) -> None:
        opened: list[dict] = []

        def factory(target):
            opened.append(target)
            return FakeTransport(make_responses())

        with self.assertRaisesRegex(ValueError, "width_s is required"):
            scope_configure_pulse_trigger(
                condition="less_than",
                transport_factory=factory,
            )

        self.assertEqual(opened, [])

    def test_position_offsets_validate_before_opening_transport(self) -> None:
        opened: list[dict] = []

        def factory(target):
            opened.append(target)
            return FakeTransport(make_responses())

        with self.assertRaisesRegex(ValueError, "offset_v must be a finite number"):
            scope_configure_channel(
                offset_v=float("nan"),
                transport_factory=factory,
            )
        with self.assertRaisesRegex(ValueError, "offset_s must be a finite number"):
            scope_configure_timebase(
                offset_s=True,
                transport_factory=factory,
            )

        self.assertEqual(opened, [])

    def test_scope_configure_channel_reports_error_queue(self) -> None:
        responses = make_responses() | {":SYSTem:ERRor?": '-100,"Command error"'}
        with self.assertRaisesRegex(Exception, "SCPI errors"):
            scope_configure_channel(
                channel=1,
                scale_v_per_div=0.1,
                transport_factory=lambda target: FakeTransport(responses),
            )

    def test_scope_measure_returns_default_measurements(self) -> None:
        result = scope_measure(
            channel=1,
            transport_factory=lambda target: FakeTransport(make_responses()),
        )
        self.assertEqual(result["channel"], 1)
        self.assertEqual(result["measurements"]["frequency"]["value"], 1000.0)
        self.assertEqual(result["measurements"]["frequency"]["unit"], "Hz")
        self.assertEqual(result["measurements"]["duty"]["value"], 0.5)
        self.assertEqual(result["measurements"]["duty"]["unit"], "ratio")
        self.assertNotIn("instrument", result)

    def test_scope_measure_accepts_custom_measurements_and_serial(self) -> None:
        transport = FakeTransport(make_responses())
        result = scope_measure(
            channel=1,
            measurements=["rise-time", "vpp"],
            serial="SN123",
            transport_factory=lambda target: transport,
        )
        self.assertEqual(result["instrument"]["serial"], "SN123")
        self.assertFalse(result["measurements"]["rise_time"]["valid"])
        self.assertEqual(result["measurements"]["vpp"]["value"], 2.5)
        self.assertEqual(
            transport.commands[:3],
            [
                "*IDN?",
                ":MEASure:ITEM? RTIMe,CHANnel1",
                ":MEASure:ITEM? VPP,CHANnel1",
            ],
        )

    def test_scope_measure_reads_multiple_channels(self) -> None:
        responses = make_responses() | {
            ":MEASure:ITEM? FREQuency,CHANnel2": "2.000000E+03",
            ":MEASure:ITEM? VPP,CHANnel2": "1.250000E+00",
        }
        transport = FakeTransport(responses)
        result = scope_measure(
            channels=[1, 2],
            measurements=["frequency", "vpp"],
            transport_factory=lambda target: transport,
        )
        self.assertEqual(result["channels"], [1, 2])
        self.assertEqual(
            result["channel_results"][0]["measurements"]["frequency"]["value"],
            1000.0,
        )
        self.assertEqual(
            result["channel_results"][1]["measurements"]["frequency"]["value"],
            2000.0,
        )
        self.assertEqual(
            transport.commands,
            [
                ":MEASure:ITEM? FREQuency,CHANnel1",
                ":MEASure:ITEM? VPP,CHANnel1",
                ":MEASure:ITEM? FREQuency,CHANnel2",
                ":MEASure:ITEM? VPP,CHANnel2",
            ],
        )

    def test_scope_measure_timing_returns_two_source_values(self) -> None:
        responses = make_responses() | {
            ":MEASure:ITEM? RRDelay,CHANnel1,CHANnel2": "2.500000E-6",
            ":MEASure:ITEM? RRPHase,CHANnel1,CHANnel2": "9.000000E+1",
        }
        result = scope_measure_timing(
            source_channel_a=1,
            source_channel_b=2,
            measurements=["rr_delay", "rr_phase"],
            serial="SN123",
            transport_factory=lambda target: FakeTransport(responses),
        )
        self.assertEqual(result["instrument"]["serial"], "SN123")
        self.assertEqual(result["source_channel_a"], 1)
        self.assertEqual(result["source_channel_b"], 2)
        self.assertEqual(result["measurements"]["rr_delay"]["value"], 2.5e-6)
        self.assertEqual(result["measurements"]["rr_phase"]["unit"], "deg")

    def test_scope_measure_statistics_start_returns_readback(self) -> None:
        responses = make_responses() | {
            ":MEASure:STATistic:DISPlay?": "1",
            ":MEASure:STATistic:COUNt?": "1000",
        }
        transport = FakeTransport(responses)

        result = scope_measure_statistics(
            action="start",
            channel=1,
            measurement="vpp",
            sample_count=1000,
            serial="SN123",
            transport_factory=lambda target: transport,
        )

        self.assertEqual(result["action"], "start")
        self.assertEqual(result["instrument"]["serial"], "SN123")
        self.assertEqual(result["measurement"], "vpp")
        self.assertTrue(result["display_enabled"])
        self.assertEqual(result["configured_count"], 1000)
        self.assertNotIn("statistics", result)

    def test_scope_measure_statistics_read_returns_bounded_snapshot(self) -> None:
        responses = make_responses() | {
            ":MEASure:STATistic:DISPlay?": "1",
            ":MEASure:STATistic:COUNt?": "1000",
            ":MEASure:STATistic:ITEM? CURRent,FREQuency,CHANnel1": "1.001000E+3",
            ":MEASure:STATistic:ITEM? MINimum,FREQuency,CHANnel1": "9.990000E+2",
            ":MEASure:STATistic:ITEM? MAXimum,FREQuency,CHANnel1": "1.003000E+3",
            ":MEASure:STATistic:ITEM? AVERages,FREQuency,CHANnel1": "1.000500E+3",
            ":MEASure:STATistic:ITEM? DEViation,FREQuency,CHANnel1": "1.250000E+0",
            ":MEASure:STATistic:ITEM? CNT,FREQuency,CHANnel1": "2.500000E+2",
        }

        result = scope_measure_statistics(
            action="read",
            channel=1,
            measurement="frequency",
            transport_factory=lambda target: FakeTransport(responses),
        )

        self.assertEqual(result["action"], "read")
        self.assertEqual(result["statistics"]["current"]["value"], 1001.0)
        self.assertEqual(result["statistics"]["stddev"]["unit"], "Hz")
        self.assertEqual(result["statistics"]["count"]["value"], 250)
        self.assertIn("snapshot", result["note"].lower())

    def test_scope_measure_statistics_validates_before_transport_open(self) -> None:
        opened: list[dict] = []

        def factory(target):
            opened.append(target)
            return FakeTransport(make_responses())

        with self.assertRaisesRegex(ValueError, "action"):
            scope_measure_statistics(action="wait", transport_factory=factory)
        with self.assertRaisesRegex(ValueError, "sample_count"):
            scope_measure_statistics(
                action="start",
                sample_count=100001,
                transport_factory=factory,
            )
        self.assertEqual(opened, [])

    def test_multichannel_measurements_validate_before_transport_open(self) -> None:
        opened: list[dict] = []

        def factory(target):
            opened.append(target)
            return FakeTransport(make_responses())

        with self.assertRaisesRegex(ValueError, "channels must not be empty"):
            scope_measure(channels=[], transport_factory=factory)
        with self.assertRaisesRegex(ValueError, "Duplicate channel"):
            scope_measure(channels=[1, 1], transport_factory=factory)
        with self.assertRaisesRegex(ValueError, "different channels"):
            scope_measure_timing(
                source_channel_a=2,
                source_channel_b=2,
                transport_factory=factory,
            )
        with self.assertRaisesRegex(ValueError, "Unsupported timing measurement"):
            scope_measure_timing(
                source_channel_a=1,
                source_channel_b=2,
                measurements=["delay_rr"],
                transport_factory=factory,
            )
        self.assertEqual(opened, [])

    def test_scope_cursor_measure_returns_structured_readback(self) -> None:
        transport = FakeTransport(make_responses())
        result = scope_cursor_measure(
            mode="manual",
            axis="time",
            source_channel=1,
            cursor_a=-0.0005,
            cursor_b=0.0005,
            settle_s=0,
            serial="SN123",
            transport_factory=lambda target: transport,
        )

        self.assertEqual(result["instrument"]["serial"], "SN123")
        self.assertEqual(result["cursor"]["mode"], "manual")
        self.assertEqual(result["cursor"]["delta_x"]["value"], 0.001)
        self.assertEqual(result["requested"]["cursor_a"], -0.0005)
        self.assertNotIn("raw_values", result)

    def test_scope_cursor_measure_validates_before_transport_open(self) -> None:
        opened = []

        def factory(target: dict) -> FakeTransport:
            opened.append(target)
            return FakeTransport(make_responses())

        with self.assertRaisesRegex(ValueError, "finite"):
            scope_cursor_measure(
                cursor_a=float("inf"),
                settle_s=0,
                transport_factory=factory,
            )

        self.assertEqual(opened, [])

    def test_scope_configure_lan_static_requires_confirmation(self) -> None:
        with self.assertRaisesRegex(ValueError, "confirm_network_change"):
            scope_configure_lan_static(
                ip_address="192.168.42.3",
                transport_factory=lambda target: FakeTransport(make_responses()),
            )

    def test_scope_configure_lan_static_applies_and_returns_readback(self) -> None:
        transport = FakeTransport(make_responses())
        result = scope_configure_lan_static(
            ip_address="192.168.42.3",
            subnet_mask="255.255.255.0",
            gateway="192.168.42.2",
            dns="0.0.0.0",
            confirm_network_change=True,
            serial="SN123",
            transport_factory=lambda target: transport,
        )
        self.assertEqual(result["instrument"]["serial"], "SN123")
        self.assertEqual(result["lan_status"]["status"], "CONNECTED")
        self.assertEqual(result["lan_status"]["ip_address"], "192.168.42.3")
        self.assertIn("ARP/ping", result["note"])
        self.assertEqual(
            transport.commands[:11],
            [
                "*IDN?",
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

    def test_scope_network_status_reads_and_verifies_lan_identity(self) -> None:
        transports = []
        opened_scopes = []

        def factory(target: dict) -> FakeTransport:
            transports.append(target)
            if target["transport"] == "usb":
                scope = FakeTransport(
                    make_responses(), resource="USB::SN123::INSTR"
                )
            else:
                scope = FakeTransport(
                    {"*IDN?": "RIGOL TECHNOLOGIES,DHO804D,SN123,00.01.05"},
                    resource="",
                )
            opened_scopes.append(scope)
            return scope

        result = scope_network_status(
            serial="SN123",
            verify_lan=True,
            transport_factory=factory,
        )

        self.assertTrue(result["read_only"])
        self.assertEqual(result["instrument"]["serial"], "SN123")
        self.assertEqual(result["lan_status"]["ip_address"], "192.168.42.3")
        self.assertEqual(result["lan_status"]["mode"], "manual")
        self.assertTrue(result["lan_status"]["connected"])
        self.assertTrue(result["lan_verification"]["attempted"])
        self.assertTrue(result["lan_verification"]["reachable"])
        self.assertTrue(result["lan_verification"]["identity_match"])
        self.assertEqual(
            [(target["transport"], target.get("host")) for target in transports],
            [("usb", None), ("lan", "192.168.42.3")],
        )
        self.assertNotIn(":LAN:APPLy", opened_scopes[0].commands)
        self.assertTrue(
            all(
                command == "*IDN?" or command.endswith("?")
                for command in opened_scopes[0].commands
            )
        )

    def test_scope_network_status_can_skip_lan_verification(self) -> None:
        opened = []

        def factory(target: dict) -> FakeTransport:
            opened.append(target)
            return FakeTransport(make_responses())

        result = scope_network_status(
            serial="SN123",
            verify_lan=False,
            transport_factory=factory,
        )

        self.assertFalse(result["lan_verification"]["attempted"])
        self.assertIn("disabled", result["lan_verification"]["reason"])
        self.assertEqual(len(opened), 1)

    def test_scope_network_status_reports_lan_identity_mismatch(self) -> None:
        def factory(target: dict) -> FakeTransport:
            if target["transport"] == "usb":
                return FakeTransport(make_responses())
            return FakeTransport(
                {"*IDN?": "RIGOL TECHNOLOGIES,DHO804D,OTHER,00.01.05"}
            )

        result = scope_network_status(
            serial="SN123",
            verify_lan=True,
            transport_factory=factory,
        )

        self.assertTrue(result["lan_verification"]["reachable"])
        self.assertFalse(result["lan_verification"]["identity_match"])
        self.assertEqual(
            result["lan_verification"]["instrument"]["serial"], "OTHER"
        )

    def test_scope_network_status_skips_invalid_lan_address(self) -> None:
        responses = make_responses() | {
            ":LAN:STATus?": "DISCONNECTED",
            ":LAN:IPADdress?": "0.0.0.0",
        }
        opened = []

        def factory(target: dict) -> FakeTransport:
            opened.append(target)
            return FakeTransport(responses)

        result = scope_network_status(
            serial="SN123",
            verify_lan=True,
            transport_factory=factory,
        )

        self.assertFalse(result["lan_status"]["connected"])
        self.assertFalse(result["lan_verification"]["attempted"])
        self.assertIn("usable", result["lan_verification"]["reason"])
        self.assertEqual(len(opened), 1)

    def test_scope_network_status_returns_unreachable_lan_evidence(self) -> None:
        def factory(target: dict) -> FakeTransport:
            if target["transport"] == "usb":
                return FakeTransport(make_responses())
            raise OSError("connection refused")

        result = scope_network_status(
            serial="SN123",
            verify_lan=True,
            transport_factory=factory,
        )

        self.assertTrue(result["lan_verification"]["attempted"])
        self.assertFalse(result["lan_verification"]["reachable"])
        self.assertEqual(result["lan_verification"]["error_type"], "OSError")
        self.assertIn("connection refused", result["lan_verification"]["error"])

    def test_scope_autoscale_requires_confirmation(self) -> None:
        with self.assertRaisesRegex(ValueError, "confirm_physical_setup"):
            scope_autoscale(
                transport_factory=lambda target: FakeTransport(make_responses()),
            )

    def test_scope_autoscale_writes_command_and_returns_readback(self) -> None:
        transport = FakeTransport(make_responses())
        result = scope_autoscale(
            channel=1,
            confirm_physical_setup=True,
            wait_s=0,
            serial="SN123",
            transport_factory=lambda target: transport,
        )
        self.assertEqual(result["instrument"]["serial"], "SN123")
        self.assertEqual(result["status"]["channel_scale"], "0.05")
        self.assertIn(":AUToset", transport.commands)
        self.assertIn(":SYSTem:ERRor?", transport.commands)
        self.assertIn("starting point", result["note"])

    def test_scope_control_writes_action_and_returns_readback(self) -> None:
        transport = FakeTransport(make_responses())
        result = scope_control(
            action="run",
            channel=1,
            wait_s=0,
            serial="SN123",
            transport_factory=lambda target: transport,
        )
        self.assertEqual(result["instrument"]["serial"], "SN123")
        self.assertEqual(result["action"], "run")
        self.assertEqual(result["wait_s"], 0)
        self.assertEqual(result["status"]["channel_scale"], "0.05")
        self.assertIn(":RUN", transport.commands)
        self.assertIn(":SYSTem:ERRor?", transport.commands)
        self.assertLess(
            transport.commands.index(":RUN"),
            transport.commands.index(":TRIGger:STATus?"),
        )

    def test_scope_control_rejects_unknown_action(self) -> None:
        with self.assertRaisesRegex(ValueError, "action"):
            scope_control(
                action="pause",
                wait_s=0,
                transport_factory=lambda target: FakeTransport(make_responses()),
            )

    def test_scope_control_rejects_negative_wait(self) -> None:
        with self.assertRaisesRegex(ValueError, "wait_s"):
            scope_control(
                action="run",
                wait_s=-1,
                transport_factory=lambda target: FakeTransport(make_responses()),
            )

    def test_scope_capture_single_waits_and_writes_evidence(self) -> None:
        responses = make_responses() | {
            ":TRIGger:STATus?": ["RUN", "WAIT", "TD", "STOP", "STOP"],
        }
        transport = FakeTransport(
            responses,
            binary_payload=[
                bytes([0, 1, 2, 3]),
                b"\x89PNG\r\n\x1a\nsingle",
            ],
        )
        clock = _FakeClock()

        with tempfile.TemporaryDirectory() as tmpdir:
            result = scope_capture_single(
                channel=1,
                points=4,
                trigger_timeout_s=1,
                poll_interval_s=0.1,
                captures_dir=tmpdir,
                capture_name="single_capture",
                serial="SN123",
                transport_factory=lambda target: transport,
                monotonic=clock.monotonic,
                sleep=clock.sleep,
            )

            metadata = json.loads(
                Path(result["files"]["metadata"]).read_text(encoding="utf-8")
            )

        self.assertTrue(result["triggered"])
        self.assertFalse(result["timed_out"])
        self.assertFalse(result["run_after_capture"])
        self.assertEqual(result["points"], 4)
        self.assertEqual(result["status"]["trigger_status"], "STOP")
        self.assertNotIn(":RUN", transport.commands)
        self.assertLess(
            transport.commands.index(":SINGle"),
            transport.commands.index(":WAVeform:DATA?"),
        )
        self.assertEqual(metadata["operation"]["type"], "single_trigger_capture")
        self.assertTrue(metadata["operation"]["triggered"])
        self.assertEqual(
            [item["status"] for item in metadata["operation"]["state_transitions"]],
            ["WAIT", "TD", "STOP"],
        )

    def test_scope_capture_single_timeout_stops_without_capture(self) -> None:
        responses = make_responses() | {
            ":TRIGger:STATus?": ["RUN", "WAIT", "WAIT", "WAIT", "STOP"],
        }
        transport = FakeTransport(responses)
        clock = _FakeClock()

        result = scope_capture_single(
            channel=1,
            trigger_timeout_s=0.2,
            poll_interval_s=0.1,
            transport_factory=lambda target: transport,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        )

        self.assertFalse(result["triggered"])
        self.assertTrue(result["timed_out"])
        self.assertTrue(result["timeout_stop_sent"])
        self.assertEqual(result["status"]["trigger_status"], "STOP")
        self.assertNotIn("files", result)
        self.assertIn(":STOP", transport.commands)
        self.assertNotIn(":WAVeform:DATA?", transport.commands)

    def test_scope_capture_single_reads_multiple_channels_from_one_stopped_event(self) -> None:
        responses = make_responses() | {
            ":TRIGger:STATus?": [
                "RUN",
                "RUN",
                "WAIT",
                "TD",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
            ],
            ":CHANnel2:DISPlay?": "1",
            ":CHANnel2:SCALe?": "0.05",
            ":CHANnel2:OFFSet?": "0",
            ":CHANnel2:COUPling?": "DC",
            ":CHANnel2:PROBe?": "10",
        }
        transport = FakeTransport(
            responses,
            binary_payload=[
                bytes([0, 1, 2, 3]),
                bytes([3, 2, 1, 0]),
                b"\x89PNG\r\n\x1a\nmulti",
            ],
        )
        clock = _FakeClock()

        with tempfile.TemporaryDirectory() as tmpdir:
            result = scope_capture_single(
                channels=[1, 2],
                points=8,
                trigger_timeout_s=1,
                poll_interval_s=0.1,
                captures_dir=tmpdir,
                capture_name="multi_single",
                serial="SN123",
                transport_factory=lambda target: transport,
                monotonic=clock.monotonic,
                sleep=clock.sleep,
            )
            metadata = json.loads(
                Path(result["files"]["metadata"]).read_text(encoding="utf-8")
            )

        self.assertEqual(result["channels"], [1, 2])
        self.assertEqual(result["requested_points"], 8)
        self.assertEqual(result["alignment"]["points"], 4)
        self.assertEqual([item["channel"] for item in result["channel_results"]], [1, 2])
        self.assertEqual(result["event_coherence"]["single_arm_count"], 1)
        self.assertTrue(result["event_coherence"]["stopped_during_all_reads"])
        self.assertEqual(transport.commands.count(":SINGle"), 1)
        self.assertEqual(transport.commands.count(":WAVeform:DATA?"), 2)
        self.assertNotIn(":RUN", transport.commands)
        self.assertEqual(
            [item["channel"] for item in metadata["channel_results"]],
            [1, 2],
        )
        self.assertEqual(metadata["operation"]["requested_points"], 8)

    def test_scope_capture_single_multichannel_restores_run_after_read_failure(self) -> None:
        responses = make_responses() | {
            ":TRIGger:STATus?": [
                "RUN",
                "RUN",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "RUN",
                "RUN",
            ],
            ":CHANnel2:DISPlay?": "1",
            ":CHANnel2:SCALe?": "0.05",
            ":CHANnel2:OFFSet?": "0",
            ":CHANnel2:COUPling?": "DC",
            ":CHANnel2:PROBe?": "10",
        }
        transport = FakeTransport(
            responses,
            binary_payload=[bytes([0, 1, 2, 3]), b""],
        )
        clock = _FakeClock()

        with self.assertRaisesRegex(Exception, "did not contain any points"):
            scope_capture_single(
                channels=[1, 2],
                points=4,
                trigger_timeout_s=1,
                poll_interval_s=0.1,
                run_after_capture=True,
                transport_factory=lambda target: transport,
                monotonic=clock.monotonic,
                sleep=clock.sleep,
            )

        self.assertEqual(transport.commands.count(":SINGle"), 1)
        self.assertIn(":RUN", transport.commands)
        self.assertGreater(
            transport.commands.index(":RUN"),
            transport.commands.index(":WAVeform:DATA?"),
        )

    def test_scope_capture_single_multichannel_requires_displayed_channels(self) -> None:
        responses = make_responses() | {
            ":TRIGger:STATus?": ["RUN", "RUN"],
            ":CHANnel2:DISPlay?": "0",
            ":CHANnel2:SCALe?": "0.05",
            ":CHANnel2:OFFSet?": "0",
            ":CHANnel2:COUPling?": "DC",
            ":CHANnel2:PROBe?": "10",
        }
        transport = FakeTransport(responses)

        with self.assertRaisesRegex(ValueError, "enable CH2"):
            scope_capture_single(
                channels=[1, 2],
                transport_factory=lambda target: transport,
            )

        self.assertNotIn(":SINGle", transport.commands)

    def test_scope_capture_single_can_restore_run(self) -> None:
        responses = make_responses() | {
            ":TRIGger:STATus?": [
                "RUN",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "TD",
                "TD",
            ],
        }
        transport = FakeTransport(
            responses,
            binary_payload=[bytes([0, 1, 2, 3]), b"\x89PNG\r\n\x1a\nsingle"],
        )
        clock = _FakeClock()

        with tempfile.TemporaryDirectory() as tmpdir:
            result = scope_capture_single(
                points=4,
                run_after_capture=True,
                captures_dir=tmpdir,
                transport_factory=lambda target: transport,
                monotonic=clock.monotonic,
                sleep=clock.sleep,
            )

        self.assertTrue(result["triggered"])
        self.assertTrue(result["run_after_capture"])
        self.assertEqual(result["status_after_restore"]["trigger_status"], "TD")
        self.assertGreater(
            transport.commands.index(":RUN"),
            transport.commands.index(":WAVeform:DATA?"),
        )

    def test_scope_capture_single_restores_run_after_capture_failure(self) -> None:
        responses = make_responses() | {
            ":TRIGger:STATus?": [
                "RUN",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "RUN",
                "RUN",
            ],
        }
        transport = FakeTransport(responses, binary_payload=b"")
        clock = _FakeClock()

        with self.assertRaisesRegex(Exception, "did not contain any points"):
            scope_capture_single(
                points=4,
                run_after_capture=True,
                transport_factory=lambda target: transport,
                monotonic=clock.monotonic,
                sleep=clock.sleep,
            )

        self.assertIn(":RUN", transport.commands)
        self.assertGreater(
            transport.commands.index(":RUN"),
            transport.commands.index(":WAVeform:DATA?"),
        )

    def test_scope_capture_single_validates_before_opening_transport(self) -> None:
        def fail_factory(target):
            self.fail("transport should not open")

        with self.assertRaisesRegex(ValueError, "trigger_timeout_s"):
            scope_capture_single(
                trigger_timeout_s=0,
                transport_factory=fail_factory,
            )
        with self.assertRaisesRegex(ValueError, "poll_interval_s"):
            scope_capture_single(
                poll_interval_s=0,
                transport_factory=fail_factory,
            )
        with self.assertRaisesRegex(ValueError, "100000"):
            scope_capture_single(
                points=100_001,
                transport_factory=fail_factory,
            )
        with self.assertRaisesRegex(ValueError, "at least two"):
            scope_capture_single(
                channels=[1],
                transport_factory=fail_factory,
            )
        with self.assertRaisesRegex(ValueError, "Duplicate channel"):
            scope_capture_single(
                channels=[1, 1],
                transport_factory=fail_factory,
            )

    def test_scope_capture_pulse_configures_before_single_and_writes_evidence(self) -> None:
        responses = make_responses() | {
            ":TRIGger:MODE?": ["EDGE", "PULS", "PULS"],
            ":TRIGger:STATus?": ["RUN", "WAIT", "STOP", "STOP"],
        }
        transport = FakeTransport(
            responses,
            binary_payload=[
                bytes([0, 1, 2, 3]),
                b"\x89PNG\r\n\x1a\npulse",
            ],
        )
        clock = _FakeClock()

        with tempfile.TemporaryDirectory() as tmpdir:
            result = scope_capture_pulse(
                condition="greater_than",
                source_channel=1,
                polarity="positive",
                width_s=3e-6,
                level_v=0.14,
                points=4,
                trigger_timeout_s=1,
                poll_interval_s=0.1,
                captures_dir=tmpdir,
                capture_name="pulse_single",
                serial="SN123",
                transport_factory=lambda target: transport,
                monotonic=clock.monotonic,
                sleep=clock.sleep,
            )
            metadata = json.loads(
                Path(result["files"]["metadata"]).read_text(encoding="utf-8")
            )

        self.assertTrue(result["triggered"])
        self.assertEqual(
            result["trigger_configuration"]["condition"], "greater_than"
        )
        self.assertEqual(
            result["trigger_configuration"]["limits"]["lower"]["value"],
            3e-6,
        )
        self.assertLess(
            transport.commands.index(":TRIGger:PULSe:WHEN GREater"),
            transport.commands.index(":SINGle"),
        )
        self.assertEqual(
            metadata["operation"]["type"], "pulse_width_single_capture"
        )
        self.assertEqual(
            metadata["operation"]["trigger_configuration"]["mode"],
            "pulse_width",
        )
        self.assertIn("remains configured", result["note"])

    def test_scope_capture_pulse_timeout_returns_configuration_without_capture(self) -> None:
        responses = make_responses() | {
            ":TRIGger:MODE?": ["EDGE", "PULS", "PULS"],
            ":TRIGger:STATus?": ["RUN", "WAIT", "WAIT", "WAIT", "STOP"],
            ":TRIGger:PULSe:WHEN?": "LESS",
        }
        transport = FakeTransport(responses)
        clock = _FakeClock()

        result = scope_capture_pulse(
            condition="less_than",
            source_channel=1,
            polarity="negative",
            width_s=5e-6,
            level_v=0.14,
            trigger_timeout_s=0.2,
            poll_interval_s=0.1,
            transport_factory=lambda target: transport,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        )

        self.assertTrue(result["timed_out"])
        self.assertEqual(
            result["trigger_configuration"]["condition"], "less_than"
        )
        self.assertNotIn(":WAVeform:DATA?", transport.commands)
        self.assertIn(":STOP", transport.commands)

    def test_scope_capture_pulse_validates_before_opening_transport(self) -> None:
        def fail_factory(target):
            self.fail("transport should not open")

        with self.assertRaisesRegex(ValueError, "width_s is required"):
            scope_capture_pulse(
                condition="greater_than",
                transport_factory=fail_factory,
            )
        with self.assertRaisesRegex(ValueError, "must include source_channel"):
            scope_capture_pulse(
                condition="greater_than",
                source_channel=1,
                width_s=3e-6,
                channels=[2, 3],
                transport_factory=fail_factory,
            )

    def test_scope_capture_pulse_adds_same_event_chunked_memory_evidence(self) -> None:
        responses = make_responses() | {
            ":TRIGger:MODE?": ["EDGE", "PULS", "PULS", "PULS"],
            ":TRIGger:STATus?": [
                "RUN",
                "WAIT",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
            ],
            ":ACQuire:MDEPth?": "10",
            ":WAVeform:PREamble?": [
                "0,0,4,0,0.001,0,0,0.1,0,0",
                "0,0,4,0,0.0001,0,0,0.1,0,0",
                "0,0,2,0,0.0001,0,0,0.1,0,0",
            ],
        }
        transport = FakeTransport(
            responses,
            binary_payload=[
                bytes([0, 1, 2, 3]),
                bytes([0, 1, 2, 3]),
                bytes([4, 5]),
            ],
        )
        clock = _FakeClock()

        with tempfile.TemporaryDirectory() as tmpdir:
            result = scope_capture_pulse(
                condition="greater_than",
                source_channel=1,
                width_s=3e-6,
                level_v=0.14,
                points=4,
                memory_points=6,
                memory_max_points=6,
                memory_chunk_points=4,
                memory_max_duration_s=5,
                captures_dir=tmpdir,
                capture_name="pulse_with_memory",
                include_screenshot=False,
                trigger_timeout_s=1,
                poll_interval_s=0.1,
                transport_factory=lambda target: transport,
                monotonic=clock.monotonic,
                sleep=clock.sleep,
            )
            screen_metadata = json.loads(
                Path(result["files"]["metadata"]).read_text(encoding="utf-8")
            )
            memory_metadata = json.loads(
                Path(result["memory_evidence"]["files"]["metadata"]).read_text(
                    encoding="utf-8"
                )
            )

        memory = result["memory_evidence"]
        self.assertEqual(memory["points"], 6)
        self.assertEqual(memory["chunks_completed"], 2)
        self.assertTrue(memory["complete"])
        self.assertEqual(transport.commands.count(":SINGle"), 1)
        self.assertEqual(transport.commands.count(":WAVeform:DATA?"), 3)
        self.assertEqual(
            Path(memory["files"]["directory"]).parent,
            Path(result["files"]["directory"]),
        )
        self.assertEqual(
            screen_metadata["operation"]["memory_evidence"]["event_id"],
            memory["event_id"],
        )
        self.assertEqual(
            memory_metadata["operation"]["event_id"], memory["event_id"]
        )
        self.assertTrue(memory_metadata["operation"]["same_single_event"])

    def test_scope_capture_pulse_validates_memory_limits_before_opening(self) -> None:
        def fail_factory(target):
            self.fail("transport should not open")

        with self.assertRaisesRegex(ValueError, "above memory_max_points"):
            scope_capture_pulse(
                condition="greater_than",
                width_s=3e-6,
                memory_points=10,
                memory_max_points=5,
                transport_factory=fail_factory,
            )

    def test_scope_capture_pulse_memory_failure_preserves_progress_and_restores_run(self) -> None:
        responses = make_responses() | {
            ":TRIGger:MODE?": ["EDGE", "PULS", "PULS", "PULS", "PULS", "PULS"],
            ":TRIGger:STATus?": [
                "RUN",
                "WAIT",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "STOP",
                "TD",
                "TD",
            ],
            ":ACQuire:MDEPth?": "10",
            ":WAVeform:PREamble?": [
                "0,0,4,0,0.001,0,0,0.1,0,0",
                "0,0,4,0,0.0001,0,0,0.1,0,0",
                "0,0,2,0,0.0001,0,0,0.1,0,0",
            ],
        }
        transport = FakeTransport(
            responses,
            binary_payload=[
                bytes([0, 1, 2, 3]),
                bytes([0, 1, 2, 3]),
                b"",
            ],
        )
        clock = _FakeClock()

        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaisesRegex(Exception, "did not contain any points"):
                scope_capture_pulse(
                    condition="greater_than",
                    source_channel=1,
                    width_s=3e-6,
                    points=4,
                    memory_points=6,
                    memory_max_points=6,
                    memory_chunk_points=4,
                    run_after_capture=True,
                    captures_dir=tmpdir,
                    capture_name="pulse_memory_partial",
                    include_screenshot=False,
                    trigger_timeout_s=1,
                    poll_interval_s=0.1,
                    transport_factory=lambda target: transport,
                    monotonic=clock.monotonic,
                    sleep=clock.sleep,
                )
            metadata = json.loads(
                (Path(tmpdir) / "pulse_memory_partial" / "memory" / "metadata.json").read_text(
                    encoding="utf-8"
                )
            )

        self.assertFalse(metadata["progress"]["complete"])
        self.assertEqual(metadata["progress"]["points_written"], 4)
        self.assertEqual(metadata["progress"]["chunks_completed"], 1)
        self.assertIn(":RUN", transport.commands)
        self.assertGreater(
            transport.commands.index(":RUN"),
            transport.commands.index(":WAVeform:DATA?"),
        )

    def test_scope_acquire_screen_writes_capture_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = scope_acquire_screen(
                channel=1,
                points=8,
                captures_dir=tmpdir,
                capture_name="mcp_capture",
                transport_factory=lambda target: FakeTransport(
                    make_responses(),
                    binary_payload=[
                        bytes([0, 1, 2, 3]),
                        b"\x89PNG\r\n\x1a\nfake",
                    ],
                ),
            )
            self.assertEqual(result["instrument"]["serial"], "SN123")
            self.assertEqual(result["requested_points"], 8)
            self.assertEqual(result["points"], 4)
            self.assertEqual(result["summary"]["vpp_v"], 0.30000000000000004)

            metadata_path = Path(result["files"]["metadata"])
            csv_path = Path(result["files"]["waveform_csv"])
            preview_path = Path(result["files"]["preview_image"])
            screen_path = Path(result["files"]["screen_image"])
            self.assertTrue(metadata_path.exists())
            self.assertTrue(csv_path.exists())
            self.assertTrue(preview_path.exists())
            self.assertTrue(screen_path.exists())
            self.assertEqual(screen_path.read_bytes(), b"\x89PNG\r\n\x1a\nfake")
            self.assertEqual(result["screenshot_method"], "display_png")

            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["instrument"]["model"], "DHO804D")
            self.assertEqual(metadata["status"]["trigger_status"], "RUN")
            self.assertEqual(metadata["operation"]["requested_points"], 8)

    def test_scope_acquire_screen_rejects_large_screen_requests(self) -> None:
        with self.assertRaises(ValueError):
            scope_acquire_screen(
                points=100_001,
                transport_factory=lambda target: FakeTransport(make_responses()),
            )

    def test_scope_acquire_memory_writes_capture_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            responses = make_responses() | {
                ":TRIGger:STATus?": "STOP",
                ":ACQuire:MDEPth?": "1.000E+3",
                ":WAVeform:PREamble?": "0,2,4,1,0.000001,0,0,0.02,0,0",
            }
            transport = FakeTransport(
                responses,
                binary_payload=bytes([10, 20, 30, 40]),
            )
            result = scope_acquire_memory(
                channel=1,
                start=5,
                points=4,
                captures_dir=tmpdir,
                capture_name="memory_capture",
                serial="SN123",
                transport_factory=lambda target: transport,
            )
            self.assertEqual(result["capture_mode"], "memory_raw")
            self.assertEqual(result["start"], 5)
            self.assertEqual(result["stop"], 8)
            self.assertEqual(result["points"], 4)
            self.assertEqual(result["available_points"], 1000)
            self.assertEqual(result["chunks_completed"], 1)
            self.assertTrue(result["complete"])
            self.assertNotIn("raw", result)
            self.assertNotIn("volts", result)
            self.assertIn(":WAVeform:MODE RAW", transport.commands)
            self.assertNotIn(":STOP", transport.commands)

            metadata_path = Path(result["files"]["metadata"])
            csv_path = Path(result["files"]["waveform_csv"])
            preview_path = Path(result["files"]["preview_image"])
            self.assertTrue(metadata_path.exists())
            self.assertTrue(csv_path.exists())
            self.assertTrue(preview_path.exists())

            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["instrument"]["serial"], "SN123")
            self.assertEqual(metadata["waveform"]["points"], 4)

    def test_scope_acquire_memory_reads_multiple_bounded_chunks(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            responses = make_responses() | {
                ":TRIGger:STATus?": "STOP",
                ":ACQuire:MDEPth?": "1.000E+3",
                ":WAVeform:PREamble?": [
                    "0,2,3,1,0.000001,0,0,0.02,0,0",
                    "0,2,2,1,0.000001,0,0,0.02,0,0",
                ],
            }
            transport = FakeTransport(
                responses,
                binary_payload=[bytes([10, 20, 30]), bytes([40, 50])],
            )

            result = scope_acquire_memory(
                channel=1,
                start=5,
                points=5,
                chunk_points=3,
                max_capture_bytes=2_000_000,
                captures_dir=tmpdir,
                capture_name="chunked_memory",
                serial="SN123",
                transport_factory=lambda target: transport,
            )

            metadata = json.loads(
                Path(result["files"]["metadata"]).read_text(encoding="utf-8")
            )

        self.assertEqual(result["start"], 5)
        self.assertEqual(result["stop"], 9)
        self.assertEqual(result["points"], 5)
        self.assertEqual(result["chunks_completed"], 2)
        self.assertEqual(transport.commands.count(":WAVeform:DATA?"), 2)
        self.assertIn(":WAVeform:STARt 5", transport.commands)
        self.assertIn(":WAVeform:STOP 7", transport.commands)
        self.assertIn(":WAVeform:STARt 8", transport.commands)
        self.assertIn(":WAVeform:STOP 9", transport.commands)
        self.assertEqual(metadata["limits"]["chunk_points"], 3)
        self.assertTrue(metadata["progress"]["complete"])

    def test_scope_acquire_memory_rejects_range_beyond_available_depth(self) -> None:
        responses = make_responses() | {
            ":TRIGger:STATus?": "STOP",
            ":ACQuire:MDEPth?": "1.000E+2",
        }
        transport = FakeTransport(responses)

        with self.assertRaisesRegex(ValueError, "available memory depth"):
            scope_acquire_memory(
                start=90,
                points=20,
                transport_factory=lambda target: transport,
            )

        self.assertNotIn(":WAVeform:DATA?", transport.commands)

    def test_scope_acquire_memory_preserves_progress_when_duration_expires(self) -> None:
        responses = make_responses() | {
            ":TRIGger:STATus?": "STOP",
            ":ACQuire:MDEPth?": "1.000E+3",
            ":WAVeform:PREamble?": "0,2,4,1,0.000001,0,0,0.02,0,0",
        }
        transport = FakeTransport(
            responses,
            binary_payload=[bytes([10, 20, 30, 40])],
        )
        clock_values = iter([0.0, 0.0, 0.0, 2.0])

        with tempfile.TemporaryDirectory() as tmpdir:
            metadata_path = Path(tmpdir) / "timed_capture" / "metadata.json"
            with self.assertRaisesRegex(RuntimeError, "partial evidence"):
                scope_acquire_memory(
                    points=8,
                    chunk_points=4,
                    max_duration_s=1.0,
                    max_capture_bytes=2_000_000,
                    captures_dir=tmpdir,
                    capture_name="timed_capture",
                    transport_factory=lambda target: transport,
                    monotonic=lambda: next(clock_values),
                )
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

        self.assertFalse(metadata["progress"]["complete"])
        self.assertEqual(metadata["progress"]["points_written"], 4)
        self.assertEqual(metadata["progress"]["chunks_completed"], 1)
        self.assertIn("max_duration_s=1", metadata["progress"]["error"])

    def test_scope_acquire_memory_rejects_disk_budget_before_open(self) -> None:
        def fail_factory(target):
            self.fail("transport should not open")

        with self.assertRaisesRegex(ValueError, "max_capture_bytes"):
            scope_acquire_memory(
                points=10,
                max_capture_bytes=1_000,
                transport_factory=fail_factory,
            )

    def test_scope_acquire_memory_rejects_large_requests(self) -> None:
        with self.assertRaisesRegex(ValueError, "above max_points"):
            scope_acquire_memory(
                points=100_001,
                max_points=100_000,
                transport_factory=lambda target: FakeTransport(make_responses()),
            )

    def test_scope_screenshot_writes_screen_only_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            transport = FakeTransport(
                make_responses(),
                binary_payload=b"\x89PNG\r\n\x1a\nscreen",
            )
            result = scope_screenshot(
                captures_dir=tmpdir,
                capture_name="screen_only",
                screenshot_method="display_png",
                transport_factory=lambda target: transport,
            )
            screen_path = Path(result["files"]["screen_image"])
            metadata_path = Path(result["files"]["metadata"])
            self.assertEqual(result["screenshot_method"], "display_png")
            self.assertEqual(screen_path.read_bytes(), b"\x89PNG\r\n\x1a\nscreen")
            self.assertTrue(metadata_path.exists())
            self.assertNotIn(":WAVeform:DATA?", transport.commands)


if __name__ == "__main__":
    unittest.main()
