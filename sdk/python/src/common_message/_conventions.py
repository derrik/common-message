"""Optional validators for the seven experimental v0.1 conventions."""
import ipaddress
import re
from ._core import _require

_COMPONENT = r"(?:[A-Za-z0-9._~!$&'()*+,;=-]|%[0-9A-Fa-f]{2})"
_URI = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):([^?#]*)(?:\?([^#]*))?(?:#(.*))?")
_MIME = re.compile(r"[A-Za-z0-9!#$%&'*+.^_\x60|~-]+/[A-Za-z0-9!#$%&'*+.^_\x60|~-]+")
_URGENCIES = ("low", "normal", "high", "critical")

def _nonempty(v):
    return type(v) is str and bool(v)

def _part(value, extra):
    return re.fullmatch("(?:" + _COMPONENT + "|" + extra + ")*", value) is not None

def _authority(value):
    if "@" in value:
        userinfo, value = value.split("@", 1)
        if not _part(userinfo, ":"):
            return False
    if value.startswith("["):
        match = re.fullmatch(r"\[([^\]]+)\](?::[0-9]*)?", value)
        if not match:
            return False
        host = match[1]
        if re.fullmatch(r"[vV][0-9A-Fa-f]+\.[A-Za-z0-9._~!$&'()*+,;=:-]+", host):
            return True
        try:
            return "%" not in host and bool(ipaddress.IPv6Address(host))
        except ValueError:
            return False
    host, sep, port = value.partition(":")
    return _part(host, "(?!)") and (not sep or re.fullmatch(r"[0-9]*", port) is not None)

def _uri(v):
    if type(v) is not str or any(not 33 <= ord(c) <= 126 for c in v):
        return False
    m = _URI.fullmatch(v)
    if not m:
        return False
    _, path, query, fragment = m.groups()
    if path.startswith("//"):
        authority, slash, rest = path[2:].partition("/")
        if not _authority(authority):
            return False
        path = slash + rest
    return (_part(path, "[:@/]") and
            (query is None or _part(query, "[:@/?]")) and
            (fragment is None or _part(fragment, "[:@/?]")))

def _attachments(v):
    return type(v) is list and bool(v) and all(
        type(item) is dict and _uri(item.get("uri"))
        and ("name" not in item or _nonempty(item["name"]))
        and ("content_type" not in item or
             (type(item["content_type"]) is str and _MIME.fullmatch(item["content_type"]) is not None))
        for item in v
    )

_VALIDATORS = {
    "message.title": _nonempty,
    "message.urgency": lambda v: type(v) is str and v in _URGENCIES,
    "message.type": _nonempty,
    "message.url": _uri,
    "message.reply_to": _nonempty,
    "message.correlation_id": _nonempty,
    "message.attachments": _attachments,
}

def validate_conventions(message: object) -> list[str]:
    """Return sorted invalid known keys; raise on invalid core; ignore unknown keys."""
    record = _require(message)
    return sorted(k for k, v in record.get("attributes", {}).items()
                  if k in _VALIDATORS and not _VALIDATORS[k](v))
