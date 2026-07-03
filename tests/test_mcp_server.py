import asyncio
import importlib.util
import threading
import unittest
from unittest.mock import patch

from scopebench_mcp.mcp_server import create_server
from scopebench_mcp import tool_handlers


MCP_INSTALLED = importlib.util.find_spec("mcp") is not None


@unittest.skipUnless(MCP_INSTALLED, "MCP optional dependency is not installed")
class McpServerSchemaTests(unittest.TestCase):
    def test_registers_network_status_as_twenty_fourth_tool(self) -> None:
        tools = asyncio.run(create_server().list_tools())
        self.assertEqual(len(tools), 24)
        self.assertIn("scope_network_status", {tool.name for tool in tools})

    def test_measurement_schema_enumerates_supported_names(self) -> None:
        tools = asyncio.run(create_server().list_tools())
        measure_tool = next(tool for tool in tools if tool.name == "scope_measure")
        measurement_schema = measure_tool.inputSchema["properties"]["measurements"]
        array_schema = next(
            choice
            for choice in measurement_schema["anyOf"]
            if choice.get("type") == "array"
        )
        self.assertEqual(
            array_schema["items"]["enum"],
            [
                "frequency",
                "freq",
                "period",
                "vpp",
                "vmax",
                "max",
                "vmin",
                "min",
                "mean",
                "average",
                "rms",
                "duty",
                "positive_duty",
                "negative_duty",
                "rise_time",
                "fall_time",
            ],
        )

    def test_timing_measurement_schema_enumerates_supported_names(self) -> None:
        tools = asyncio.run(create_server().list_tools())
        timing_tool = next(
            tool for tool in tools if tool.name == "scope_measure_timing"
        )
        measurement_schema = timing_tool.inputSchema["properties"]["measurements"]
        array_schema = next(
            choice
            for choice in measurement_schema["anyOf"]
            if choice.get("type") == "array"
        )
        self.assertEqual(
            array_schema["items"]["enum"],
            [
                "rr_delay",
                "rf_delay",
                "fr_delay",
                "ff_delay",
                "rr_phase",
                "rf_phase",
                "fr_phase",
                "ff_phase",
            ],
        )

    def test_webcontrol_capture_runs_sync_handler_outside_event_loop(self) -> None:
        caller_thread = threading.get_ident()
        observed = {}

        def fake_capture(**kwargs: object) -> dict:
            with self.assertRaises(RuntimeError):
                asyncio.get_running_loop()
            self.assertNotEqual(threading.get_ident(), caller_thread)
            observed.update(kwargs)
            return {"read_only": True, "host": kwargs["host"]}

        async def invoke() -> object:
            with patch.object(tool_handlers, "scope_webcontrol_capture", fake_capture):
                return await create_server().call_tool(
                    "scope_webcontrol_capture", {"host": "192.0.2.10"}
                )

        asyncio.run(invoke())
        self.assertEqual(observed["host"], "192.0.2.10")

    def test_webcontrol_input_runs_sync_handler_outside_event_loop(self) -> None:
        caller_thread = threading.get_ident()
        observed = {}

        def fake_input(**kwargs: object) -> dict:
            with self.assertRaises(RuntimeError):
                asyncio.get_running_loop()
            self.assertNotEqual(threading.get_ident(), caller_thread)
            observed.update(kwargs)
            return {"confirmed": kwargs["confirm_input"], "host": kwargs["host"]}

        async def invoke() -> object:
            with patch.object(tool_handlers, "scope_webcontrol_input", fake_input):
                return await create_server().call_tool(
                    "scope_webcontrol_input",
                    {
                        "host": "192.0.2.10",
                        "action": "click",
                        "x": 10,
                        "y": 20,
                        "expected_effect": "test",
                        "confirm_input": True,
                    },
                )

        asyncio.run(invoke())
        self.assertTrue(observed["confirm_input"])


if __name__ == "__main__":
    unittest.main()
