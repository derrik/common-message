# CommonMessage

**An open specification for communication.**

CommonMessage is a minimal, transport-independent format for representing messages. It does not prescribe their audience, delivery, interpretation, or presentation.

A single record can represent a chat message, system notification, agent communication, reaction, or structured update. Consumers decide how to interpret and present it.

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "ts": 1798520400000,
  "source": "example/build-service",
  "body": "Build completed.",
  "attributes": {
    "message.title": "Build complete",
    "message.urgency": "normal",
    "message.url": "https://example.com/builds/42"
  }
}
```

Only `id`, `ts` (Unix epoch milliseconds), and `source` are required. A message has a non-empty `body`, a non-empty `attributes` map, or both.

## Design principles

- **Minimal:** Five fields; three required. New capabilities belong in attribute conventions.
- **Transport-independent:** No broker, wire protocol, delivery mechanism, or storage engine is mandated.
- **Recipient-agnostic:** No users, roles, channels, or audiences in the core. Authorization and routing belong to the infrastructure.
- **Immutable:** A published message is a record, not a mutable resource.
- **Extensible:** Forwarders preserve unknown attributes; consumers can ignore attributes they do not understand.
- **Implementation-independent:** The specification is the contract, not any SDK or collector.

CommonMessage is inspired by [OpenTelemetry](https://opentelemetry.io/docs/specs/otel/logs/data-model/), [CloudEvents](https://cloudevents.io/), [IRCv3 message tags](https://ircv3.net/specs/extensions/message-tags), and the separation of content and delivery in [CPIM (RFC 3862)](https://www.rfc-editor.org/rfc/rfc3862.html). It is not a replacement for these standards or a new messaging transport.

## Status

**v0.1 — initial draft, not a stable release.**

- [Core specification](SPECIFICATION.md)
- [JSON Schema (Draft 2020-12)](schemas/v0.1/message.schema.json)
- [Experimental semantic conventions](conventions/README.md)
- [Examples](examples/)
- [Conformance fixtures](tests/conformance/README.md)
- [Reference SDKs](sdk/README.md) (Python and JavaScript/TypeScript; zero runtime dependencies)
- [Optional connector specification](connectors/README.md) (transport-neutral; JSONL demonstration)
- [Experimental ecosystem connectors](connectors/ecosystem/README.md) (NATS JetStream, IRC, Signal)

## Proposed roadmap

| Milestone | Scope |
| --- | --- |
| M0 | Core specification, schema, examples and conformance fixtures |
| M1 | Initial interoperable semantic conventions |
| M2 | Reference SDKs (Python and TypeScript) |
| M3 | Optional connector specification and reference demonstration |
| M4 | Independent ecosystem connectors (initial NATS JetStream, IRC, Signal) |
| M4.1 | Defensive input handling and connector error semantics |
| M5 | Real-world adoption and interoperability tests |

M0 defines the core. M1 publishes an independent experimental convention registry. M2 provides optional transport-independent reference SDKs. M3 defines independent source and sink contracts with a minimal JSONL demonstration. No default transport, broker, collector or storage system is prescribed. Feedback is welcome.

## License

[Apache License 2.0](LICENSE).
