"""Transport-independent CommonMessage reference SDK."""
from ._core import JsonValue, Message, create, validate, serialize, deserialize
from ._conventions import validate_conventions
from ._limits import Limits, InvalidMessageError, InvalidPayloadError, ResourceLimitError

__all__ = [
    "JsonValue", "Message", "create", "validate", "serialize", "deserialize",
    "validate_conventions", "Limits", "InvalidMessageError", "InvalidPayloadError", "ResourceLimitError",
]
