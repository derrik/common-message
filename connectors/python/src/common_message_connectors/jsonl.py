"""Finite file source and single-writer append sink; no broker semantics."""
import os
import stat
from pathlib import Path
from typing import BinaryIO

from common_message import Message, deserialize, serialize, Limits, ResourceLimitError, InvalidPayloadError
from .errors import ConnectorStateError, InvalidDeliveryError, DeliveryUncertainError, TransientError, ConfigurationError
from .contracts import Delivery, SinkCapabilities, SourceCapabilities


def _require_regular(stream: BinaryIO) -> None:
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        raise ValueError("JSONL demonstration requires a regular file")


class JsonlSource:
    capabilities = SourceCapabilities(replay=True, lossless=True)

    def __init__(self, path: str | Path, *, limits: Limits = Limits()):
        self.limits = limits
        self._file = open(path, "rb")
        try:
            _require_regular(self._file)
        except BaseException:
            self._file.close()
            raise
        self._line = 0
        self._eof = False
        self._failed = False

    def read(self) -> Delivery | None:
        if self._file.closed:
            raise ConnectorStateError("Source is closed")
        if self._failed:
            raise ConnectorStateError("Source failed; close it before reopening")
        if self._eof:
            return None
        try:
            raw = self._file.readline(self.limits.max_message_bytes + 3)
        except OSError as exc:
            self._failed = True
            raise TransientError("JSONL read failed") from exc
        if not raw:
            self._eof = True
            return None
        self._line += 1
        try:
            if len(raw) > self.limits.max_message_bytes + 2:
                raise ResourceLimitError("max_message_bytes")
            if not raw.endswith(b"\n"):
                if len(raw) > self.limits.max_message_bytes:
                    raise ResourceLimitError("max_message_bytes")
                raise InvalidPayloadError("Unterminated record")
            payload = raw[:-1]
            if payload.endswith(b"\r"):
                payload = payload[:-1]
            if len(payload) > self.limits.max_message_bytes:
                raise ResourceLimitError("max_message_bytes")
            # The SDK checks JSON grammar, duplicate keys and core validity.
            message = deserialize(payload.decode("utf-8", errors="strict"), limits=self.limits)
        except (ValueError, RecursionError, OverflowError) as exc:
            self._failed = True
            reason = exc if hasattr(exc, "code") else InvalidPayloadError("Invalid JSONL data")
            raise InvalidDeliveryError(reason, location=f"line {self._line}") from exc
        return Delivery(message)

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> "JsonlSource":
        if self._file.closed:
            raise ConnectorStateError("Source is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()


class JsonlSink:
    capabilities = SinkCapabilities(lossless=True)

    def __init__(self, path: str | Path, *, limits: Limits = Limits()):
        self.limits = limits
        self._file = open(path, "a+b", buffering=0)
        try:
            _require_regular(self._file)
            if self._file.seek(0, os.SEEK_END):
                self._file.seek(-1, os.SEEK_END)
                if self._file.read(1) != b"\n":
                    raise ConfigurationError("Refusing to append to an unterminated JSONL file")
            self._file.seek(0, os.SEEK_END)
        except BaseException:
            self._file.close()
            raise
        self._failed = False

    def write(self, message: Message) -> None:
        if self._file.closed:
            raise ConnectorStateError("Sink is closed")
        if self._failed:
            raise ConnectorStateError("Sink failed; inspect output before reopening")
        # Validate/serialize fully before any I/O. No convention validation.
        raw = (serialize(message, limits=self.limits) + "\n").encode("utf-8")
        try:
            if self._file.write(raw) != len(raw):
                raise OSError("Short JSONL write")
            self._file.flush()
        except OSError as exc:
            self._failed = True
            raise DeliveryUncertainError("JSONL write failed: " + str(exc)) from exc

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> "JsonlSink":
        if self._file.closed:
            raise ConnectorStateError("Sink is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
