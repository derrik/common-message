# CommonMessage Core Specification

Version: **0.1 (draft)**

## 1. Scope

CommonMessage defines an immutable, transport-independent record of communication. It does not define a messaging service, API, network protocol, broker, persistence system, security model, or UI. It is equally usable for application-to-human, human-to-human, and agent communications.

The capitalized terms MUST, MUST NOT, SHOULD, SHOULD NOT, and MAY describe normative requirements in this document.

## 2. Core record

A JSON representation MUST be a single object containing only the following members. Member names are case-sensitive. The first three are required; the last two are optional.

| Member | Type | Requirement | Meaning |
| --- | --- | --- | --- |
| id | string | Required, non-empty | Globally unique, opaque message identifier |
| ts | integer | Required | Milliseconds since 1970-01-01T00:00:00Z (Unix epoch) |
| source | string | Required, non-empty | Opaque identifier of the originating producer |
| body | string | Optional | Message text |
| attributes | object | Optional | Map of string keys to arbitrary JSON values |

A record MUST contain a non-empty body, at least one attribute, or both. An empty body or empty attributes object MAY be present if the other member provides content. Omitted members are preferred over empty ones. Explicit null is not permitted for any of the five members, but is permitted as an attribute value. An empty string is zero characters; no whitespace trimming or normalization is required.

### 2.1 Identity

Each distinct published message MUST have a globally unique identifier. Producers SHOULD generate UUIDv4 identifiers; consumers MUST treat identifiers as opaque, case-sensitive strings rather than require a UUID format. A retry or replay of the same message MUST preserve its identifier and content. A new message (including a correction or superseding message) MUST use a new identifier.

### 2.2 Time

The timestamp records the producer's time of emission, independent of the ID and of transport receipt. An importer MAY preserve the original emission timestamp. The value MUST be an integer in the inclusive range -9007199254740991 to 9007199254740991, for exact representation by common JSON/JavaScript implementations. Negative values represent times before the epoch. Neither timestamps nor identifiers guarantee ordering, uniqueness of time, causality, or clock accuracy. A transport MAY maintain independent sequence numbers.

### 2.3 Source

The source identifies the origin of the message. Its syntax, naming scheme, and resolution are not standardized. A forwarder MUST preserve it. A source string is a claim, not proof of authentication; infrastructure is responsible for verifying provenance and enforcing access.

### 2.4 Body

Body is a Unicode string, encoded as UTF-8 in JSON interchange. Plain text is the default interpretation. Consumers MAY apply agreed semantic conventions to interpret content differently. No markup, MIME type, or presentation is mandated. Bodyless messages are valid when attributes are non-empty.

### 2.5 Attributes

Attributes is a JSON object. Each value MAY be a string, number, boolean, null, array, or nested object. Attribute names are case-sensitive. The core specification assigns no meaning to individual keys. Producers SHOULD use namespaced names for interoperable or application-specific conventions. A forwarding intermediary claiming lossless CommonMessage forwarding MUST preserve every attribute key and value, including unknown ones, and MUST NOT change the original record. Consumers MAY ignore unknown attributes. Implementations SHOULD avoid numeric values that cannot be represented reliably across target JSON runtimes; exact quantities outside the interoperable integer range can be represented as strings by a convention.

## 3. Serialization and validation

The JSON binding uses UTF-8 JSON as described by [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259). Objects MUST NOT contain duplicate member names at any depth. The top-level object MUST NOT contain fields outside the five core members; extensions belong in attributes. Member order and insignificant JSON whitespace have no semantic significance. Other encodings MAY be defined separately if they preserve the data model.

The [v0.1 JSON Schema](schemas/v0.1/message.schema.json) provides structural validation. It cannot enforce global uniqueness, provenance, duplicate keys after parsing, lossless forwarding, or immutability across records; these are behavioral or parsing requirements. Validation of a record does not imply authorization or trust.

Version selection is external to the record (for example, negotiated by an integration or declared by a schema URI). There is no per-message version field.

## 4. Immutability

After publication, the message record MUST NOT be modified. A correction, edit, reaction, or replacement MAY be represented by a new record with a new ID and a reference defined by an attribute convention. The core does not define editing, deletion, retention, read state, or acknowledgment. Immutability of the record does not require infinite retention.

Transport and collector metadata (such as routing, offsets, receipt times, and authentication context) is separate from the original record.

## 5. Explicit non-goals

The core defines no recipients, users, roles, groups, channels, subscriptions, delivery receipts, access control, authorization policy, ordering guarantees, reliability guarantees, retries, retention, deduplication mechanism, scheduling, escalation, rendering, or maximum message size. Implementations can supply these independently; access MUST be enforced by infrastructure, not by trusting a client-side filter or an attribute.

A downstream adapter MAY render a lossy projection for a platform that cannot represent the entire record. It MUST NOT describe such a projection as lossless forwarding. No adapter may assume message text or attributes are trusted instructions. Consumers should treat content, links and attachment references as untrusted input and apply appropriate validation, permissions and presentation safeguards.

## 6. Minimal example

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "ts": 1798520400000,
  "source": "example/chat-client",
  "body": "Hello!"
}
```

## 7. Evolution

The core is deliberately small. New meanings and capabilities SHOULD be explored through independently versioned attribute conventions before changes to the core are considered. The [conventions notes](conventions/README.md) are illustrative, not part of this normative core. This draft may change before a stable release.
