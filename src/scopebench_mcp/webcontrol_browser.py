"""Optional Playwright backend for WebControl viewing and gated input."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from math import isfinite
from typing import Iterator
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


@dataclass(frozen=True)
class BrowserPanelInteraction:
    before_image: bytes
    after_image: bytes
    page_url: str
    page_title: str
    selector: str
    width: int
    height: int
    browser_channel: str
    action: str
    start_x: float
    start_y: float
    end_x: float | None
    end_y: float | None
    duration_ms: int
    decoded_packets_before: int
    decoded_packets_after: int
    keyframes_before: int
    keyframes_after: int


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


def validate_webcontrol_action(
    action: str,
    x: float,
    y: float,
    end_x: float | None,
    end_y: float | None,
    duration_ms: int,
) -> None:
    _validate_action(action, x, y, end_x, end_y, duration_ms)


def capture_webcontrol_panel(
    *,
    url: str,
    timeout_ms: int = 15_000,
    settle_ms: int = 1500,
    browser_channel: str = "chromium",
) -> BrowserPanelCapture:
    """Open WebControl headlessly and capture its display canvas without input."""

    _validate_capture_options(url, timeout_ms, settle_ms, browser_channel)
    with _open_panel(
        url=url,
        timeout_ms=timeout_ms,
        browser_channel=browser_channel,
        has_touch=False,
    ) as (page, panel, selector):
        if settle_ms:
            page.wait_for_timeout(settle_ms)
        panel_state = _read_panel_state(page, selector)
        width, height = _panel_dimensions(panel_state)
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


def interact_webcontrol_panel(
    *,
    url: str,
    action: str,
    x: float,
    y: float,
    end_x: float | None = None,
    end_y: float | None = None,
    duration_ms: int = 500,
    timeout_ms: int = 15_000,
    settle_ms: int = 1000,
    browser_channel: str = "chromium",
) -> BrowserPanelInteraction:
    """Send one bounded pointer action and capture before/after evidence."""

    _validate_capture_options(url, timeout_ms, settle_ms, browser_channel)
    _validate_action(action, x, y, end_x, end_y, duration_ms)
    with _open_panel(
        url=url,
        timeout_ms=timeout_ms,
        browser_channel=browser_channel,
        has_touch=action == "tap",
    ) as (page, panel, selector):
        panel_state = _read_panel_state(page, selector)
        width, height = _panel_dimensions(panel_state)
        _validate_panel_coordinates(action, x, y, end_x, end_y, width, height)
        bounding_box = panel.bounding_box()
        if (
            bounding_box is None
            or bounding_box["width"] <= 0
            or bounding_box["height"] <= 0
        ):
            raise RuntimeError("WebControl panel has no usable browser bounding box.")

        before_image = panel.screenshot(type="png", timeout=timeout_ms)
        packets_before = int(panel_state.get("decodedPackets", 0))
        keyframes_before = int(panel_state.get("keyframesObserved", 0))
        start = _browser_point(bounding_box, width, height, x, y)
        destination = None
        if end_x is not None and end_y is not None:
            destination = _browser_point(
                bounding_box, width, height, end_x, end_y
            )

        _perform_action(page, action, start, destination, duration_ms)
        page.wait_for_function(
            "minimum => window.__scopeMcpVideoState && "
            "window.__scopeMcpVideoState.keyframesObserved > minimum",
            arg=keyframes_before,
            timeout=timeout_ms,
        )
        if settle_ms:
            page.wait_for_timeout(settle_ms)
        after_state = _read_panel_state(page, selector)
        after_image = panel.screenshot(type="png", timeout=timeout_ms)

        return BrowserPanelInteraction(
            before_image=before_image,
            after_image=after_image,
            page_url=page.url,
            page_title=page.title(),
            selector=selector,
            width=width,
            height=height,
            browser_channel=browser_channel,
            action=action,
            start_x=x,
            start_y=y,
            end_x=end_x,
            end_y=end_y,
            duration_ms=duration_ms if action == "drag" else 0,
            decoded_packets_before=packets_before,
            decoded_packets_after=int(after_state.get("decodedPackets", 0)),
            keyframes_before=keyframes_before,
            keyframes_after=int(after_state.get("keyframesObserved", 0)),
        )


@contextmanager
def _open_panel(
    *,
    url: str,
    timeout_ms: int,
    browser_channel: str,
    has_touch: bool,
) -> Iterator[tuple[object, object, str]]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "WebControl browser automation requires the optional Playwright "
            "dependency. Install scopebench-mcp[webcontrol], then run "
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
                has_touch=has_touch,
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
                _install_video_observer(page)
                page.wait_for_function(
                    "() => window.__scopeMcpVideoState && "
                    "window.__scopeMcpVideoState.keyframesObserved > 0",
                    timeout=timeout_ms,
                )
                yield page, panel, selector
            finally:
                context.close()
        finally:
            browser.close()


def _install_video_observer(page: object) -> None:
    page.evaluate(
        """() => {
            if (window.__scopeMcpVideoState) return;
            const state = {decodedPackets: 0, keyframesObserved: 0};
            const originalDecode = window.wsavc.decode;
            window.wsavc.decode = function(data) {
                const result = originalDecode.call(this, data);
                state.decodedPackets += 1;
                if (data && data.length > 4 && (data[4] & 0x1f) === 5) {
                    state.keyframesObserved += 1;
                }
                return result;
            };
            window.__scopeMcpVideoState = state;
        }"""
    )


def _read_panel_state(page: object, selector: str) -> dict:
    return page.evaluate(
        """selector => {
            const element = document.querySelector(selector);
            return {
                width: element.width || element.clientWidth,
                height: element.height || element.clientHeight,
                decodedPackets: window.__scopeMcpVideoState.decodedPackets,
                keyframesObserved: window.__scopeMcpVideoState.keyframesObserved,
            };
        }""",
        selector,
    )


def _panel_dimensions(panel_state: dict) -> tuple[int, int]:
    width = int(panel_state.get("width", 0))
    height = int(panel_state.get("height", 0))
    if width <= 0 or height <= 0:
        raise RuntimeError("WebControl panel canvas is visible but has invalid dimensions.")
    return width, height


def _browser_point(
    bounding_box: dict,
    width: int,
    height: int,
    x: float,
    y: float,
) -> tuple[float, float]:
    return (
        float(bounding_box["x"]) + x * float(bounding_box["width"]) / width,
        float(bounding_box["y"]) + y * float(bounding_box["height"]) / height,
    )


def _perform_action(
    page: object,
    action: str,
    start: tuple[float, float],
    destination: tuple[float, float] | None,
    duration_ms: int,
) -> None:
    if action == "click":
        page.mouse.click(*start)
        return
    if action == "tap":
        page.touchscreen.tap(*start)
        return
    if destination is None:
        raise RuntimeError("Drag destination was not resolved.")

    steps = max(2, min(60, duration_ms // 25))
    page.mouse.move(*start)
    page.mouse.down()
    try:
        for step in range(1, steps + 1):
            ratio = step / steps
            current_x = start[0] + (destination[0] - start[0]) * ratio
            current_y = start[1] + (destination[1] - start[1]) * ratio
            page.mouse.move(current_x, current_y)
            page.wait_for_timeout(duration_ms / steps)
    finally:
        page.mouse.up()


def _validate_action(
    action: str,
    x: float,
    y: float,
    end_x: float | None,
    end_y: float | None,
    duration_ms: int,
) -> None:
    if action not in {"click", "tap", "drag"}:
        raise ValueError("action must be click, tap, or drag.")
    for name, value in (("x", x), ("y", y)):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(value)
        ):
            raise ValueError(f"{name} must be a finite panel pixel coordinate.")
        if value < 0:
            raise ValueError(f"{name} must not be negative.")
    if action == "drag":
        if end_x is None or end_y is None:
            raise ValueError("drag requires end_x and end_y.")
        for name, value in (("end_x", end_x), ("end_y", end_y)):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
            ):
                raise ValueError(f"{name} must be a finite panel pixel coordinate.")
            if value < 0:
                raise ValueError(f"{name} must not be negative.")
    elif end_x is not None or end_y is not None:
        raise ValueError("end_x and end_y are only valid for drag actions.")
    if isinstance(duration_ms, bool) or not 100 <= duration_ms <= 3000:
        raise ValueError("duration_ms must be between 100 and 3000.")


def _validate_panel_coordinates(
    action: str,
    x: float,
    y: float,
    end_x: float | None,
    end_y: float | None,
    width: int,
    height: int,
) -> None:
    points = [("start", x, y)]
    if action == "drag" and end_x is not None and end_y is not None:
        points.append(("end", end_x, end_y))
    for label, point_x, point_y in points:
        if point_x >= width or point_y >= height:
            raise ValueError(
                f"{label} coordinate must be inside the {width} x {height} panel."
            )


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
