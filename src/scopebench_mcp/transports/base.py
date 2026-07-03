"""Transport interface shared by scope drivers."""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import Iterator


class TransportError(RuntimeError):
    """Base error for transport failures."""


class BaseTransport(ABC):
    """Small SCPI transport interface.

    Implementations own a per-connection reentrant lock. Driver code can wrap
    multi-command transactions with ``locked()`` so responses cannot be
    interleaved when an MCP server receives concurrent tool calls.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()

    def __enter__(self) -> "BaseTransport":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    @contextmanager
    def locked(self) -> Iterator[None]:
        with self._lock:
            yield

    @abstractmethod
    def open(self) -> None:
        """Open the transport connection."""

    @abstractmethod
    def close(self) -> None:
        """Close the transport connection."""

    @abstractmethod
    def write(self, command: str | bytes) -> None:
        """Write a command without waiting for a response."""

    @abstractmethod
    def read(self, size: int = 65536) -> bytes:
        """Read bytes from the transport."""

    @abstractmethod
    def query(self, command: str, size: int = 4096) -> str:
        """Write a command and read a text response."""

    @abstractmethod
    def read_binary_block(self, consume_terminator: bool = False) -> bytes:
        """Read an IEEE 488.2 binary block."""
