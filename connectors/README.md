# CommonMessage connectors (M3)

**An optional, transport-neutral integration contract.**

- [Connector specification v0.1](SPECIFICATION.md)
- [JSONL demonstration binding](jsonl/README.md)
- [Python reference implementation](python/README.md)
- [Shared behavioral fixtures](tests/README.md)

A source reads messages, a sink writes messages. A caller composes them using a CommonMessage record as the boundary. Sources and sinks can be implemented independently, avoiding the N × M integration problem.

A broker, database, notification service, or local file is an external system, not a required CommonMessage component. No transport is the default or recommended option. No connector runner or collector is required or implemented here.

The initial implementation deliberately uses a finite JSONL source and append-only JSONL sink to illustrate the contract. Both use the existing Python SDK for core validation; no third-party runtime dependencies are introduced.

## Example

From the repository root, with Python 3.11+:

```sh
export PYTHONPATH=sdk/python/src:connectors/python/src
python -m common_message_connectors connectors/tests/fixtures/messages.jsonl /tmp/common-message-demo.jsonl
python -m common_message_connectors connectors/tests/fixtures/messages.jsonl /tmp/common-message-second.jsonl
```

Each invocation independently reads the same source. The output is appended, so use fresh output files when comparing them. A second invocation against an existing output appends another copy intentionally.

```python
from common_message_connectors import JsonlSource, JsonlSink

with JsonlSource("input.jsonl") as source, JsonlSink("output.jsonl") as sink:
    while (delivery := source.read()) is not None:
        sink.write(delivery.message)
```

This is ordinary composition, not a runtime framework. The JSONL source has no settlement handles. A source that supports explicit settlement requires the caller to handle success/failure according to the connector contract.

## Test

```sh
PYTHONPATH=sdk/python/src:connectors/python/src python -m unittest discover -s connectors/python/tests
```

The core schema, convention registry and existing SDKs remain unchanged.
