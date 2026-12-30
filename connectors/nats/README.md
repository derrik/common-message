# NATS JetStream connector

Optional Python package using [nats-py](https://nats-io.github.io/nats.py/). It binds externally provisioned infrastructure, never creates a default stream, topic, account, retention policy or consumer.

```python
from common_message import create
from common_message_nats import NatsSink, NatsSource

with NatsSink("nats://localhost:4222", stream="EXAMPLE", subject="example.events") as sink:
    sink.write(create(source="example", body="Hello"))

with NatsSource("nats://localhost:4222", stream="EXAMPLE", consumer="example-reader") as source:
    delivery = source.read()
    # Process delivery.message first.
    delivery.settlement.ack()
```

Provide stream and concrete publish subject explicitly; provide an existing durable pull consumer with explicit acknowledgments and max_ack_pending=1 for the source. Use one independent durable consumer per destination, with limits retention if each should see the same records. Consumer configuration, retention and replay/reset are administrator concerns. A bound source does not itself provide a rewind API (replay=false). A new externally provisioned consumer may replay retained records.

The sink serializes one complete UTF-8 CommonMessage as a NATS payload and waits for JetStream PubAck for the expected stream. It claims lossless forwarding but not durable_write, since disk/replica/sync settings and failure models are external. It does not set a message-ID deduplication header or auto-retry. A publication timeout can be ambiguous.

The source yields one delivery at a time; idle fetch timeouts are retried while connected, not represented as EOF. Ack waits for the server's acknowledgment response; nack sends a negative acknowledgment with a configured positive delay and flushes the connection. Acknowledgment is single-use; failure has an unknown outcome and poisons the source. Close leaves outstanding deliveries unacknowledged. By default, an invalid payload fails the source closed without acknowledging or discarding it. Both source and sink accept limits=Limits(...), with finite defaults (1 MiB, depth 32, 10,000 nodes, 256 numeric characters). The source checks payload size before UTF-8 decoding; NATS itself already received the payload, so configure broker and client limits independently. The rejected delivery and its settlement handle can retain references to client-owned buffers; omitting an oversized payload from the public diagnostic field does not guarantee immediate memory release. Set ack_wait longer than expected sink processing; duplicate delivery remains possible. No automatic in-progress extension or deduplication.

The synchronous sequential contract wraps the async client in a private event-loop thread so connections can process network traffic between calls. Do not use the same instance concurrently; read blocks during idleness, Ctrl-C interrupts the calling thread, and use a context manager or finally to close it. Reconnection is intentionally disabled; on network failure close and restart under deployment supervision. Supply nats-py connection options for authentication/TLS (except connect_timeout and allow_reconnect, which are managed by the connector). Do not log credentials or expose the broker publicly.

## Explicit poison-message recovery

Opt in with recover_invalid=True on NatsSource. An InvalidDeliveryError from read() provides reason (with code), location (stream and sequence), payload_size, and payload (only when within the byte budget). This is not a valid CommonMessage. The caller must not read again until explicitly settling the rejected delivery. Its separate handle has reject() (JetStream TERM, followed by connection flush) and nack() (delayed redelivery). There is no success ack. For example, after storing the rejected payload or a bounded diagnostic reference in a host-controlled quarantine, call error.settlement.reject(). TERM prevents redelivery to this consumer, not deletion from the stream or delivery to other consumers. Flush is not a confirmed settlement receipt; failures are uncertain and poison the source. A host may instead close without settlement. Never log raw payloads by default. There is no automatic quarantine, discard, retry or telemetry. The ordinary notification example remains fail-closed until its host defines recovery policy.
