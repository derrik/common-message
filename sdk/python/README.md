# Python reference SDK

Python 3.11+, zero runtime dependencies. Install locally from the repository root:

```sh
python -m pip install ./sdk/python
```

```python
from common_message import create, validate, serialize, deserialize, validate_conventions

msg = create(source="software-building-system", body="Build completed.",
             attributes={"message.urgency": "normal"})
assert validate(msg)
assert validate_conventions(msg) == []
payload = serialize(msg)
assert deserialize(payload) == msg
```

All fields use keyword arguments for create; id and ts may be explicitly provided for import or deterministic tests. Omitted optional fields remain omitted. Invalid input raises ValueError for create, serialize and deserialize (Python call-signature errors may raise TypeError). validate returns False instead. validate_conventions returns invalid known keys and raises ValueError for invalid core records.

See [SDK documentation](../README.md) for runtime boundaries and test commands. No publishing interface is provided.
