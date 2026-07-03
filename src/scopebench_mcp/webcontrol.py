"""Read-only discovery helpers for oscilloscope-provided WebControl pages."""

from __future__ import annotations

import http.client
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Callable
from urllib.parse import urljoin


MAX_PROBE_BODY_BYTES = 65_536


@dataclass(frozen=True)
class HTTPProbeResponse:
    status: int
    reason: str
    headers: dict[str, str]
    body: bytes
    truncated: bool


HTTPGet = Callable[[str, int, str, float, int], HTTPProbeResponse]


class _WebControlPageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._in_title = False
        self.title_parts: list[str] = []
        self.links: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag.lower() == "title":
            self._in_title = True
        for name, value in attrs:
            if name.lower() == "href" and value:
                self.links.append(value.strip())

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)

    @property
    def title(self) -> str:
        return " ".join("".join(self.title_parts).split())


def probe_webcontrol(
    *,
    host: str,
    web_port: int = 80,
    timeout_ms: int = 3000,
    http_get: HTTPGet | None = None,
) -> dict:
    """Probe an HTTP root page without sending WebControl input."""

    normalized_host = _validate_target(host, web_port, timeout_ms)
    url = _http_url(normalized_host, web_port)
    result = {
        "transport": "lan",
        "host": normalized_host,
        "web_port": web_port,
        "url": url,
        "reachable": False,
        "http_status": None,
        "http_reason": None,
        "content_type": None,
        "body_bytes_read": 0,
        "body_truncated": False,
        "page_title": None,
        "vendor_detected": False,
        "webcontrol_detected": False,
        "control_page_url": None,
        "evidence": [],
        "read_only": True,
        "note": (
            "This probe performs only HTTP GET / with a bounded response body. "
            "It does not open control WebSockets or send pointer/touch input."
        ),
    }

    getter = http_get or _http_get
    try:
        response = getter(
            normalized_host,
            web_port,
            "/",
            timeout_ms / 1000,
            MAX_PROBE_BODY_BYTES,
        )
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result

    content_type = response.headers.get("content-type", "")
    text = _decode_body(response.body, content_type)
    parser = _WebControlPageParser()
    parser.feed(text)

    lower_text = text.lower()
    lower_title = parser.title.lower()
    vendor_detected = "rigol" in lower_title or "rigol" in lower_text
    webcontrol_marker = "webcontrol" in lower_text or "web control" in lower_text
    control_link = next(
        (link for link in parser.links if "control.html" in link.lower()),
        None,
    )
    control_reference = control_link is not None or "control.html" in lower_text

    evidence = []
    if vendor_detected:
        evidence.append("RIGOL marker")
    if webcontrol_marker:
        evidence.append("WebControl marker")
    if control_reference:
        evidence.append("control page link")
    if "lxi" in lower_text:
        evidence.append("LXI marker")

    control_page_url = None
    if control_link is not None:
        control_page_url = urljoin(url, control_link)
    elif control_reference:
        control_page_url = urljoin(url, "control.html")

    result.update(
        {
            "reachable": True,
            "http_status": response.status,
            "http_reason": response.reason,
            "content_type": content_type or None,
            "body_bytes_read": len(response.body),
            "body_truncated": response.truncated,
            "page_title": parser.title or None,
            "vendor_detected": vendor_detected,
            "webcontrol_detected": webcontrol_marker or control_reference,
            "control_page_url": control_page_url,
            "evidence": evidence,
        }
    )
    return result


def _http_get(
    host: str,
    port: int,
    path: str,
    timeout_s: float,
    max_body_bytes: int,
) -> HTTPProbeResponse:
    connection_host = host[1:-1] if host.startswith("[") and host.endswith("]") else host
    connection = http.client.HTTPConnection(
        connection_host,
        port=port,
        timeout=timeout_s,
    )
    try:
        connection.request(
            "GET",
            path,
            headers={
                "Accept": "text/html,application/xhtml+xml",
                "Connection": "close",
                "User-Agent": "scopebench-mcp-webcontrol-probe/0",
            },
        )
        response = connection.getresponse()
        body = response.read(max_body_bytes + 1)
        truncated = len(body) > max_body_bytes
        if truncated:
            body = body[:max_body_bytes]
        return HTTPProbeResponse(
            status=response.status,
            reason=response.reason,
            headers={name.lower(): value for name, value in response.getheaders()},
            body=body,
            truncated=truncated,
        )
    finally:
        connection.close()


def _validate_target(host: str, web_port: int, timeout_ms: int) -> str:
    normalized_host = host.strip()
    if (
        not normalized_host
        or "://" in normalized_host
        or any(character.isspace() for character in normalized_host)
        or any(character in normalized_host for character in "/\\?#@")
    ):
        raise ValueError("host must be a plain IPv4, IPv6, or hostname value.")
    if isinstance(web_port, bool) or not 1 <= web_port <= 65_535:
        raise ValueError("web_port must be between 1 and 65535.")
    if isinstance(timeout_ms, bool) or not 1 <= timeout_ms <= 60_000:
        raise ValueError("timeout_ms must be between 1 and 60000.")
    return normalized_host


def _http_url(host: str, port: int) -> str:
    url_host = host
    if ":" in url_host and not (url_host.startswith("[") and url_host.endswith("]")):
        url_host = f"[{url_host}]"
    authority = url_host if port == 80 else f"{url_host}:{port}"
    return f"http://{authority}/"


def _decode_body(body: bytes, content_type: str) -> str:
    match = re.search(r"charset\s*=\s*['\"]?([^;\s'\"]+)", content_type, re.I)
    encoding = match.group(1) if match else "utf-8"
    try:
        return body.decode(encoding, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")
