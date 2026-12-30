"""Optional admission budgets; these do not change core validity."""
from dataclasses import dataclass, fields


class InvalidMessageError(ValueError):
    code = "invalid_message"


class InvalidPayloadError(ValueError):
    code = "invalid_payload"


class ResourceLimitError(ValueError):
    code = "resource_limit"

    def __init__(self, limit):
        self.limit = limit
        super().__init__(f"CommonMessage resource limit exceeded: {limit}")


@dataclass(frozen=True)
class Limits:
    max_message_bytes: int = 1_048_576
    max_depth: int = 32
    max_nodes: int = 10_000
    max_number_chars: int = 256

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if type(value) is not int or not 0 < value <= 2**31 - 1:
                raise ValueError(f"Invalid limit: {field.name}")
        if self.max_depth > 128:
            raise ValueError("Bounded mode supports max_depth <= 128")


def check_bytes(payload: bytes, limits: Limits | None) -> None:
    if limits is not None and len(payload) > limits.max_message_bytes:
        raise ResourceLimitError("max_message_bytes")


def check_text(payload: str, limits: Limits) -> None:
    # Count UTF-8 bytes in bounded chunks; do not allocate an encoded copy.
    if len(payload) > limits.max_message_bytes:
        raise ResourceLimitError("max_message_bytes")
    size = 0
    for i in range(0, len(payload), 4096):
        try:
            size += len(payload[i:i + 4096].encode("utf-8"))
        except UnicodeError as exc:
            raise InvalidPayloadError("Invalid UTF-8 text") from exc
        if size > limits.max_message_bytes:
            raise ResourceLimitError("max_message_bytes")
    # Lexical admission pass before allocating a JSON object tree.
    # Grammar and duplicate keys are checked by the strict decoder afterward.
    depth = nodes = i = 0
    while i < len(payload):
        c = payload[i]
        if c in " \r\n\t,:":
            i += 1
            continue
        if c in "]}":
            depth -= 1
            if depth < 0:
                raise InvalidPayloadError("Unexpected closing delimiter")
            i += 1
            continue
        nodes += 1
        if nodes > limits.max_nodes:
            raise ResourceLimitError("max_nodes")
        if c in "[{":
            depth += 1
            if depth > limits.max_depth:
                raise ResourceLimitError("max_depth")
            i += 1
        elif c == '"':
            i += 1
            while i < len(payload):
                if payload[i] == '"':
                    i += 1
                    break
                i += 2 if payload[i] == "\\" else 1
        else:
            start = i
            while i < len(payload) and payload[i] not in ' \r\n\t,:[{}]"':
                i += 1
                if c in "-0123456789" and i - start > limits.max_number_chars:
                    raise ResourceLimitError("max_number_chars")


def check_value(value, limits: Limits) -> None:
    # Lower-bound encoded size and bound traversal before serialization.
    # Final output is checked exactly; escaping may expand this lower bound.
    nodes = size = 0
    active = set()

    def visit(v, depth):
        nonlocal nodes, size
        nodes += 1
        size += 1
        if nodes > limits.max_nodes:
            raise ResourceLimitError("max_nodes")
        if type(v) is str:
            size += len(v)
        elif type(v) is int:
            # Lower bound on decimal digit count, without converting a huge int.
            digits = max(1, (max(0, v.bit_length() - 1) * 30102) // 100000 + 1)
            size += digits
            if digits > limits.max_number_chars:
                raise ResourceLimitError("max_number_chars")
        if size > limits.max_message_bytes:
            raise ResourceLimitError("max_message_bytes")
        if type(v) not in (dict, list):
            return
        if depth >= limits.max_depth:
            raise ResourceLimitError("max_depth")
        if id(v) in active:
            raise InvalidMessageError("Cyclic JSON value")
        active.add(id(v))
        try:
            if type(v) is list:
                if len(v) > limits.max_nodes - nodes:
                    raise ResourceLimitError("max_nodes")
                for item in v:
                    visit(item, depth + 1)
            else:
                if len(v) * 2 > limits.max_nodes - nodes:
                    raise ResourceLimitError("max_nodes")
                for key, item in v.items():
                    visit(key, depth + 1)
                    visit(item, depth + 1)
        finally:
            active.remove(id(v))

    visit(value, 0)
