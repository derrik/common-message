# Attribute conventions — exploratory

The core assigns no semantics to attribute keys. This directory is reserved for independently evolving conventions. The following names are illustrative candidates, **not normative definitions**.

| Candidate | Example value |
| --- | --- |
| message.title | "Build completed" |
| message.urgency | "normal" |
| message.type | "build.completed" |
| message.url | "https://example.com/builds/42" |
| message.correlation_id | "build-42" |
| message.reply_to | "550e8400-e29b-41d4-a716-446655440099" |
| message.reaction | "👍" |
| message.attachments | Array of attachment descriptors |
| message.expires_at | Epoch milliseconds |
| trace.id | Trace correlation identifier |
| span.id | Span correlation identifier |

A convention should define value types, interpretation, compatibility, and handling of unsupported values. Application-specific names (e.g. `build.duration_seconds`) can be used without changing the core. A consumer determines how to present or react to a message; hints are not commands or authorization.

M1 will define initial interoperable conventions, including naming and versioning policy. Examples are illustrative and should not be mistaken for finalized conventions.
