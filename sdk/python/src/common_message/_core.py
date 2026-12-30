"""Core v0.1 data model; standard library only."""
import json
import math
import time
import uuid
from decimal import Decimal, InvalidOperation
from typing import NotRequired, TypedDict, Union, cast
from ._limits import Limits, InvalidMessageError, InvalidPayloadError, check_text, check_value

JsonValue = Union[None, bool, int, float, str, list["JsonValue"], dict[str, "JsonValue"]]

class Message(TypedDict):
    id: str
    ts: int
    source: str
    body: NotRequired[str]
    attributes: NotRequired[dict[str, JsonValue]]

class _Missing:
    pass

_MISSING = _Missing()
_KEYS = frozenset(("id", "ts", "source", "body", "attributes"))
_SAFE = 9007199254740991

def _json_value(value, active):
    t = type(value)
    if value is None or t in (str, bool, int):
        return True
    if t is float:
        return math.isfinite(value)
    if t not in (list, dict) or id(value) in active:
        return False
    active.add(id(value))
    try:
        if t is list:
            return all(_json_value(v, active) for v in value)
        return all(type(k) is str and _json_value(v, active) for k, v in value.items())
    finally:
        active.remove(id(value))

def validate(value: object, *, limits: Limits | None = None) -> bool:
    """Check core structure and JSON compatibility, not semantic conventions."""
    try:
        if limits is not None:
            serialize(value, limits=limits)
            return True
        if type(value) is not dict or not _json_value(value, set()):
            return False
        if not {"id", "ts", "source"} <= value.keys() <= _KEYS:
            return False
        if not all(type(value[k]) is str and value[k] != "" for k in ("id", "source")):
            return False
        ts = value["ts"]
        if type(ts) not in (int, float) or not -_SAFE <= ts <= _SAFE:
            return False
        if type(ts) is float and not ts.is_integer():
            return False
        if "body" in value and type(value["body"]) is not str:
            return False
        if "attributes" in value and type(value["attributes"]) is not dict:
            return False
        return bool(value.get("body") or value.get("attributes"))
    except (RecursionError, ValueError, TypeError):
        return False

def _require(value: object) -> Message:
    if not validate(value):
        raise InvalidMessageError("Invalid CommonMessage core record or non-JSON value")
    return cast(Message, value)

def create(*, source: str, body: str | _Missing = _MISSING,
           attributes: dict[str, JsonValue] | _Missing = _MISSING,
           id: str | _Missing = _MISSING, ts: int | _Missing = _MISSING,
           limits: Limits | None = None) -> Message:
    """Create a record; generate UUIDv4 and epoch milliseconds when omitted."""
    record = {
        "id": str(uuid.uuid4()) if id is _MISSING else id,
        "ts": time.time_ns() // 1_000_000 if ts is _MISSING else ts,
        "source": source,
    }
    if body is not _MISSING:
        record["body"] = body
    if attributes is not _MISSING:
        record["attributes"] = attributes
    if limits is not None:
        serialize(record, limits=limits)
    result = _require(record)
    result["ts"] = int(result["ts"])
    return result

def serialize(message: object, *, limits: Limits | None = None) -> str:
    """Validate and encode JSON. No convention validation is implicit."""
    if limits is not None:
        check_value(message, limits)
    _require(message)
    try:
        payload = json.dumps(message, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    except (ValueError, OverflowError, RecursionError) as exc:
        raise InvalidMessageError("Record cannot be serialized in this runtime") from exc
    if limits is not None:
        check_text(payload, limits)
    return payload

def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidPayloadError("Duplicate JSON member")
        result[key] = value
    return result

def _reject_constant(token):
    raise InvalidPayloadError("Non-JSON number")

def _parse_float(token):
    value = float(token)
    if not math.isfinite(value):
        raise InvalidPayloadError("Number outside finite runtime range")
    # Do not silently round a decimal token to a different decimal on re-encoding.
    try:
        if Decimal(token) != Decimal(repr(value)):
            raise InvalidPayloadError("Number cannot round-trip in this runtime")
    except InvalidOperation as exc:
        raise InvalidPayloadError("Number outside runtime precision") from exc
    return value

def deserialize(payload: str, *, limits: Limits | None = None) -> Message:
    """Decode strict JSON text, including duplicate-key checks at every depth."""
    if type(payload) is not str:
        raise InvalidPayloadError("Expected JSON text")
    if limits is not None:
        check_text(payload, limits)
    try:
        value = json.loads(payload, object_pairs_hook=_unique_object,
                           parse_constant=_reject_constant, parse_float=_parse_float)
    except InvalidPayloadError:
        raise
    except (ValueError, RecursionError, OverflowError) as exc:
        raise InvalidPayloadError("Invalid JSON or JSON exceeds runtime limits") from exc
    result = _require(value)
    result["ts"] = int(result["ts"])
    return result
