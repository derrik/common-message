# Python reference connectors

Python 3.11+, standard library plus the existing zero-runtime-dependency CommonMessage Python SDK. No additional runtime dependencies. This demonstration is not published as a separate package.

The module defines structural protocols Source and Sink, a Delivery envelope with an optional Settlement protocol, and immutable capability descriptions. No generic runtime or broker is included. JsonlSource and JsonlSink implement the synchronous sequential binding, including context managers for resource cleanup. The transport contract itself is language-neutral.

Run from the repository root:

```sh
export PYTHONPATH=sdk/python/src:connectors/python/src
python -m unittest discover -s connectors/python/tests
python -m common_message_connectors connectors/tests/fixtures/messages.jsonl /tmp/common-message-demo.jsonl
```

The CLI is intentionally only a file-copy demonstration. It does not perform atomic batch commits; after an error, earlier records can already be appended. See [JSONL limitations](../jsonl/README.md) and the [connector specification](../SPECIFICATION.md).
