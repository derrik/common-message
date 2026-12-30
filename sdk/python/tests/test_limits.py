import unittest
import json

from common_message import (
    Limits, InvalidMessageError, InvalidPayloadError, ResourceLimitError,
    create, deserialize, serialize, validate,
)


class LimitsTests(unittest.TestCase):
    def setUp(self):
        self.message = {"id": "x", "ts": 0, "source": "test", "body": "hello"}

    def test_byte_boundary(self):
        payload = serialize(self.message)
        size = len(payload.encode("utf-8"))
        self.assertEqual(deserialize(payload, limits=Limits(max_message_bytes=size)), self.message)
        self.assertEqual(serialize(self.message, limits=Limits(max_message_bytes=size)), payload)
        for operation in (
            lambda: deserialize(payload, limits=Limits(max_message_bytes=size-1)),
            lambda: serialize(self.message, limits=Limits(max_message_bytes=size-1)),
        ):
            with self.assertRaises(ResourceLimitError) as ctx:
                operation()
            self.assertEqual(ctx.exception.limit, "max_message_bytes")
        self.assertFalse(validate(self.message, limits=Limits(max_message_bytes=size-1)))
        self.assertTrue(validate(self.message))
        unicode_payload = payload.replace("hello", "😀")
        with self.assertRaises(ResourceLimitError):
            deserialize(unicode_payload, limits=Limits(max_message_bytes=len(unicode_payload)))

    def test_depth_nodes_numbers_and_escaping(self):
        value = {**self.message, "attributes": {"nested": [[1]]}}
        text = serialize(value)
        self.assertEqual(deserialize(text, limits=Limits(max_depth=4)), value)
        for op in (lambda: deserialize(text, limits=Limits(max_depth=3)),
                   lambda: serialize(value, limits=Limits(max_depth=3)),
                   lambda: deserialize(text, limits=Limits(max_nodes=8)),
                   lambda: serialize(value, limits=Limits(max_nodes=8)),
                   lambda: deserialize('{"id":"a","ts":0,"source":"s","body":"x","attributes":{"n":1e' + '0'*500 + '}}', limits=Limits()),
                   lambda: serialize({**self.message, "attributes": {"n": 10**500}}, limits=Limits())):
            with self.assertRaises(ResourceLimitError):
                op()
        payload = serialize({**self.message, "body": '[{}]"\\'})
        self.assertEqual(deserialize(payload, limits=Limits(max_depth=1))["body"], '[{}]"\\')
        self.assertEqual(deserialize('{"id":"x","ts":0,"source":"s","body":"x"}', limits=Limits(max_nodes=9))["ts"], 0)

    def test_error_codes_and_unbounded_core(self):
        for ts in (True, None, "1", 1.5, 9007199254740992):
            with self.assertRaises(InvalidMessageError):
                create(source="test", body="x", ts=ts, limits=Limits())
            with self.assertRaises(InvalidMessageError):
                deserialize(json.dumps({**self.message, "ts": ts}), limits=Limits())
        with self.assertRaises(InvalidPayloadError):
            deserialize('{"id":"a","id":"b"}', limits=Limits())
        with self.assertRaises(InvalidPayloadError):
            deserialize('{"x":', limits=Limits())
        huge = {**self.message, "body": "x"*10000}
        self.assertTrue(validate(huge))
        self.assertFalse(validate(huge, limits=Limits(max_message_bytes=100)))
        for options in ({"max_depth": 129}, {"max_nodes": 0}, {"max_message_bytes": True}):
            with self.assertRaises(ValueError):
                Limits(**options)
