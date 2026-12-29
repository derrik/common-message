"""Minimal optional synchronous Python binding of the connector contract."""
from dataclasses import dataclass
from typing import Protocol

from common_message import Message


@dataclass(frozen=True)
class SourceCapabilities:
    replay: bool = False
    live: bool = False
    settlement: bool = False
    lossless: bool = False


@dataclass(frozen=True)
class SinkCapabilities:
    lossless: bool = False
    durable_write: bool = False


class Settlement(Protocol):
    """Transport-owned handle; semantics are documented by its implementation."""

    def ack(self) -> None: ...
    def nack(self) -> None: ...


@dataclass(frozen=True)
class Delivery:
    message: Message
    settlement: Settlement | None = None


class Source(Protocol):
    @property
    def capabilities(self) -> SourceCapabilities: ...
    def read(self) -> Delivery | None: ...
    def close(self) -> None: ...


class Sink(Protocol):
    @property
    def capabilities(self) -> SinkCapabilities: ...
    def write(self, message: Message) -> None: ...
    def close(self) -> None: ...
