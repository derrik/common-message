# M4 ecosystem connectors

These are independently installable Python connector packages implementing the experimental v0.1 connector contract. They live in the same repository for initial development and CI; none is required by the core or other ecosystem connectors. No transport is recommended by CommonMessage.

| Package | Source | Sink | Behavior |
| --- | --- | --- | --- |
| common-message-nats | Yes | Yes | Lossless JSON over externally provisioned NATS JetStream |
| common-message-irc | No | Yes | Outbound notification projection into a configured IRC channel |
| common-message-signal | No | Yes | Outbound notification projection via an existing local signal-cli daemon |

The first application connectors are intentionally outbound only. Inbound chat, approval handling, native-message identity mapping, automatic replies and feedback-loop prevention need separate designs. See [loop-prevention guidance](../LOOPS.md).

Install only what you need in a Python 3.11+ virtual environment from the repository root; these packages are not published:

```sh
python -m pip install ./sdk/python ./connectors/python ./connectors/nats ./connectors/irc ./connectors/signal
```

The SDK and contract library remain dependency-free except for the contract library's dependency on the SDK itself. NATS and IRC use their existing Python clients; Signal uses the standard library HTTP client and an external daemon.

- [NATS binding](../nats/README.md)
- [IRC sink](../irc/README.md)
- [Signal sink](../signal/README.md)
- [Notification deployment example](notifications/README.md)

Run local tests without real Signal credentials or public IRC:

```sh
python -m unittest discover -s connectors/ecosystem/tests
```

To enable JetStream integration tests, set COMMON_MESSAGE_TEST_NATS to the URL of a **disposable** JetStream server (tests create and delete a randomly named stream). CI starts a local disposable server. The IRC and Signal tests use local protocol test doubles, not real service accounts.

No generic connector runtime, routing service, automatic retry, or deployment agent is implemented. The notification example composes the same independent interfaces.

M4.1 adds defensive admission budgets and machine-readable error categories. See [SDK limits](../../sdk/README.md) and [connector error semantics](../SPECIFICATION.md#51-error-categories-and-admission-limits). Recovery and observability remain host-owned.
