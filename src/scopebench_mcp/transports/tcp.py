"""Raw TCP SCPI transport."""

from __future__ import annotations

import socket

from scopebench_mcp.transports.base import BaseTransport, TransportError


class TcpTransportError(TransportError):
    """Error raised for TCP transport failures."""


class TCPTransport(BaseTransport):
    def __init__(
        self,
        host: str,
        port: int = 5555,
        timeout_s: float = 5.0,
        terminator_timeout_s: float = 0.1,
    ):
        super().__init__()
        self.host = host
        self.port = port
        self.timeout_s = timeout_s
        self.terminator_timeout_s = terminator_timeout_s
        self.sock: socket.socket | None = None

    def open(self) -> None:
        self.sock = socket.create_connection((self.host, self.port), self.timeout_s)
        self.sock.settimeout(self.timeout_s)

    def close(self) -> None:
        if self.sock is not None:
            sock = self.sock
            self.sock = None
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()

    def _socket(self) -> socket.socket:
        if self.sock is None:
            raise TcpTransportError("TCP transport is not open.")
        return self.sock

    def write(self, command: str | bytes) -> None:
        with self.locked():
            if isinstance(command, str):
                command = command.encode("ascii")
            self._socket().sendall(command)

    def read(self, size: int = 65536) -> bytes:
        with self.locked():
            data = self._socket().recv(size)
            if not data:
                raise TcpTransportError("TCP connection closed while reading.")
            return data

    def _read_exact(self, size: int) -> bytes:
        chunks: list[bytes] = []
        received = 0
        while received < size:
            chunk = self._socket().recv(size - received)
            if not chunk:
                raise TcpTransportError(
                    f"TCP connection closed while reading {size} bytes."
                )
            chunks.append(chunk)
            received += len(chunk)
        return b"".join(chunks)

    def _read_line(self, size: int) -> bytes:
        chunks: list[bytes] = []
        received = 0
        while received < size:
            chunk = self._socket().recv(1)
            if not chunk:
                raise TcpTransportError("TCP connection closed while reading a line.")
            chunks.append(chunk)
            received += len(chunk)
            if chunk == b"\n":
                break
        return b"".join(chunks)

    def query(self, command: str, size: int = 4096) -> str:
        with self.locked():
            if not command.endswith("\n"):
                command += "\n"
            self.write(command)
            return self._read_line(size).decode("ascii", errors="replace").strip()

    def read_binary_block(self, consume_terminator: bool = False) -> bytes:
        with self.locked():
            first_byte = self._read_exact(1)
            while first_byte in (b"\r", b"\n"):
                first_byte = self._read_exact(1)
            first = first_byte + self._read_exact(1)
            if not first.startswith(b"#"):
                return first + self.read()

            try:
                digit_count = int(chr(first[1]))
            except ValueError as exc:
                raise TcpTransportError(f"Invalid binary block header: {first!r}") from exc

            length_bytes = self._read_exact(digit_count)
            payload_len = int(length_bytes.decode("ascii"))
            payload = self._read_exact(payload_len)

            # Raw TCP is a byte stream, so leave it aligned for the next SCPI
            # transaction. This bounded socket read is safe here but must not
            # be imposed on message-oriented transports such as USB/VISA.
            terminator = self._read_optional_terminator()
            if terminator not in (b"", b"\n", b"\r\n"):
                return payload + terminator
            return payload

    def _read_optional_terminator(self) -> bytes:
        sock = self._socket()
        previous_timeout = sock.gettimeout()
        try:
            sock.settimeout(self.terminator_timeout_s)
            first = sock.recv(1)
            if first != b"\r":
                return first
            second = sock.recv(1)
            return first + second
        except socket.timeout:
            return b""
        finally:
            sock.settimeout(previous_timeout)
