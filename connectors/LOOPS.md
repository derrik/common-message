# Deployment guidance: loops and feedback

Non-normative. CommonMessage does not enforce a communication graph, routing policy or automated-participant behavior.

- Prefer acyclic notification flows: publishers describe an event, downstream consumers present it, and presentation does not emit another notification about itself.
- Preserve ID, source, timestamp and record content during lossless forwarding. Scope deduplication to the relevant route or destination; independent consumers must still see the same record.
- Where a topology may contain transport cycles, use deployment-specific route validation, bounded hop metadata outside the immutable record, or persistent deduplication with explicit retention. Deduplication alone is not exactly-once delivery, and finite windows cannot prevent every loop.
- Distinguish transport copies from genuinely new messages generated in response to other messages. New IDs defeat simple duplicate detection.
- Request/reply (including approvals) is intentional bidirectional communication; define terminal states, correlation, timeouts, authorization and bounded retries. Do not respond automatically to acknowledgments merely because they arrived.
- For automated participants, enforce rate limits, circuit breakers and bounded work budgets at the deployment boundary. Receiving a message does not imply an obligation to respond.
- A lossy bridge cannot recover original identity from its output reliably. Keep outbound notification channels separate from inbound triggers unless explicit identity and loop handling is designed.

Static topology checks and runtime tracing can help detect potential cycles, but cannot generally prove the absence of behavioral feedback loops. Those tools are outside the project scope.
