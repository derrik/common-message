# Signal notification sink

Uses the unofficial [signal-cli](https://github.com/AsamK/signal-cli) HTTP JSON-RPC daemon, not a new Signal implementation. Provision/link an account outside CommonMessage and keep signal-cli current. The first binding supports exactly one explicitly configured individual recipient (no groups, attachments or inbound events).

```python
from common_message_signal import SignalSink

with SignalSink(host="127.0.0.1", port=3000,
                account=account_id, recipient=recipient_id) as sink:
    sink.write(message)
```

Bind the daemon to loopback, restrict local access to the daemon, and keep account/destination configuration outside message data. This connector accepts literal loopback IPs only, makes a direct HTTP POST to /api/v1/rpc, does not follow redirects or use environment proxies, and limits response size. Daemon provisioning and access control are the deployment's responsibility; loopback alone is not isolation from other local users/processes.

The sink renders source, optional title and body as text. It is a lossy projection and has no durable-write guarantee. It checks HTTP status, JSON-RPC version/ID, error field and a single per-recipient SUCCESS result. A timestamp-only result is deliberately considered ambiguous; use a signal-cli version reporting per-recipient results. Successful write means the daemon reported a successful send, not that the device or person received/read it. Timeout or failure can be ambiguous. No automatic retries or deduplication. Calls are sequential. Never treat attributes as authorization or fetch attachments/links automatically.

Both sinks accept limits=Limits(...) from the Python SDK, with finite default admission budgets (1 MiB, depth 32, 10,000 nodes, 256 numeric characters). Rejected input does not reach the external service. Destination-specific constraints remain separate. A failure after a send attempt may be ambiguous; the caller decides whether to retry. No automatic retries or telemetry.
