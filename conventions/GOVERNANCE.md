# Convention governance and lifecycle

## Scope

CommonMessage's core is independent of all convention registries. This document governs only conventions published by this repository. No centralized registration, schema negotiation, or version field is required for independent vocabularies.

## Naming

Official names use lowercase, dot-separated namespace segments, with underscores allowed after the initial letter of each segment (e.g. `message.reply_to`). The `message.*` namespace is used for this project's common vocabulary; independent authors should choose a distinct namespace they control, such as `example.product.*`. This is guidance, not a restriction on core-valid messages. Names have no implicit hierarchical or version semantics. Do not reinterpret an existing stable key for an incompatible purpose.

## Candidate selection

A proposal should describe the concept, value schema, examples, and known independent communication systems or use cases that motivate it. Prefer recurring, portable, self-contained, optional concepts. Avoid application workflows, recipient semantics, channel-specific presentation, and transport guarantees. Contributions may be proposed via GitHub issues or pull requests. Maintainers review definitions and conformance cases; no approval is needed for third-party conventions.

## Registry document format

Each official entry is a JSON object validated by [convention.schema.json](schemas/convention.schema.json):

| Field | Meaning |
| --- | --- |
| key | Exact attribute key; unique in the registry |
| status | proposed, experimental, stable, or deprecated |
| since | Registry release in which the entry first appeared |
| description | Portable semantic definition |
| schema | Self-contained Draft 2020-12 JSON Schema for the value |
| example | One conforming value |
| considerations | Interpretation, limitations and safety guidance |

Entries live in `registry/<key>.json`. The filename and key must match. Embedded schemas are checked independently; references to remote schemas are not used by this registry. URI format assertions are enabled in the reference test runner. A schema does not capture all semantic or security considerations.

Every official convention is optional on a message. Omission means unspecified; there is no default implied by core conformance. Unknown keys are not errors. A known key with an invalid value fails validation against that convention only.

## Lifecycle

- **Proposed:** Under discussion, not an interoperability commitment.
- **Experimental:** Published for evaluation; semantics or value schemas may change.
- **Stable:** An interoperability contract; preserve accepted values and established meaning. Require documented implementation evidence and independent interoperability experience before promotion.
- **Deprecated:** Existing meaning and validation remain available, but new use is discouraged. Document a replacement or rationale where appropriate.

Changes are reviewed in public. Experimental changes should be documented in release notes. Incompatible changes to a stable convention should use a new key or an explicitly versioned convention with unambiguous selection; do not silently change the meaning of an existing stable key. Deprecation is not automatic deletion.

## Versioning

Registry releases and core specification releases are independent. Registry release numbers identify snapshots; `since` is documentation metadata, not a wire field. Applications select the relevant registry version out of band or define their own version attributes if useful. A message can carry several independent vocabularies simultaneously. No global attributes-map version or mandatory version key is introduced.

## Validation and trust

Consumers choose which conventions they implement. A core collector must not treat a convention failure as a core failure. An application may separately enforce a declared profile. A convention never grants access, authenticates a source, commands a consumer, or authorizes actions. Preserve unknown keys and original values when claiming lossless forwarding. Apply appropriate security policy to links, media, text and agent inputs.
