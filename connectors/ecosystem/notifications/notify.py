"""Example deployment composition; no shared runtime or routing framework."""
import argparse
import os
from contextlib import ExitStack

from common_message_nats import NatsSource


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", choices=["irc", "signal"])
    args = parser.parse_args()
    env = os.environ
    options = {k: env[v] for k, v in {
        "user": "CM_NATS_USER", "password": "CM_NATS_PASSWORD",
        "user_credentials": "CM_NATS_CREDENTIALS",
    }.items() if v in env}
    with ExitStack() as stack:
        if args.destination == "irc":
            from common_message_irc import IrcSink
            sink = stack.enter_context(IrcSink(
                env["CM_IRC_HOST"], port=int(env["CM_IRC_PORT"]),
                channel=env["CM_IRC_CHANNEL"], nick=env["CM_IRC_NICK"],
                password=env.get("CM_IRC_PASSWORD"),
            ))
        else:
            from common_message_signal import SignalSink
            sink = stack.enter_context(SignalSink(
                host=env["CM_SIGNAL_HOST"], port=int(env["CM_SIGNAL_PORT"]),
                account=env["CM_SIGNAL_ACCOUNT"], recipient=env["CM_SIGNAL_RECIPIENT"],
            ))
        source = stack.enter_context(NatsSource(
            env["CM_NATS_URL"], stream=env["CM_NATS_STREAM"],
            consumer=env["CM_NATS_CONSUMER"], **options,
        ))
        while (delivery := source.read()) is not None:
            try:
                sink.write(delivery.message)
            except Exception:
                if delivery.settlement is not None:
                    delivery.settlement.nack()
                raise
            if delivery.settlement is not None:
                delivery.settlement.ack()


if __name__ == "__main__":
    main()
