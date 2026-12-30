# CommonMessage reference SDKs (M2)

The reference SDKs implement the v0.1 core draft and optionally validate the seven experimental v0.1 convention keys. They are conveniences, not part of the specification. Both have **zero runtime dependencies**. No transport, publishing, queue, persistence, identity resolution, or delivery API is included.

- [Python](python/) — Python 3.11+, standard library
- [JavaScript / TypeScript](typescript/) — Node.js 20+ or modern browsers with Web Crypto, compiled ESM with declarations

## API

| Python / JS name | Behavior |
| --- | --- |
| create | Create a plain record with UUIDv4 and epoch-ms timestamp when omitted; validate core |
| validate | Return a boolean for core structure and JSON-compatible runtime values |
| serialize | Validate core, then return JSON text |
| deserialize | Parse JSON text with duplicate-key and numeric-loss checks, then validate core |
| validate_conventions / validateConventions | Return a sorted list of invalid known convention keys; reject invalid core input |

Unknown attributes are preserved; invalid known convention values do not make a core-valid record invalid. Convention validation is always explicit. The validators implement the current seven entries, not an arbitrary JSON Schema interpreter. Shared fixtures and registry examples are the contract.

The returned records are ordinary dictionaries/objects, not deep-frozen values. Callers are responsible for the specification's immutability rule after publication; the SDK does not know when publication occurs. Serialization validates the current record. Byte-for-byte JSON serialization, member order, and original number spelling are not guaranteed.

## JSON runtime boundaries

- Explicit null is allowed inside attributes, not for core member values. Missing and null are distinct.
- Duplicate member names, including escaped equivalents, are rejected at every object depth by deserialize.
- Non-finite numbers, non-JSON runtime values, cycles, and (in JS) sparse arrays, accessors and non-data properties are rejected instead of silently omitted or converted. Use plain JSON data, not adversarial proxies or custom classes.
- Core timestamps must be safe integral milliseconds. JSON spellings such as 1.0 and 1e0 are accepted as mathematical integers.
- Python can represent arbitrary-size integer attributes subject to interpreter limits. JavaScript uses finite IEEE-754 numbers; both decoders reject numeric tokens that would change their decimal value when re-encoded in the respective native number representation. JS cannot recover precision already lost before an SDK call. For portable exact large integers or high-precision decimals, use strings under an agreed convention. These are SDK representability limits, not additional normative core constraints.
- Resource limits (e.g. nesting depth and numeric range) depend on the runtime. URI checks are syntax checks for absolute RFC 3986 URIs, not authorization, resolution, or safe-fetch checks. MIME hints must not be treated as trusted headers.

Neither SDK is published to a public package registry by this milestone. The npm package is private to prevent accidental publication.

## Tests

From repository root:

```sh
PYTHONPATH=sdk/python/src python -m unittest discover -s sdk/python/tests
(cd sdk/typescript && npm install && npm test)
python sdk/tests/check_cross_language.py
```

The TypeScript compiler is a development dependency only. The cross-language check expects compiled JS in sdk/typescript/dist. Both suites consume the original core examples, core fixtures, registry examples, and convention fixtures directly from the repository. Additional tests cover runtime values, strict JSON parsing, URI syntax, generated IDs and timestamps. The cross-language test sends Python-serialized records through JS and back into Python, including messages created by each SDK.

The existing independent JSON Schema runners remain authoritative for structural fixture validation:

```sh
python -m pip install 'jsonschema[format]'
python tests/conformance/check.py
python conventions/tests/check.py
```

## Optional defensive admission limits (M4.1)

Standalone SDK calls remain unrestricted by default. Pass Python `limits=Limits(...)` or the optional second JS argument `{maxMessageBytes: ..., maxDepth: ..., maxNodes: ..., maxNumberChars: ...}` to create, validate, serialize or deserialize. Default values when opting in are 1,048,576 UTF-8 bytes, 32 nested containers (root counts as one), 10,000 JSON tokens (values including containers and object keys), and 256 characters per numeric token. Positive integers only; bounded depth is configurable up to 128. Python limits use snake_case. The exact serialized byte count depends on each encoder's escaping, not a canonical wire encoding. Input whitespace counts toward the byte limit.

```python
from common_message import Limits, deserialize, ResourceLimitError
message = deserialize(payload, limits=Limits(max_message_bytes=65536))
```

```javascript
import { deserialize } from "common-message";
const message = deserialize(payload, {maxMessageBytes: 65536});
```

With limits, validate returns false for invalid or inadmissible records; use serialize/deserialize to distinguish InvalidMessageError (core), InvalidPayloadError (malformed or unrepresentable input) and ResourceLimitError (budget). Errors expose a stable code; ResourceLimitError also identifies the limit. These are SDK implementation policies, not new core requirements. Deserialization scans bytes, depth, token count and numeric token length before JSON parsing. Serialization bounds the input tree and a lower bound on output size, then checks the exact serialized text. Escaping can still allocate a bounded multiple of the budget. Object input already exists in memory; JS object key enumeration and library buffers may allocate independently. Hosts should cap reads, isolate untrusted processes and configure transport limits. This is not a hard heap or CPU guarantee. Runtime-native limits still apply. Never log exception causes or raw input indiscriminately.
