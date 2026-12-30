import tempfile
import unittest
from pathlib import Path

from common_message import Limits, ResourceLimitError, create
from common_message_connectors import InvalidDeliveryError, JsonlSource, JsonlSink


class AdmissionTests(unittest.TestCase):
    def test_bounded_line_and_framing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "messages.jsonl"
            path.write_bytes(b"x"*100_000 + b"\n")
            with JsonlSource(path, limits=Limits(max_message_bytes=128)) as source:
                with self.assertRaises(InvalidDeliveryError) as ctx:
                    source.read()
                self.assertIsInstance(ctx.exception.reason, ResourceLimitError)
                self.assertIsNone(ctx.exception.payload)
                self.assertLessEqual(source._file.tell(), 131)
            path.write_bytes(b'{"id":"x","ts":0,"source":"s","body":"x"}\r\n')
            size = len(path.read_bytes())-2
            with JsonlSource(path, limits=Limits(max_message_bytes=size)) as source:
                self.assertEqual(source.read().message["body"], "x")

    def test_outbound_failure_does_not_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "messages.jsonl"
            with JsonlSink(path, limits=Limits(max_message_bytes=128)) as sink:
                with self.assertRaises(ResourceLimitError):
                    sink.write(create(source="test", body="x"*1000))
                self.assertEqual(path.read_bytes(), b"")
                sink.write(create(source="test", body="ok"))
            self.assertTrue(path.read_bytes())
