"""Optional JetStream binding. The deployment owns the stream and consumers."""
import asyncio
import threading

import nats
from nats.errors import TimeoutError as NatsTimeout
from nats.js.api import AckPolicy

from common_message import deserialize, serialize
from common_message_connectors import Delivery, SourceCapabilities, SinkCapabilities


class _Connection:
    """Keep the official async client alive behind the sequential sync contract."""

    def __init__(self, servers, timeout, options):
        if timeout <= 0:
            raise ValueError("timeout must be positive")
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
            raise ValueError("Connector is closed")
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
            raise ValueError("Connector is closed")
        return self

    def __exit__(self, *_):
        self.close()


class NatsSink(_Connection):
    """Success means JetStream returned a PubAck, not end-user delivery."""
    capabilities = SinkCapabilities(lossless=True, durable_write=False)

    def __init__(self, servers, *, stream, subject, timeout=5.0, **options):
        if not stream or not subject or "*" in subject or ">" in subject:
            raise ValueError("A stream and concrete subject are required")
        self.stream, self.subject = stream, subject
        super().__init__(servers, timeout, options)

    async def _publish(self, payload):
        return await self.js.publish(
            self.subject, payload, stream=self.stream, timeout=self.timeout
        )

    def write(self, message):
        if self.closed:
            raise ValueError("Connector is closed")
        payload = serialize(message).encode("utf-8")
        self.call(self._publish(payload))


class _Settlement:
    def __init__(self, source, msg):
        self.source, self.msg = source, msg
        self.used = False

    def _settle(self, success):
        if self.used or self.source.closed:
            raise ValueError("Settlement unavailable")
        self.used = True
        try:
            self.source.call(self._send(success))
        except BaseException:
            self.source.failed = True
            raise
        finally:
            self.source.outstanding = False

    async def _send(self, success):
        if success:
            await self.msg.ack_sync(timeout=self.source.timeout)
        else:
            await self.msg.nak(delay=self.source.nak_delay)
            await self.source._nc.flush(timeout=self.source.timeout)

    def ack(self):
        self._settle(True)

    def nack(self):
        self._settle(False)


class NatsSource(_Connection):
    """Bind an existing explicit-ack durable pull consumer."""
    capabilities = SourceCapabilities(live=True, settlement=True, lossless=True)

    def __init__(self, servers, *, stream, consumer, timeout=5.0,
                 nak_delay=5.0, **options):
        if not stream or not consumer or nak_delay <= 0:
            raise ValueError("stream, consumer and positive nak_delay required")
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
            raise ValueError("Use a durable pull consumer with explicit ack and max_ack_pending=1")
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
            raise ValueError("Source is closed or failed")
        if self.outstanding:
            raise ValueError("Settle the outstanding delivery before reading")
        try:
            msg = self.call(self._fetch())
            message = deserialize(msg.data.decode("utf-8", errors="strict"))
        except BaseException:
            self.failed = True  # Never ack an invalid or uncertain delivery.
            raise
        self.outstanding = True
        return Delivery(message, _Settlement(self, msg))
