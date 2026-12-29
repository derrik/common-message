"""Transport-independent CommonMessage reference SDK."""
from ._core import JsonValue, Message, create, validate, serialize, deserialize
from ._conventions import validate_conventions

__all__ = [
    "JsonValue", "Message", "create", "validate", "serialize", "deserialize",
    "validate_conventions",
]
