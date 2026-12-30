# CommonMessage connector specification

Version: **0.1 (experimental)**, independent of the core specification and semantic convention registry.

## 1. Scope

This optional specification defines a boundary for composing independent source and sink connectors. A source obtains CommonMessage records from an external system; a sink accepts records for an external system. The external system may be a file, broker, notification service, application, or any other implementation.

CommonMessage does not build, select, recommend, or require a default transport, broker, collector, runtime, or storage system. Core compliance does not require a connector. An application may use any transport directly. This contract does not define a network protocol, plugin ABI, serialization for connector configuration, or deployment topology.

The terms MUST, SHOULD and MAY describe requirements for implementations claiming conformance to this optional connector contract, not to the core itself.

## 2. Source and sink

The following operations are language-neutral. Synchronous, asynchronous, pull and callback-based language bindings MAY implement equivalent semantics. The reference Python binding uses synchronous pull operations.

| Component | Operation | Result |
| --- | --- | --- |
| Source | read | One delivery, or an explicit end-of-stream result |
| Sink | write(message) | Success or a reported failure |
| Both | close | Release resources |
| Both | capabilities | Declared supported semantics |

A source MUST yield only core-valid CommonMessage records. Invalid inputs MUST NOT be yielded as valid records; an implementation MUST document its invalid-input policy (e.g. report an error, or explicitly quarantine with diagnostics). It MUST NOT silently repair or discard attributes while claiming lossless forwarding.

A sink MUST reject invalid core records before delivering them. A lossless sink MUST preserve the original record's data model, including ID, timestamp, source, optional member presence and unknown attributes. Serialization spelling and object member order need not be preserved. A projection sink MAY render only supported content and MUST declare that it is a projection. If a lossless sink cannot represent a record faithfully, it MUST report failure rather than silently truncate or coerce it.

Neither source nor sink MUST understand any semantic convention for core-valid interaction. A connector MAY implement a declared application profile; convention failure is not core failure. The source and sink MUST NOT require knowledge of each other's implementation.

## 3. Delivery and settlement

A delivery contains a CommonMessage record and MAY contain a separate transport-specific settlement handle. Transport context (offsets, receipt timestamps, credentials, and acknowledgment state) MUST NOT be inserted into the original record by a forwarding connector.

If explicit settlement is supported, the delivery exposes operations equivalent to:

- **ack:** report successful processing to the source transport.
- **nack:** report unsuccessful processing to the source transport.

These are requests to the source transport, not end-user receipts. Their exact effect (e.g. offset commit, release, redelivery, or rejection) MUST be documented by the implementation. A successful ack does not establish delivery to an end user. An unsuccessful settlement may have an unknown outcome. A caller MUST NOT assume it can retry settlement unless documented. A connector that does not support explicit settlement MUST NOT simulate it with no-op success; it supplies no handle instead.

The basic composition pattern is to obtain a delivery, write its message to a sink, and only then acknowledge successful processing if a handle exists. On sink failure, the caller may request negative settlement if supported and appropriate; it must not acknowledge successful processing. Retry, dead-letter, and failure recovery policies belong to the deployment. Multiple sinks and fan-out are not required. A retry of the same record MUST preserve identity and content.

The minimal portable use pattern is one outstanding delivery at a time. Implementations MAY document support for concurrent deliveries. The contract promises neither exactly-once delivery nor automatic deduplication or redelivery. Even a successful write followed by a failed acknowledgment can result in duplicates.

## 4. Capability declarations

Capabilities describe the connector's actual configuration, not the capabilities of its underlying technology in general. The following baseline flags MUST be available to a caller; unsupported capabilities are false.

| Component | Flag | Meaning when true |
| --- | --- | --- |
| Source | replay | Previously available records can be read again using a documented procedure, subject to retention |
| Source | live | The source can wait for future records rather than end at the currently available data |
| Source | settlement | Deliveries expose explicit transport settlement handles |
| Source | lossless | Reading existing CommonMessage records preserves the full record; a native-input source may declare false |
| Sink | lossless | The sink preserves the entire CommonMessage data model |
| Sink | durable_write | Successful write confirms durability within an explicitly documented failure model |

Capabilities are not additional CommonMessage fields. They MUST NOT imply unsupported ordering, retention, isolation, or security guarantees. Implementations MAY expose additional capabilities independently; the basic composition contract does not depend on them.

## 5. Lifecycle and errors

A connector is initialized with implementation-specific configuration and is ready for interaction when construction/opening succeeds. Opening can fail. There is no common configuration schema.

A successful read returns one delivery. An end-of-stream result is terminal for that source instance; subsequent reads return end-of-stream until closed. A live source MUST distinguish temporary idleness from terminal end (for example, by waiting). A failure MUST be distinguishable from end-of-stream. A write returns success only after the documented acceptance boundary is reached. Success does not necessarily mean persisted, replicated, or seen by a recipient. A write failure may be ambiguous; callers MUST NOT infer that nothing was delivered.

Close MUST be idempotent, release owned resources, and MUST NOT implicitly acknowledge unfinished deliveries. Operations on a closed connector MUST fail rather than silently succeed. Closing may report a failure while releasing resources. Connectors MUST document whether they are usable after an operation fails.

The baseline assumes sequential use. Callers can cancel cooperatively by stopping between operations and closing the connectors. Blocking operations need not support interruption; live or network implementations SHOULD document timeout and in-flight cancellation behavior. Concurrent use, cross-thread close, cancellation of an active write, and asynchronous lifecycle are outside the baseline unless explicitly supported.

### 5.1 Error categories and admission limits

The following optional interoperable error vocabulary describes failures at the connector boundary. A language binding SHOULD expose machine-readable categories independently of human-readable diagnostics. Categories do not prescribe recovery.

| Code | Meaning |
| --- | --- |
| invalid_message | Decoded record violates core validation |
| invalid_payload | Input cannot be decoded without loss or is malformed |
| resource_limit | Implementation-specific admission budget exceeded; record may be core-valid |
| unsupported_message | Core-valid message cannot be represented or delivered by this destination |
| configuration | Invalid connector configuration |
| connector_state | Operation is incompatible with current connector state |
| transient | Operation failed before destination acceptance, or a source operation failed; recovery may require operator intervention |
| delivery_uncertain | Destination acceptance or transport settlement could have happened |
| invalid_delivery | Source rejected a transport delivery; the underlying reason identifies the rejection |

Unknown or transport-specific errors MAY propagate. In particular, callers MUST NOT infer safe retry solely from an exception class; even a known pre-send failure may require configuration changes. The implementation MUST NOT claim successful delivery after an uncertain failure.

Implementations MAY impose documented, configurable resource limits independent of core validity. Byte limits SHOULD be applied before decoding, nesting and token limits before allocating parsed trees where practical, and outbound budgets before expensive serialization. Already-allocated objects, client buffers and transport framing require independent host controls. No finite budget guarantees immunity from exhaustion.

A source MAY expose a rejected delivery's location, bounded payload (if available), reason and a transport-specific recovery handle separately from the core record. Such a handle MUST NOT report successful message processing. Explicit rejection, negative settlement, quarantine and operator recovery are deployment choices. An implementation MUST NOT silently discard rejected deliveries. Diagnostic text SHOULD avoid including message content or credentials; raw payload and underlying causes are sensitive.

## 6. Security and non-goals

Connectors and their infrastructure are responsible for authentication, authorization, access control, input limits and safe handling of content. Neither a source string nor an attribute is authorization. A message must not be treated as trusted instructions. Do not infer that a destination or URL can be contacted without authorization.

This contract defines no universal retention, routing, broker, consumer group, topic, transport delivery protocol, database, observer runtime, or presentation policy. The JSONL demonstration is just one implementation, not a preferred transport.

## 7. Conformance

See [the shared behavioral fixtures](tests/README.md). Core structure is tested against the existing core schema and fixtures; connector conformance additionally concerns preservation, independent composition, lifecycle, error reporting and truthful capability declarations. Optional capabilities require tests appropriate to the underlying transport. A connector contract is not evidence that a specific deployment meets its durability or security requirements.
