"""Host-facing errors; no retry, discard, or telemetry policy."""
from common_message import InvalidMessageError, InvalidPayloadError, ResourceLimitError


class ConfigurationError(ValueError):
    code = "configuration"


class UnsupportedMessageError(ValueError):
    code = "unsupported_message"


class ConnectorStateError(ValueError):
    code = "connector_state"


class TransientError(OSError):
    code = "transient"


class DeliveryUncertainError(OSError):
    code = "delivery_uncertain"


class InvalidDeliveryError(ValueError):
    """Rejected source payload, not a valid CommonMessage.

    Optional reject/nack operations belong to the underlying transport.
    Payload may be absent if beyond configured admission limits.
    """
    code = "invalid_delivery"

    def __init__(self, reason, *, location, payload_size=None, payload=None, settlement=None):
        self.reason = reason
        self.location = location
        self.payload_size = payload_size
        self.payload = payload
        self.settlement = settlement
        super().__init__(f"Invalid delivery at {location}: {getattr(reason, 'code', 'invalid_payload')}")
