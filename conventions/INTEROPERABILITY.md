# Illustrative interoperability mappings

These are non-normative projections for adapters, not protocol bindings or tested integrations. An adapter chooses presentation, destination, permissions and delivery policy separately. A projection may omit unsupported attributes; retain the original record separately if lossless access is needed. Native IDs and timestamps may differ from CommonMessage's.

| Convention | IRCv3 | APNs | Web Notifications | Slack | OTEL LogRecord |
| --- | --- | --- | --- | --- | --- |
| message.title | Text prefix or custom tag | aps.alert.title | Title argument | Text or header block | Attribute |
| message.urgency | Custom tag, no native urgency | Adapter policy maps to interruption-level | Custom data; no direct urgency enum | Metadata or presentation policy | Attribute, not severity |
| message.type | Custom tag | Custom payload data | data | Metadata event_type via mapping, or event_payload | Attribute or mapped EventName |
| message.url | Text or custom tag | Custom payload data | data; app handles navigation | Link in text or block | Attribute |
| message.reply_to | +reply after native ID resolution, if supported | Custom payload data | data | thread_ts only where reply semantics align; otherwise metadata | Attribute |
| message.correlation_id | Custom tag | aps.thread-id when grouping is desired | data; tag only for deliberate replacement | Metadata | Attribute, not automatically a TraceId |
| message.attachments | Text links or custom tag | Custom data; client may fetch supported media | data; image only when supported | Links or separate authorized file flow | Attribute or reversible serialization |

## One record, multiple projections

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "ts": 1798520400000,
  "source": "example/build-service",
  "body": "Build completed.",
  "attributes": {
    "message.title": "Build complete",
    "message.urgency": "normal",
    "message.type": "build.completed",
    "message.url": "https://example.com/builds/42",
    "message.correlation_id": "build-42"
  }
}
```

- **IRCv3:** send a NOTICE to an externally configured target. A bridge may include vendor-specific client-only tags (using an authorized namespace) or render a title and link as text. IRC line limits and tag escaping apply. Native server time and msgid are not arbitrary producer fields.
- **APNs:** map title and body to alert, and optionally group using thread-id. Interruption levels are platform-specific; critical delivery requires platform authorization and must not be inferred from an untrusted urgency hint. The device token, transport headers and payload limits are external.
- **Web:** pass title to showNotification, body to its options, ts to timestamp where supported, and retain the original record in data if appropriate. A tag may replace an existing notification, so do not use correlation_id as a tag automatically.
- **Slack:** render title and body in text/blocks; preserve selected original attributes in metadata.event_payload. event_type is required when sending Slack metadata, so choose a valid mapping or adapter-defined event type. Thread replies require a known native thread timestamp; reply_to is not necessarily a Slack thread root.
- **OTEL:** map body to Body, ts to Timestamp (convert milliseconds to nanoseconds within target bounds), source to a suitable resource attribute, id to log.record.uid. Preserve convention keys in attributes, using compatible structured value types or explicit reversible serialization if the target SDK cannot represent them. An OTEL severity or trace identifier is not implied by urgency or correlation_id.

A mapping must not treat a source claim, urgency hint, URL, or attachment as authorization. Native limits, capabilities and policies vary. These examples are intentionally not a conformance requirement for the core or registry.

## References

- [IRCv3 message tags](https://ircv3.net/specs/extensions/message-tags) and [reply](https://ircv3.net/specs/client-tags/reply)
- [Apple remote notification payloads](https://developer.apple.com/documentation/usernotifications/generating-a-remote-notification)
- [WHATWG Notifications Standard](https://notifications.spec.whatwg.org/)
- [Slack message metadata](https://docs.slack.dev/messaging/message-metadata/) and [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [OpenTelemetry Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
