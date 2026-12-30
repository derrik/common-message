"""Optional connector contracts and JSONL demonstration binding."""
from .contracts import Delivery, Settlement, Source, Sink, SourceCapabilities, SinkCapabilities
from .jsonl import JsonlSource, JsonlSink

__all__ = [
    "Delivery", "Settlement", "Source", "Sink", "SourceCapabilities",
    "SinkCapabilities", "JsonlSource", "JsonlSink",
]

from .errors import (ConfigurationError, UnsupportedMessageError, ConnectorStateError,
                     TransientError, DeliveryUncertainError, InvalidDeliveryError)
__all__ += ["ConfigurationError", "UnsupportedMessageError", "ConnectorStateError",
            "TransientError", "DeliveryUncertainError", "InvalidDeliveryError"]
