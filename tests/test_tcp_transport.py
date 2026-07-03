from __future__ import annotations

import socket
import sys
import threading
import time
import unittest
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scopebench_mcp.transports.tcp import TCPTransport


def run_one_shot_server(handler: Callable[[socket.socket], None]) -> tuple[str, int]:
    ready = threading.Event()
    address: list[tuple[str, int]] = []

    def server_main() -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(("127.0.0.1", 0))
            server.listen(1)
            address.append(server.getsockname())
            ready.set()
            conn, _ = server.accept()
            with conn:
                handler(conn)

    thread = threading.Thread(target=server_main, daemon=True)
    thread.start()
    if not ready.wait(2):
        raise RuntimeError("Test TCP server did not start.")
    return address[0]


def run_multi_connection_server(
    handler: Callable[[socket.socket, int], None],
    *,
    connections: int,
) -> tuple[str, int]:
    ready = threading.Event()
    address: list[tuple[str, int]] = []

    def server_main() -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(("127.0.0.1", 0))
            server.listen(connections)
            address.append(server.getsockname())
            ready.set()
            for index in range(connections):
                conn, _ = server.accept()
                with conn:
                    handler(conn, index)

    thread = threading.Thread(target=server_main, daemon=True)
    thread.start()
    if not ready.wait(2):
        raise RuntimeError("Test TCP server did not start.")
    return address[0]


class TCPTransportTests(unittest.TestCase):
    def test_query_writes_newline_and_reads_line(self) -> None:
        seen: list[bytes] = []

        def handler(conn: socket.socket) -> None:
            seen.append(conn.recv(1024))
            conn.sendall(b"RIGOL TECHNOLOGIES,DHO804D,SN,FW\n")

        host, port = run_one_shot_server(handler)
        with TCPTransport(host, port, timeout_s=1.0) as transport:
            response = transport.query("*IDN?")

        self.assertEqual(response, "RIGOL TECHNOLOGIES,DHO804D,SN,FW")
        self.assertEqual(seen, [b"*IDN?\n"])

    def test_read_binary_block_consumes_newline_before_next_query(self) -> None:
        seen: list[bytes] = []

        def handler(conn: socket.socket) -> None:
            conn.sendall(b"#14abcd\n")
            seen.append(conn.recv(1024))
            conn.sendall(b"READY\n")

        host, port = run_one_shot_server(handler)
        with TCPTransport(host, port, timeout_s=1.0) as transport:
            self.assertEqual(transport.read_binary_block(), b"abcd")
            self.assertEqual(transport.query("*IDN?"), "READY")

        self.assertEqual(seen, [b"*IDN?\n"])

    def test_read_binary_block_can_consume_newline_terminator_when_requested(self) -> None:
        def handler(conn: socket.socket) -> None:
            conn.sendall(b"#14abcd\n")

        host, port = run_one_shot_server(handler)
        with TCPTransport(host, port, timeout_s=1.0) as transport:
            self.assertEqual(
                transport.read_binary_block(consume_terminator=True),
                b"abcd",
            )

    def test_read_binary_block_tolerates_a_leading_newline(self) -> None:
        def handler(conn: socket.socket) -> None:
            conn.sendall(b"\n#14abcd\n")

        host, port = run_one_shot_server(handler)
        with TCPTransport(host, port, timeout_s=1.0) as transport:
            self.assertEqual(
                transport.read_binary_block(consume_terminator=True),
                b"abcd",
            )

    def test_read_binary_block_does_not_wait_full_timeout_for_missing_terminator(self) -> None:
        def handler(conn: socket.socket) -> None:
            conn.sendall(b"#14abcd")
            time.sleep(0.4)

        host, port = run_one_shot_server(handler)
        started = time.monotonic()
        with TCPTransport(
            host,
            port,
            timeout_s=1.0,
            terminator_timeout_s=0.02,
        ) as transport:
            self.assertEqual(transport.read_binary_block(), b"abcd")
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 0.25)

    def test_query_can_reconnect_quickly(self) -> None:
        seen: list[bytes] = []

        def handler(conn: socket.socket, index: int) -> None:
            seen.append(conn.recv(1024))
            conn.sendall(f"RIGOL TECHNOLOGIES,DHO804D,SN{index},FW\n".encode("ascii"))

        host, port = run_multi_connection_server(handler, connections=2)
        responses = []
        for _ in range(2):
            with TCPTransport(host, port, timeout_s=1.0) as transport:
                responses.append(transport.query("*IDN?"))

        self.assertEqual(
            responses,
            [
                "RIGOL TECHNOLOGIES,DHO804D,SN0,FW",
                "RIGOL TECHNOLOGIES,DHO804D,SN1,FW",
            ],
        )
        self.assertEqual(seen, [b"*IDN?\n", b"*IDN?\n"])


if __name__ == "__main__":
    unittest.main()
