# CommonMessage semantic conventions

**Convention registry v0.1 — experimental; independent of the core draft.**

Semantic conventions standardize vocabulary, not behavior. They describe optional attribute keys and their meanings, not how messages are routed, presented, or acted upon. A fully core-compliant implementation need not recognize any convention. Independent organizations can define their own vocabularies without permission or registration.

## Initial registry

Each linked JSON document is the authoritative experimental definition, including its value schema, example and consumer considerations.

| Key | Value | Meaning |
| --- | --- | --- |
| [message.title](registry/message.title.json) | Non-empty string | Short human-readable summary |
| [message.urgency](registry/message.urgency.json) | Enum | Advisory time sensitivity |
| [message.type](registry/message.type.json) | Non-empty string | Producer-defined classification |
| [message.url](registry/message.url.json) | Absolute URI | Primary related resource |
| [message.reply_to](registry/message.reply_to.json) | Non-empty string | ID of a referenced CommonMessage |
| [message.correlation_id](registry/message.correlation_id.json) | Non-empty string | Shared association context |
| [message.attachments](registry/message.attachments.json) | Non-empty array of resource descriptors | Related content |

All seven keys are optional, have no implicit default, and may coexist. A record with no attributes is convention-valid when it is core-valid. Attribute names are case-sensitive. A present key with a value outside its declared schema is a convention violation, not a core violation. Consumers may ignore unsupported or invalid convention values and still process the rest of the record; a lossless forwarder preserves them as originally published.

Other example keys, including `message.reaction`, `message.expires_at`, `trace.id`, `span.id`, `approval.options` and `progress.current`, remain illustrative, unregistered keys. Their appearance in core examples does not standardize them.

## Registry and validation

[Governance and lifecycle](GOVERNANCE.md) defines the registry format, naming guidelines and stability policy. The [entry schema](schemas/convention.schema.json) describes registry documents; each entry's embedded `schema` validates only the corresponding attribute value using JSON Schema Draft 2020-12. The registry is not a restriction on the core attributes map.

Core and convention validation are separate. An application may opt into a convention profile and impose its own requirements; that is not universal CommonMessage conformance.

See [interoperability notes](INTEROPERABILITY.md) for illustrative adapter mappings and [conformance fixtures](tests/README.md) for independent validation.

No SDK, adapter, transport or runtime behavior is part of this registry.
