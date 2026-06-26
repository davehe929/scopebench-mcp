from __future__ import annotations

from scope_mcp.transports.base import BaseTransport


class FakeTransport(BaseTransport):
    def __init__(
        self,
        responses: dict[str, str] | None = None,
        binary_payload: bytes | list[bytes] = b"",
        resource: str = "FAKE::DHO804D::INSTR",
    ):
        super().__init__()
        self.responses = responses or {}
        if isinstance(binary_payload, list):
            self.binary_payloads = list(binary_payload)
        else:
            self.binary_payloads = [binary_payload]
        self.resource = resource
        self.commands: list[str] = []
        self.binary_reads: list[bool] = []
        self.opened = False

    def open(self) -> None:
        self.opened = True

    def close(self) -> None:
        self.opened = False

    def write(self, command: str | bytes) -> None:
        if isinstance(command, bytes):
            command = command.decode("ascii")
        self.commands.append(command.strip())

    def read(self, size: int = 65536) -> bytes:
        return b""

    def query(self, command: str, size: int = 4096) -> str:
        command = command.strip()
        self.commands.append(command)
        if command not in self.responses:
            raise KeyError(f"FakeTransport: unexpected query {command!r}")
        return self.responses[command]

    def read_binary_block(self, consume_terminator: bool = False) -> bytes:
        self.commands.append("<BINARY_BLOCK>")
        self.binary_reads.append(consume_terminator)
        if not self.binary_payloads:
            raise RuntimeError("FakeTransport: no binary payload available")
        return self.binary_payloads.pop(0)
