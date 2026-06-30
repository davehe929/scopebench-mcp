import asyncio
import importlib.util
import unittest

from scope_mcp.mcp_server import create_server


MCP_INSTALLED = importlib.util.find_spec("mcp") is not None


@unittest.skipUnless(MCP_INSTALLED, "MCP optional dependency is not installed")
class McpServerSchemaTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
