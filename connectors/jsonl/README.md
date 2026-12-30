# JSONL demonstration binding

This is a small reference binding for the optional connector specification, not a mandated or recommended CommonMessage transport. It does not claim to implement a broker.

## Framing

- UTF-8 JSON text, one complete core-valid CommonMessage object per line.
- Each record MUST be terminated by LF (0x0A); a preceding CR is accepted as CRLF.
- Empty files are valid. Blank lines, BOMs, invalid UTF-8, duplicate JSON member names, malformed JSON, invalid core records, and unterminated final lines are errors for this binding.
- Escaped newlines inside strings are valid; literal line breaks inside a JSON object are not framing.
- The sink emits compact JSON and LF. Object key order and original escaping/number spelling need not survive; values and optional-member presence must survive.

## Source

Open an existing file at the beginning. Read records in file order until EOF. The first EOF is terminal for that source instance. Reopening starts a new independent read from the beginning; no destructive consumption, shared cursor, or persisted subscriber position. The input should be a complete, stable local regular file for the demonstration; this is not a snapshot, file watcher, or tailer. It does not wait for future records.

Malformed records fail closed: the read raises an error with the line number, and further reads fail until the connector is closed. There is no automatic skip, repair, quarantine, or recovery. Core-valid messages with convention-invalid values are still accepted. SDK numeric representability limits also apply.

Invalid deliveries raise InvalidDeliveryError with a line location and underlying category, without exposing an unbounded raw line. No settlement handle; repair or quarantine externally, then reopen. Both source and sink accept limits=Limits(...), defaulting to 1 MiB, depth 32, 10,000 nodes and 256 numeric characters. The byte limit excludes LF/CRLF framing.

Capabilities: replay=true, live=false, settlement=false, lossless=true (for representable records).

## Sink

Open or create a local regular file for append. If a nonempty existing file does not end with LF, refuse to open it rather than append to a partial record. Existing complete lines are not revalidated. Serialize and validate a record before writing any bytes, append one line using unbuffered file I/O and call flush (not fsync). Repeated message IDs are not deduplicated. No `fsync`, transaction, atomic multi-record append, or durability guarantee is provided.

Validation failures occur before writing and the sink remains usable. I/O failures during write or flush poison that sink instance; subsequent writes fail. A partially written line may remain and an apparently failed write may nevertheless have delivered bytes. Inspect/repair the file externally before reopening; there is no automatic retry or recovery.

Capabilities: lossless=true (for representable records), durable_write=false.

## Boundaries

Use a single writer per output file and sequential calls. Concurrent writers, file locking, rotation, partial-tail recovery, persisted offsets, live delivery, rotation-independent retention and multi-host filesystems are outside this demonstration. Use trusted, access-controlled local paths; the reference implementation is not a hardened public-input service. The source uses bounded readline (configured byte budget plus CRLF and one detection byte); oversized input fails closed, leaving recovery to the host. OS permissions and external deployment policies determine access. The demonstration CLI rejects the same input and output file (including existing hardlinks/symlinks); it assumes no concurrent path replacement.

The optional Python binding implements these behaviors. Other implementations may provide different JSONL profiles or transports without changing CommonMessage.
