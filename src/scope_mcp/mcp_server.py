"""MCP server entrypoint for scope-mcp."""

from __future__ import annotations

from scope_mcp import tool_handlers


def create_server():
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError(
            "The MCP Python SDK is required to run the server. "
            "Install this package with the MCP extra, for example: pip install 'mcp[cli]>=1.27,<2'."
        ) from exc

    mcp = FastMCP("scope-mcp")

    @mcp.tool()
    def scope_list(
        transport: str = "usb",
        resource: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """List discoverable or configured scope targets."""

        return tool_handlers.scope_list(
            transport=transport,
            resource=resource,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_identify(
        transport: str = "usb",
        resource: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """Identify a connected oscilloscope."""

        return tool_handlers.scope_identify(
            transport=transport,
            resource=resource,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_status(
        channel: int = 1,
        transport: str = "usb",
        resource: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
    ) -> dict:
        """Read common oscilloscope status fields."""

        return tool_handlers.scope_status(
            channel=channel,
            transport=transport,
            resource=resource,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
        )

    @mcp.tool()
    def scope_acquire_screen(
        channel: int = 1,
        points: int = 1000,
        captures_dir: str = "captures",
        capture_name: str | None = None,
        transport: str = "usb",
        resource: str | None = None,
        host: str | None = None,
        port: int = 5555,
        timeout_ms: int = 5000,
        include_screenshot: bool = True,
        screenshot_method: str = "auto",
    ) -> dict:
        """Acquire a screen waveform and save capture evidence files."""

        return tool_handlers.scope_acquire_screen(
            channel=channel,
            points=points,
            captures_dir=captures_dir,
            capture_name=capture_name,
            transport=transport,
            resource=resource,
            host=host,
            port=port,
            timeout_ms=timeout_ms,
            include_screenshot=include_screenshot,
            screenshot_method=screenshot_method,
        )

    return mcp


def main() -> None:
    create_server().run()


if __name__ == "__main__":
    main()
