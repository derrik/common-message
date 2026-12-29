import json
import math
import time
import unittest
import uuid
from pathlib import Path

from common_message import create, deserialize, serialize, validate, validate_conventions

ROOT = Path(__file__).resolve().parents[3]

class SDKTests(unittest.TestCase):
    def test_core_fixtures(self):
        for directory, expected in [("examples", True),
                                    ("tests/conformance/valid", True),
                                    ("tests/conformance/invalid", False)]:
            paths = sorted((ROOT / directory).glob("*.json"))
            self.assertTrue(paths)
            for path in paths:
                with self.subTest(path=path.name):
                    payload = path.read_text(encoding="utf-8")
                    value = json.loads(payload)
                    self.assertEqual(validate(value), expected)
                    if expected:
                        self.assertEqual(deserialize(serialize(value)), value)
                        self.assertEqual(deserialize(payload), value)
                    else:
                        with self.assertRaises(ValueError):
                            deserialize(payload)
                        with self.assertRaises(ValueError):
                            serialize(value)

    def test_conventions(self):
        for kind in ("valid", "invalid"):
            cases = json.loads((ROOT / f"conventions/tests/{kind}/cases.json").read_text())
            self.assertTrue(cases)
            for case in cases:
                with self.subTest(case=case["name"]):
                    msg = case["message"]
                    self.assertTrue(validate(msg))
                    self.assertEqual(validate_conventions(msg), sorted(case.get("invalid_keys", [])))
                    self.assertEqual(deserialize(serialize(msg)), msg)
        for path in (ROOT / "conventions/registry").glob("*.json"):
            entry = json.loads(path.read_text())
            self.assertEqual(validate_conventions(create(source="test", attributes={
                entry["key"]: entry["example"]
            })), [])
        for path in (ROOT / "examples").glob("*.json"):
            self.assertEqual(validate_conventions(deserialize(path.read_text())), [])
        with self.assertRaises(ValueError):
            validate_conventions({})

    def test_create(self):
        before = time.time_ns() // 1_000_000
        msg = create(source="test", body="hello")
        self.assertEqual(uuid.UUID(msg["id"]).version, 4)
        self.assertTrue(before <= msg["ts"] <= time.time_ns() // 1_000_000)
        self.assertNotIn("attributes", msg)
        self.assertNotEqual(create(source="test", body="hello")["id"], msg["id"])
        self.assertEqual(create(source="test", attributes={"x": None}, id="opaque", ts=-1),
                         {"source": "test", "attributes": {"x": None}, "id": "opaque", "ts": -1})
        for kwargs in ({}, {"body": None}, {"body": "x", "attributes": None},
                       {"body": "x", "id": None}, {"body": "x", "ts": True}):
            with self.assertRaises(ValueError):
                create(source="test", **kwargs)

    def test_strict_json(self):
        prefix = '{"id":"x","ts":0,"source":"x","attributes":'
        for payload in ('{"id":"x","id":"y","ts":0,"source":"x","body":"x"}',
                        prefix + '{"x":{"a":1,"\\u0061":2}}}',
                        prefix + '{"x":NaN}}', prefix + '{"x":Infinity}}',
                        prefix + '{"x":1e999}}', prefix + '{"x":1e-999}}',
                        prefix + '{"x":0.10000000000000001}}',
                        '{"id":"x","ts":9007199254740991.1,"source":"x","body":"x"}',
                        prefix + '{"x":1,}}'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                deserialize(payload)
        cycle = []
        cycle.append(cycle)
        for value in (float("nan"), math.inf, {1: "x"}, (1, 2), cycle, object()):
            msg = {"id": "x", "ts": 0, "source": "x", "attributes": {"x": value}}
            self.assertFalse(validate(msg))
            with self.assertRaises(ValueError):
                serialize(msg)
        msg = deserialize(prefix + '{"__proto__":{"x":1},"constructor":null,"unicode":"😀"}}')
        self.assertEqual(deserialize(serialize(msg)), msg)

    def test_uri_and_media_edges(self):
        for uri in ("urn:example:x", "file:///tmp/x", "https://[2001:db8::1]/a%20b?q=x#frag",
                    "custom://[v1.a:b]:42/x", "mailto:user@example.com"):
            self.assertEqual(validate_conventions(create(source="test", attributes={"message.url": uri})), [])
        for uri in ("relative", "https://x/%zz", "https://[not-ip]/", "https://x:abc/",
                    "https://x/a b", "https://x/#a#b", "https://x/\n"):
            self.assertEqual(validate_conventions(create(source="test", attributes={"message.url": uri})), ["message.url"])

if __name__ == "__main__":
    unittest.main()
