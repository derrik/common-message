"""Outbound Signal projection via a local signal-cli HTTP JSON-RPC daemon."""
import http.client
import ipaddress
import json
import uuid

from common_message import serialize, Limits
from common_message_connectors.errors import (ConfigurationError, ConnectorStateError,
    UnsupportedMessageError, DeliveryUncertainError, TransientError)
from common_message_connectors import SinkCapabilities


class SignalSink:
    capabilities = SinkCapabilities(lossless=False, durable_write=False)

    def __init__(self, *, host, port, account, recipient, timeout=30.0, limits=Limits()):
        self.limits = limits
        # signal-cli's HTTP daemon is not a public authenticated API.
        if not ipaddress.ip_address(host).is_loopback:
            raise ConfigurationError("Use a literal loopback address for signal-cli")
        if not account or not recipient or timeout <= 0 or not 0 < port < 65536:
            raise ConfigurationError("Explicit account, recipient, port and timeout required")
        self.host, self.port, self.account, self.recipient = host, port, account, recipient
        self.timeout, self.closed = timeout, False

    def write(self, message):
        if self.closed:
            raise ConnectorStateError("Connector is closed")
        serialize(message, limits=self.limits)
        title = message.get("attributes", {}).get("message.title")
        body = message.get("body", "")
        text = f"[{message['source']}]\n"
        if isinstance(title, str) and title:
            text += title + "\n"
        text += body or "(structured message)"
        request_id = uuid.uuid4().hex
        payload = json.dumps({
            "jsonrpc": "2.0", "id": request_id, "method": "send",
            "params": {"account": self.account, "recipient": [self.recipient], "message": text},
        }).encode("utf-8")
        conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        try:
            conn.request("POST", "/api/v1/rpc", payload, {"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                raise OSError(f"Signal RPC HTTP status {response.status}")
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise OSError("Signal RPC response too large")
            data = json.loads(raw)
            if (not isinstance(data, dict) or data.get("jsonrpc") != "2.0"
                    or data.get("id") != request_id or "error" in data):
                raise OSError("Signal RPC failed or response did not match request")
            result = data.get("result")
            results = result.get("results") if isinstance(result, dict) else None
            # Fail closed when per-recipient success is not reported; timestamp alone is insufficient.
            if (not isinstance(results, list) or len(results) != 1
                    or not isinstance(results[0], dict) or results[0].get("type") != "SUCCESS"):
                raise OSError("Signal send was unsuccessful or outcome is unknown")
        except Exception as exc:
            raise DeliveryUncertainError("Signal RPC send failed or outcome is unknown") from exc
        finally:
            conn.close()

    def close(self):
        self.closed = True

    def __enter__(self):
        if self.closed:
            raise ConnectorStateError("Connector is closed")
        return self

    def __exit__(self, *_):
        self.close()
