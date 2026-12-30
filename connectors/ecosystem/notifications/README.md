# Notification deployment example (deployment-specific, not a default transport)

Illustrates one-way notification flow for an AI assistant and a software build system. It does not install or configure any actual system.

```text
AI assistant / Build system -> NATS sink -> JetStream
                              |       |
                      NATS source  NATS source
                              |       |
                           IRC sink  Signal sink
```

Provision a local authenticated JetStream server, a limits-retention stream NOTIFICATIONS covering notifications.messages.>, and two independent durable pull consumers (irc-notify and signal-notify). Choose retention, storage, ack_wait, max_deliver and access policy independently. Use explicit ack, max_ack_pending=1, and the desired filter/delivery start policy for each. Ensure ack_wait exceeds maximum expected processing time. Give each worker only the permissions necessary for its consumer; publishers need only publish access plus acknowledgment replies.

Deploy an IRC server/channel reachable by an IRC client and an existing linked signal-cli HTTP daemon on a restricted local endpoint. Use distinct worker processes and configured credentials/destinations, not message-supplied destinations. No public endpoints or real account details are included.

Install packages as in the ecosystem README. Publishers use NatsSink with explicit stream and subject, e.g. notifications.messages.software-building-system. Workers can be run using the example below:

```sh
# Configure the environment before running each worker.
python connectors/ecosystem/notifications/notify.py irc
python connectors/ecosystem/notifications/notify.py signal
```

Required environment: CM_NATS_URL, CM_NATS_STREAM, CM_NATS_CONSUMER; for IRC CM_IRC_HOST, CM_IRC_PORT, CM_IRC_CHANNEL, CM_IRC_NICK (optional CM_IRC_PASSWORD); for Signal CM_SIGNAL_HOST (literal loopback), CM_SIGNAL_PORT, CM_SIGNAL_ACCOUNT, CM_SIGNAL_RECIPIENT. Optional CM_NATS_USER, CM_NATS_PASSWORD and CM_NATS_CREDENTIALS. Use protected environment files or a secret manager. Do not commit secrets. IRC uses TLS. Example sends all authorized messages to its configured sink, so set filters/ACLs and appropriate confidentiality policies before running. Start with synthetic messages.

On sink failure the worker requests delayed nack and exits nonzero, leaving restart/backoff and dead-letter handling to deployment. A failed ack is ambiguous; it exits without attempting another settlement. A supervisor should have bounded retries/backoff and alert on repeated failures or poison messages. No exactly-once delivery, deduplication store, global filters or service installer. Separate consumers isolate the two routes.
