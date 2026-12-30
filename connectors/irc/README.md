# IRC notification sink

Uses the [irc Python client](https://python-irc.readthedocs.io/en/stable/) to deliver a plain-text projection to a configured channel. Source, title (when a nonempty string), and body are displayed; bodyless records display a structured-message placeholder. Other attributes and original ID are not transmitted. The sink does not claim losslessness or durability.

```python
from common_message_irc import IrcSink

with IrcSink("irc.example.net", port=6697, channel="#notifications", nick="cm_notify") as sink:
    sink.write(message)
```

TLS with certificate and hostname verification is the default; unencrypted connections require an explicit tls=False. Optional server password requires TLS. Supply a custom SSLContext only for an explicitly trusted private CA. No SASL, channel keys or NickServ support in this first binding.

For low-rate notifications, each write establishes a short-lived connection, waits for registration and its own JOIN, sends one PRIVMSG, waits for a matching PONG, then disconnects. PONG indicates a server round trip, not a recipient delivery receipt. Known registration/join/send errors are reported; IRC does not offer a universal delivery acknowledgment. The configured nickname must be available and permitted by the server. Frequent sends can cause join/part noise and flood-control limits; a persistent session is a future improvement. Control characters and line breaks are normalized to spaces, and payloads exceeding the conservative 512-byte IRC line budget are rejected before connecting. No automatic splitting, retry or inbound listener. Calls are sequential.

Use a private notification channel and infrastructure-enforced access control. The connector never takes the destination from the record.

Both sinks accept limits=Limits(...) from the Python SDK, with finite default admission budgets (1 MiB, depth 32, 10,000 nodes, 256 numeric characters). Rejected input does not reach the external service. Destination-specific constraints remain separate. A failure after a send attempt may be ambiguous; the caller decides whether to retry. No automatic retries or telemetry.
