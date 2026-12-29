import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from common_message import create, deserialize, serialize, validate, validate_conventions
from common_message_connectors import (
    Delivery, JsonlSource, JsonlSink, SourceCapabilities, SinkCapabilities,
)
from common_message_connectors.__main__ import copy_file

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "connectors/tests/fixtures/messages.jsonl"


def read_all(source):
    records = []
    while (delivery := source.read()) is not None:
        records.append(delivery.message)
    return records


class JsonlTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "messages.jsonl"
        self.expected = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]

    def test_c01_c03_c08_independent_reads_and_terminal_eof(self):
        with JsonlSource(FIXTURE) as a, JsonlSource(FIXTURE) as b:
            first = a.read()
            self.assertEqual(first.message, self.expected[0])
            self.assertIsNone(first.settlement)
            self.assertEqual(read_all(b), self.expected)
            self.assertEqual([first.message] + read_all(a), self.expected)
            self.assertIsNone(a.read())
            self.assertIsNone(b.read())
        a.close()
        b.close()
        with self.assertRaises(ValueError):
            a.read()
        self.assertEqual(len(self.expected), 5)

    def test_c02_c04_c05_c06_lossless_round_trip(self):
        with JsonlSink(self.path) as sink:
            for message in self.expected:
                self.assertTrue(validate(message))
                sink.write(message)
            self.assertEqual(len(self.path.read_bytes().splitlines()), 5)
        with JsonlSource(self.path) as source:
            output = read_all(source)
        self.assertEqual(output, self.expected)
        self.assertEqual(output[0], output[-1])
        self.assertNotIn("attributes", output[0])
        self.assertNotIn("body", output[1])
        self.assertEqual(output[2]["body"], "")
        self.assertEqual(output[3]["attributes"], {})
        self.assertEqual(validate_conventions(output[1]), ["message.urgency"])
        self.assertEqual(output[1]["attributes"]["vendor.future"]["nested"][4]["__proto__"], "literal")
        self.assertEqual(output[0]["body"], "Hello\nworld 😀")
        sink.close()
        with self.assertRaises(ValueError):
            sink.write(self.expected[0])

    def test_c07_all_core_fixtures(self):
        valid_paths = list((ROOT / "examples").glob("*.json"))
        valid_paths += list((ROOT / "tests/conformance/valid").glob("*.json"))
        invalid_paths = list((ROOT / "tests/conformance/invalid").glob("*.json"))
        self.assertTrue(valid_paths and invalid_paths)
        with JsonlSink(self.path) as sink:
            for fixture in sorted(valid_paths):
                with self.subTest(fixture=fixture.name):
                    expected = deserialize(fixture.read_text(encoding="utf-8"))
                    # Exercise both directions independently.
                    source_path = Path(self.tmp.name) / "fixture.jsonl"
                    source_path.write_bytes((serialize(expected) + "\n").encode("utf-8"))
                    with JsonlSource(source_path) as source:
                        self.assertEqual(read_all(source), [expected])
                    sink.write(expected)
            before = self.path.read_bytes()
            for fixture in sorted(invalid_paths):
                with self.subTest(fixture=fixture.name):
                    value = json.loads(fixture.read_text(encoding="utf-8"))
                    with self.assertRaises(ValueError):
                        sink.write(value)
                    self.assertEqual(self.path.read_bytes(), before)
                    source_path.write_text(json.dumps(value) + "\n", encoding="utf-8")
                    with JsonlSource(source_path) as source:
                        with self.assertRaises(ValueError):
                            source.read()
            # A validation failure does not poison the sink.
            sink.write(self.expected[0])
        with JsonlSource(self.path) as source:
            self.assertEqual(len(read_all(source)), len(valid_paths) + 1)

    def test_c09_capabilities(self):
        with JsonlSource(FIXTURE) as source, JsonlSink(self.path) as sink:
            self.assertEqual(source.capabilities, SourceCapabilities(replay=True, lossless=True))
            self.assertEqual(sink.capabilities, SinkCapabilities(lossless=True))
            self.assertIsNone(source.read().settlement)

    def test_c10_composition_with_unrelated_connectors(self):
        class MemorySink:
            capabilities = SinkCapabilities(lossless=True)

            def __init__(self):
                self.records = []

            def write(self, message):
                self.records.append(deserialize(serialize(message)))

            def close(self):
                pass

        class MemorySource:
            capabilities = SourceCapabilities(lossless=True)

            def __init__(self, records):
                self.records = iter(records)

            def read(self):
                record = next(self.records, None)
                return None if record is None else Delivery(record)

            def close(self):
                pass

        memory = MemorySink()
        with JsonlSource(FIXTURE) as source:
            while (delivery := source.read()) is not None:
                memory.write(delivery.message)
        self.assertEqual(memory.records, self.expected)
        source = MemorySource(memory.records)
        with JsonlSink(self.path) as sink:
            while (delivery := source.read()) is not None:
                sink.write(delivery.message)
        with JsonlSource(self.path) as copied:
            self.assertEqual(read_all(copied), self.expected)

    def test_c11_framing(self):
        line = json.dumps(self.expected[0], ensure_ascii=False).encode("utf-8")
        self.path.write_bytes(line + b"\r\n" + line + b"\n")
        with JsonlSource(self.path) as source:
            self.assertEqual(read_all(source), [self.expected[0]] * 2)
        self.path.write_bytes(b"")
        with JsonlSource(self.path) as source:
            self.assertIsNone(source.read())
            self.assertIsNone(source.read())
        for malformed in (
            b"\n", b" \t\n", b"\xff\n", b"\xef\xbb\xbf" + line + b"\n",
            b"{bad}\n", line, b'{"id":"a","id":"b","ts":0,"source":"x","body":"x"}\n',
            b'{"id":"a","ts":0,"source":"x","attributes":{"a":1,"\\u0061":2}}\n',
            b'{"id":"a","ts":0,"source":"x","attributes":{"a":1e999}}\n',
            b'{"id":"a","ts":0,"source":"x","attributes":{"a":0.10000000000000001}}\n',
        ):
            with self.subTest(malformed=malformed):
                self.path.write_bytes(line + b"\n" + malformed)
                with JsonlSource(self.path) as source:
                    self.assertEqual(source.read().message, self.expected[0])
                    with self.assertRaisesRegex(ValueError, "line 2"):
                        source.read()
                    with self.assertRaisesRegex(ValueError, "Source failed"):
                        source.read()

    def test_c12_append_and_failure_isolation(self):
        self.assertEqual(copy_file(FIXTURE, self.path), 5)
        initial = self.path.read_bytes()
        self.assertEqual(copy_file(FIXTURE, self.path), 5)
        self.assertEqual(self.path.read_bytes(), initial * 2)
        self.path.write_bytes(initial + b'{"partial"')
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "unterminated"):
            JsonlSink(self.path)
        self.assertEqual(self.path.read_bytes(), before)
        with self.assertRaises(ValueError):
            copy_file(self.path, self.path)
        alias = self.path.with_name("alias.jsonl")
        os.link(self.path, alias)
        with self.assertRaises(ValueError):
            copy_file(self.path, alias)
        self.assertEqual(self.path.read_bytes(), before)

    def test_eof_does_not_become_live(self):
        self.path.touch()
        with JsonlSource(self.path) as source:
            self.assertIsNone(source.read())
            # After EOF, an append does not reopen this finite source.
            with JsonlSink(self.path) as sink:
                sink.write(self.expected[0])
            self.assertIsNone(source.read())
        with JsonlSource(self.path) as source:
            self.assertEqual(read_all(source), [self.expected[0]])

    def test_ambiguous_io_failure_poisoned(self):
        # Inject an I/O failure without claiming crash durability.
        sink = JsonlSink(self.path)
        sink.close()
        fake = Mock()
        fake.closed = False
        fake.write.side_effect = OSError("disk full")
        sink._file = fake
        with self.assertRaisesRegex(OSError, "disk full"):
            sink.write(self.expected[0])
        with self.assertRaisesRegex(ValueError, "Sink failed"):
            sink.write(self.expected[0])
        self.assertEqual(fake.write.call_count, 1)
        sink.close()

    def test_cli_reports_partial_progress_by_leaving_earlier_records(self):
        source = Path(self.tmp.name) / "input.jsonl"
        source.write_text(serialize(create(source="test", body="one")) + "\n\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "line 2"):
            copy_file(source, self.path)
        with JsonlSource(self.path) as copied:
            self.assertEqual(len(read_all(copied)), 1)


if __name__ == "__main__":
    unittest.main()
