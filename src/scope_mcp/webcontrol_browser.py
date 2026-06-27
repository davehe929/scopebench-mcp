"""Optional Playwright backend for read-only WebControl panel capture."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit


SUPPORTED_BROWSER_CHANNELS = {"chromium", "chrome", "msedge"}


@dataclass(frozen=True)
class BrowserPanelCapture:
    image: bytes
    page_url: str
    page_title: str
    selector: str
    width: int
    height: int
    browser_channel: str
    decoded_packets: int
    keyframes_observed: int


def validate_browser_channel(browser_channel: str) -> None:
    if browser_channel not in SUPPORTED_BROWSER_CHANNELS:
        supported = ", ".join(sorted(SUPPORTED_BROWSER_CHANNELS))
        raise ValueError(f"browser_channel must be one of: {supported}.")


def validate_control_page_origin(url: str, host: str, web_port: int) -> None:
    parsed = urlsplit(url)
    expected_host = host.strip().strip("[]").lower()
    actual_host = (parsed.hostname or "").lower()
    try:
        actual_port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("control page URL contains an invalid port.") from exc
    if (
        parsed.scheme != "http"
        or actual_host != expected_host
        or actual_port != web_port
    ):
        raise RuntimeError(
            "Discovered WebControl page must use the requested scope HTTP origin."
        )


def capture_webcontrol_panel(
    *,
    url: str,
    timeout_ms: int = 15_000,
    settle_ms: int = 1500,
    browser_channel: str = "chromium",
) -> BrowserPanelCapture:
    """Open WebControl headlessly and capture its display canvas without input."""

    _validate_capture_options(url, timeout_ms, settle_ms, browser_channel)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "WebControl browser capture requires the optional Playwright "
            "dependency. Install scope-mcp[webcontrol], then run "
            "'playwright install chromium'."
        ) from exc

    selector = "#pic"
    with sync_playwright() as playwright:
        launch_options = {"headless": True}
        if browser_channel != "chromium":
            launch_options["channel"] = browser_channel
        browser = playwright.chromium.launch(**launch_options)
        try:
            context = browser.new_context(
                viewport={"width": 1280, "height": 720},
                device_scale_factor=1,
            )
            try:
                page = context.new_page()
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                panel = page.locator(selector)
                panel.wait_for(state="visible", timeout=timeout_ms)
                page.wait_for_function(
                    "() => window.wsavc && typeof window.wsavc.decode === 'function'",
                    timeout=timeout_ms,
                )
                page.evaluate(
                    """() => {
                        if (window.__scopeMcpVideoState) return;
                        const state = {decodedPackets: 0, keyframesObserved: 0};
                        const originalDecode = window.wsavc.decode;
                        window.wsavc.decode = function(data) {
                            const result = originalDecode.call(this, data);
                            state.decodedPackets += 1;
                            if (
                                data && data.length > 4 &&
                                (data[4] & 0x1f) === 5
                            ) {
                                state.keyframesObserved += 1;
                            }
                            return result;
                        };
                        window.__scopeMcpVideoState = state;
                    }"""
                )
                page.wait_for_function(
                    "() => window.__scopeMcpVideoState && "
                    "window.__scopeMcpVideoState.keyframesObserved > 0",
                    timeout=timeout_ms,
                )
                if settle_ms:
                    page.wait_for_timeout(settle_ms)
                panel_state = page.evaluate(
                    """selector => {
                        const element = document.querySelector(selector);
                        return {
                            width: element.width || element.clientWidth,
                            height: element.height || element.clientHeight,
                            decodedPackets: window.__scopeMcpVideoState.decodedPackets,
                            keyframesObserved:
                                window.__scopeMcpVideoState.keyframesObserved,
                        };
                    }""",
                    selector,
                )
                width = int(panel_state.get("width", 0))
                height = int(panel_state.get("height", 0))
                if width <= 0 or height <= 0:
                    raise RuntimeError(
                        "WebControl panel canvas is visible but has invalid dimensions."
                    )
                image = panel.screenshot(type="png", timeout=timeout_ms)
                return BrowserPanelCapture(
                    image=image,
                    page_url=page.url,
                    page_title=page.title(),
                    selector=selector,
                    width=width,
                    height=height,
                    browser_channel=browser_channel,
                    decoded_packets=int(panel_state.get("decodedPackets", 0)),
                    keyframes_observed=int(panel_state.get("keyframesObserved", 0)),
                )
            finally:
                context.close()
        finally:
            browser.close()


def _validate_capture_options(
    url: str,
    timeout_ms: int,
    settle_ms: int,
    browser_channel: str,
) -> None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("url must be an absolute HTTP or HTTPS URL.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("url must not contain embedded credentials.")
    if isinstance(timeout_ms, bool) or not 1 <= timeout_ms <= 60_000:
        raise ValueError("timeout_ms must be between 1 and 60000.")
    if isinstance(settle_ms, bool) or not 0 <= settle_ms <= 30_000:
        raise ValueError("settle_ms must be between 0 and 30000.")
    validate_browser_channel(browser_channel)
