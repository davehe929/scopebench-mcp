"""Windows VISA transport using ``visa64.dll`` directly."""

from __future__ import annotations

import ctypes

from scopebench_mcp.transports.base import BaseTransport, TransportError


VI_SUCCESS_MAX_CNT = 0x3FFF0006
VI_ATTR_TMO_VALUE = 0x3FFF001A
DEFAULT_VENDOR = "0x1AB1"
DEFAULT_PRODUCT = "0x044D"


ViSession = ctypes.c_uint32
ViFindList = ctypes.c_uint32
ViUInt32 = ctypes.c_uint32


class VisaError(TransportError):
    """Error raised for VISA transport failures."""


def parse_usb_resource(resource: str) -> dict[str, str | bool]:
    """Parse a USB VISA resource string into agent-friendly fields."""

    parts = resource.split("::")
    parsed: dict[str, str | bool] = {
        "resource": resource,
        "bus": parts[0] if parts and parts[0].upper().startswith("USB") else "",
        "vendor_id": parts[1] if len(parts) > 1 else "",
        "product_id": parts[2] if len(parts) > 2 else "",
        "serial": parts[3] if len(parts) > 3 else "",
        "interface": parts[4] if len(parts) > 4 else "",
    }
    parsed["is_usb"] = bool(parsed["bus"])
    parsed["is_rigol_dho_candidate"] = (
        str(parsed["vendor_id"]).upper() == DEFAULT_VENDOR.upper()
        and str(parsed["product_id"]).upper() == DEFAULT_PRODUCT.upper()
    )
    return parsed


def describe_usb_resource(resource: str, serial_filter: str | None = None) -> dict:
    """Return a structured description for a USB VISA resource."""

    parsed = parse_usb_resource(resource)
    if serial_filter is not None:
        parsed["matches_serial"] = _serial_matches(
            str(parsed.get("serial", "")),
            serial_filter,
        )
    return parsed


def describe_usb_resources(
    resources: list[str],
    serial_filter: str | None = None,
) -> list[dict]:
    return [
        describe_usb_resource(resource, serial_filter=serial_filter)
        for resource in resources
    ]


def select_usb_resource(
    resources: list[str],
    *,
    resource: str | None = None,
    serial: str | None = None,
) -> str:
    """Select one USB resource without silently choosing among ambiguous scopes."""

    if resource is not None:
        if serial is not None:
            parsed = parse_usb_resource(resource)
            parsed_serial = str(parsed.get("serial", ""))
            if parsed_serial and not _serial_matches(parsed_serial, serial):
                raise VisaError(
                    f"USB resource serial {parsed_serial!r} does not match "
                    f"requested serial {serial!r}."
                )
        return resource

    if serial is not None:
        matches = [
            item
            for item in resources
            if _serial_matches(str(parse_usb_resource(item).get("serial", "")), serial)
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise VisaError(
                f"Multiple USB resources match serial {serial!r}; specify resource."
            )
        raise VisaError(f"No USB resource found for serial {serial!r}.")

    rigol_candidates = [
        item
        for item in resources
        if bool(parse_usb_resource(item).get("is_rigol_dho_candidate"))
    ]
    if len(rigol_candidates) == 1:
        return rigol_candidates[0]
    if len(rigol_candidates) > 1:
        raise VisaError(
            "Multiple matching USB scope resources found; specify resource or serial."
        )

    if len(resources) == 1:
        return resources[0]
    if len(resources) > 1:
        raise VisaError("Multiple VISA resources found; specify resource or serial.")
    raise VisaError(
        "No VISA instruments found. Check that the scope is powered on and connected."
    )


def _serial_matches(actual: str, expected: str) -> bool:
    return actual.strip().upper() == expected.strip().upper()


class VisaTransport(BaseTransport):
    def __init__(
        self,
        resource: str | None = None,
        timeout_ms: int = 5000,
        open_instrument: bool = True,
    ):
        super().__init__()
        self.visa = ctypes.WinDLL("visa64.dll")
        self.rm = ViSession(0)
        self.instr = ViSession(0)
        self.resource = resource
        self.timeout_ms = timeout_ms
        self.open_instrument = open_instrument

    def open(self) -> None:
        self._check(self.visa.viOpenDefaultRM(ctypes.byref(self.rm)), "viOpenDefaultRM")
        if not self.open_instrument:
            return
        if self.resource is None:
            self.resource = self.find_rigol_resource()
        self._check(
            self.visa.viOpen(
                self.rm,
                ctypes.c_char_p(self.resource.encode("ascii")),
                0,
                self.timeout_ms,
                ctypes.byref(self.instr),
            ),
            f"viOpen {self.resource}",
        )
        self.visa.viSetAttribute(self.instr, VI_ATTR_TMO_VALUE, self.timeout_ms)

    def close(self) -> None:
        if self.instr.value:
            self.visa.viClose(self.instr)
            self.instr = ViSession(0)
        if self.rm.value:
            self.visa.viClose(self.rm)
            self.rm = ViSession(0)

    def _check(self, status: int, what: str) -> None:
        if status < 0:
            raise VisaError(f"{what} failed with VISA status {status}")

    def list_resources(self) -> list[str]:
        find_list = ViFindList(0)
        count = ViUInt32(0)
        desc = ctypes.create_string_buffer(512)
        status = self.visa.viFindRsrc(
            self.rm,
            ctypes.c_char_p(b"?*INSTR"),
            ctypes.byref(find_list),
            ctypes.byref(count),
            desc,
        )
        if status < 0:
            return []
        resources = [desc.value.decode("ascii", errors="replace")]
        for _ in range(count.value - 1):
            buf = ctypes.create_string_buffer(512)
            self._check(self.visa.viFindNext(find_list, buf), "viFindNext")
            resources.append(buf.value.decode("ascii", errors="replace"))
        self.visa.viClose(find_list)
        return resources

    def find_rigol_resource(self) -> str:
        resources = self.list_resources()
        for resource in resources:
            upper = resource.upper()
            if DEFAULT_VENDOR.upper() in upper and DEFAULT_PRODUCT.upper() in upper:
                return resource
        if not resources:
            raise VisaError(
                "No VISA instruments found. Check that the DHO804D is powered on, "
                "connected to the rear USB DEVICE port, and shown as a USB Test and "
                "Measurement Device (IVI)."
            )
        return resources[0]

    def write(self, command: str | bytes) -> None:
        with self.locked():
            if isinstance(command, str):
                command = command.encode("ascii")
            written = ViUInt32(0)
            self._check(
                self.visa.viWrite(
                    self.instr,
                    ctypes.c_char_p(command),
                    len(command),
                    ctypes.byref(written),
                ),
                f"viWrite {command!r}",
            )

    def _read_with_status(self, size: int = 65536) -> tuple[bytes, int]:
        buf = ctypes.create_string_buffer(size)
        received = ViUInt32(0)
        status = self.visa.viRead(self.instr, buf, size, ctypes.byref(received))
        self._check(status, "viRead")
        return buf.raw[: received.value], status

    def read(self, size: int = 65536) -> bytes:
        with self.locked():
            data, _ = self._read_with_status(size)
            return data

    def query(self, command: str, size: int = 4096) -> str:
        with self.locked():
            if not command.endswith("\n"):
                command += "\n"
            self.write(command)
            data, _ = self._read_with_status(size)
            return data.decode("ascii", errors="replace").strip()

    def read_binary_block(self, consume_terminator: bool = False) -> bytes:
        with self.locked():
            first, status = self._read_with_status(2)
            if len(first) < 2:
                raise VisaError(
                    "Truncated binary block header while reading from instrument. "
                    f"Expected 2 bytes, received {len(first)} bytes."
                )
            if not first.startswith(b"#"):
                chunks = [first]
                while status == VI_SUCCESS_MAX_CNT:
                    chunk, status = self._read_with_status(65536)
                    chunks.append(chunk)
                return b"".join(chunks)

            try:
                digit_count = int(chr(first[1]))
            except ValueError as exc:
                raise VisaError(f"Invalid binary block header: {first!r}") from exc
            length_bytes = b""
            while len(length_bytes) < digit_count:
                chunk, _ = self._read_with_status(digit_count - len(length_bytes))
                length_bytes += chunk
            payload_len = int(length_bytes.decode("ascii"))

            chunks: list[bytes] = []
            received = 0
            while received < payload_len:
                chunk, _ = self._read_with_status(min(65536, payload_len - received))
                chunks.append(chunk)
                received += len(chunk)

            # Keep VISA reads exact even when a caller requests terminator
            # consumption. On DHO804D firmware 00.01.05, reading one byte past
            # the declared payload can hang or restart the scope application.
            return b"".join(chunks)
