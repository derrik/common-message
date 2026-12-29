# Connector behavioral fixtures

These are shared across language implementations of the optional connector contract. The core fixtures in ../../tests/conformance remain the authority for structural validation. The file fixture is a sequence of core-valid records, not an exclusive transport format.

## Common cases

| ID | Scenario | Expected |
| --- | --- | --- |
| C01 | Source reads fixture records | Five deliveries in order for the JSONL profile; end is explicit and terminal |
| C02 | Sink receives fixture records | Lossless read-back with exact record values, including Unicode and embedded newlines |
| C03 | Independent reads / replay (when supported) | Both independent readers see all five deliveries |
| C04 | Convention-invalid and unknown attributes | Preserve original values; do not impose implicit convention validation |
| C05 | Omitted and empty optional members | Preserve their distinction |
| C06 | Repeated record | Same ID and content are not rewritten; no deduplication promised |
| C07 | Core-invalid input | Sink rejects without writing; source does not emit an invalid record |
| C08 | Close and EOF | Close is idempotent; subsequent interaction fails; read EOF remains terminal until closed |
| C09 | Truthful capabilities | JSONL has replay, not live delivery, settlement or durable write guarantees |
| C10 | Composition | Source and sink interact only via record/optional delivery envelope |
| C11 | Framing and error reporting (JSONL-specific) | Accept LF/CRLF; reject malformed, duplicate-key, blank, invalid UTF-8 or unterminated lines |
| C12 | Append and failure isolation (JSONL-specific) | Append without truncating; reject incomplete target; failed source is not EOF |
| C13 | Settlement (optional for other transports) | Report success only after sink acceptance; report failed processing separately when available; closing does not imply ack |

The fixture intentionally repeats one identical record, includes a convention-invalid urgency, unknown nested metadata (including prototype-like property names), Unicode, and both omitted and empty optional members. An implementation with tighter numeric representability limits must report loss rather than silently convert values.

The Python tests run these cases for JSONL, along with reuse of all original valid/invalid core fixtures. C13 is not applicable to JSONL because it has no explicit settlement. A connector claiming settlement, live delivery or durable writes must add implementation-specific tests. No real network integrations or durability guarantees are tested here.
