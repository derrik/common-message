"""Optional JetStream binding. The deployment owns the stream and consumers."""
import asyncio
import threading

import nats
from nats.errors import TimeoutError as NatsTimeout
from nats.js.api import AckPolicy

from common_message import deserialize, serialize, Limits, ResourceLimitError, InvalidPayloadError
from common_message_connectors.errors import (ConfigurationError, ConnectorStateError, TransientError,
                                              DeliveryUncertainError, InvalidDeliveryError)
from common_message_connectors import Delivery, SourceCapabilities, SinkCapabilities


class _Connection:
    """Keep the official async client alive behind the sequential sync contract."""

    def __init__(self, servers, timeout, options):
        if timeout <= 0:
            raise ConfigurationError("timeout must be positive")
        self.timeout = timeout
        self.closed = False
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        self._nc = None
        try:
            self.call(self._connect(servers, options))
        except BaseException:
            self.close()
            raise

    async def _connect(self, servers, options):
        self._nc = await nats.connect(
            servers=servers, connect_timeout=self.timeout,
            allow_reconnect=False, **options
        )
        self.js = self._nc.jetstream(timeout=self.timeout)

    def call(self, coro):
        if self.closed:
            coro.close()
            raise ConnectorStateError("Connector is closed")
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        try:
            return future.result()
        except BaseException:
            future.cancel()
            raise

    async def _shutdown(self):
        if self._nc is not None:
            await self._nc.close()
        pending = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    def close(self):
        if self.closed:
            return
        try:
            self.call(self._shutdown())
        finally:
            self.closed = True
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join()
            self._loop.close()

    def __enter__(self):
        if self.closed:
            raise ConnectorStateError("Connector is closed")
        return self

    def __exit__(self, *_):
        self.close()


class NatsSink(_Connection):
    """Success means JetStream returned a PubAck, not end-user delivery."""
    capabilities = SinkCapabilities(lossless=True, durable_write=False)

    def __init__(self, servers, *, stream, subject, timeout=5.0, limits=Limits(), **options):
        self.limits = limits
        if not stream or not subject or "*" in subject or ">" in subject:
            raise ConfigurationError("A stream and concrete subject are required")
        self.stream, self.subject = stream, subject
        super().__init__(servers, timeout, options)

    async def _publish(self, payload):
        return await self.js.publish(
            self.subject, payload, stream=self.stream, timeout=self.timeout
        )

    def write(self, message):
        if self.closed:
            raise ConnectorStateError("Connector is closed")
        payload = serialize(message, limits=self.limits).encode("utf-8")
        try:
            self.call(self._publish(payload))
        except Exception as exc:
            raise DeliveryUncertainError("JetStream publication failed") from exc


class _Settlement:
    def __init__(self, source, msg):
        self.source, self.msg = source, msg
        self.used = False

    def _settle(self, action):
        if self.used or self.source.closed:
            raise ConnectorStateError("Settlement unavailable")
        self.used = True
        try:
            self.source.call(self._send(action))
        except BaseException as exc:
            self.source.failed = True
            if isinstance(exc, Exception):
                raise DeliveryUncertainError("JetStream settlement failed") from exc
            raise
        finally:
            self.source.outstanding = False

    async def _send(self, action):
        if action == "ack":
            await self.msg.ack_sync(timeout=self.source.timeout)
        elif action == "reject":
            await self.msg.term()
            await self.source._nc.flush(timeout=self.source.timeout)
        else:
            await self.msg.nak(delay=self.source.nak_delay)
            await self.source._nc.flush(timeout=self.source.timeout)

    def ack(self):
        self._settle("ack")

    def nack(self):
        self._settle("nack")


class _RejectedSettlement:
    """No success ack is exposed for an invalid record."""
    def __init__(self, handle):
        self._handle = handle

    def reject(self):
        self._handle._settle("reject")

    def nack(self):
        self._handle.nack()


class NatsSource(_Connection):
    """Bind an existing explicit-ack durable pull consumer."""
    capabilities = SourceCapabilities(live=True, settlement=True, lossless=True)

    def __init__(self, servers, *, stream, consumer, timeout=5.0,
                 nak_delay=5.0, limits=Limits(), recover_invalid=False, **options):
        self.limits = limits
        self.recover_invalid = recover_invalid
        if not stream or not consumer or nak_delay <= 0:
            raise ConfigurationError("stream, consumer and positive nak_delay required")
        self.nak_delay = nak_delay
        self.outstanding = False
        self.failed = False
        super().__init__(servers, timeout, options)
        try:
            self.call(self._bind(stream, consumer))
        except BaseException:
            self.close()
            raise

    async def _bind(self, stream, consumer):
        info = await self.js.consumer_info(stream, consumer)
        config = info.config
        if (config.ack_policy != AckPolicy.EXPLICIT or config.deliver_subject
                or config.durable_name != consumer or config.max_ack_pending != 1):
            raise ConfigurationError("Use a durable pull consumer with explicit ack and max_ack_pending=1")
        self._sub = await self.js.pull_subscribe_bind(consumer=consumer, stream=stream)

    async def _fetch(self):
        while True:
            try:
                messages = await self._sub.fetch(1, timeout=self.timeout)
            except NatsTimeout:
                if not self._nc.is_connected:
                    raise
                continue  # Idle is not EOF.
            if messages:
                return messages[0]

    def read(self):
        if self.closed or self.failed:
            raise ConnectorStateError("Source is closed or failed")
        if self.outstanding:
            raise ConnectorStateError("Settle the outstanding delivery before reading")
        try:
            msg = self.call(self._fetch())
        except BaseException as exc:
            self.failed = True
            if isinstance(exc, Exception):
                raise TransientError("JetStream read failed") from exc
            raise
        try:
            if len(msg.data) > self.limits.max_message_bytes:
                raise ResourceLimitError("max_message_bytes")
            message = deserialize(msg.data.decode("utf-8", errors="strict"), limits=self.limits)
        except ValueError as exc:
            reason = exc if hasattr(exc, "code") else InvalidPayloadError("Invalid UTF-8 payload")
            self.outstanding = self.recover_invalid
            self.failed = not self.recover_invalid
            handle = _RejectedSettlement(_Settlement(self, msg)) if self.recover_invalid else None
            metadata = msg.metadata
            location = f"stream={metadata.stream}, sequence={metadata.sequence.stream}"
            payload = msg.data if len(msg.data) <= self.limits.max_message_bytes else None
            raise InvalidDeliveryError(reason, location=location, payload_size=len(msg.data),
                                       payload=payload, settlement=handle) from exc
        except BaseException:
            self.failed = True
            raise
        self.outstanding = True
        return Delivery(message, _Settlement(self, msg))
