import asyncio
import json
import os
import socketserver
import threading
import unittest
import uuid
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import nats
from nats.js.api import AckPolicy, ConsumerConfig, RetentionPolicy

from common_message import create, Limits, ResourceLimitError
from common_message_connectors import InvalidDeliveryError
from common_message_irc import IrcSink
from common_message_nats import NatsSink, NatsSource
from common_message_signal import SignalSink


@contextmanager
def serving(server):
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


class SignalTests(unittest.TestCase):
    def test_protocol_and_failure(self):
        received = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                received.append((self.path, data))
                result = {"timestamp": 123, "results": [{"type": self.server.result_type}]}
                response = json.dumps({"jsonrpc": "2.0", "id": data["id"], "result": result}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)
            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.result_type = "SUCCESS"
        message = create(source="software-building-system", body="Build complete", attributes={
            "message.title": "Ready", "recipient": "untrusted"})
        with serving(server) as port, SignalSink(
            host="127.0.0.1", port=port, account="test-account", recipient="configured-recipient",
        ) as sink:
            self.assertFalse(sink.capabilities.lossless)
            sink.write(message)
            self.assertEqual(received[0][0], "/api/v1/rpc")
            self.assertEqual(received[0][1]["params"], {
                "account": "test-account", "recipient": ["configured-recipient"],
                "message": "[software-building-system]\nReady\nBuild complete",
            })
            server.result_type = "NETWORK_FAILURE"
            with self.assertRaises(OSError):
                sink.write(message)
            with self.assertRaises(ValueError):
                sink.write({"body": "invalid"})
            self.assertEqual(len(received), 2)
        with self.assertRaises(ValueError):
            sink.write(message)
        with self.assertRaises(ValueError):
            SignalSink(host="192.0.2.1", port=3000, account="a", recipient="b")


class IrcTests(unittest.TestCase):
    def test_local_protocol(self):
        received = []
        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                nick = None
                for raw in self.rfile:
                    line = raw.decode().rstrip("\r\n")
                    received.append(line)
                    if line.startswith("NICK "):
                        nick = line.split()[1]
                    elif line.startswith("USER "):
                        self.wfile.write(f":test 001 {nick} :Welcome\r\n".encode())
                    elif line.startswith("JOIN "):
                        channel = line.split()[1]
                        self.wfile.write(f":{nick}!u@localhost JOIN :{channel}\r\n".encode())
                    elif line.startswith("PING "):
                        token = line.split()[1].lstrip(":")
                        self.wfile.write(f":test PONG test :{token}\r\n".encode())
                    elif line.startswith("QUIT"):
                        break
        server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        with serving(server) as port, IrcSink(
            "127.0.0.1", port=port, channel="#test", nick="cm_test", tls=False, timeout=3,
        ) as sink:
            self.assertFalse(sink.capabilities.lossless)
            message = create(source="software-building-system", body="done\r\nPRIVMSG #other :no")
            sink.write(message)
            with self.assertRaises(ValueError):
                sink.write(create(source="test", body="é" * 500))
            with self.assertRaises(ValueError):
                sink.write({"body": "invalid"})
        self.assertEqual([line for line in received if line.startswith("PRIVMSG")],
                         ["PRIVMSG #test :[software-building-system] done PRIVMSG #other :no"])
        with self.assertRaises(ValueError):
            sink.write(message)
        with self.assertRaises(ValueError):
            IrcSink("localhost", port=6667, channel="#x,#y", nick="cm_test", tls=False)


@unittest.skipUnless(os.environ.get("COMMON_MESSAGE_TEST_NATS"), "disposable JetStream server not configured")
class NatsTests(unittest.TestCase):
    def setUp(self):
        self.url = os.environ["COMMON_MESSAGE_TEST_NATS"]
        self.stream = "CM_TEST_" + uuid.uuid4().hex
        self.subject = "cm.test." + uuid.uuid4().hex
        async def setup():
            nc = await nats.connect(self.url)
            try:
                js = nc.jetstream()
                await js.add_stream(name=self.stream, subjects=[self.subject], retention=RetentionPolicy.LIMITS)
                for name in ("irc", "signal"):
                    await js.add_consumer(self.stream, ConsumerConfig(
                        durable_name=name, filter_subject=self.subject,
                        ack_policy=AckPolicy.EXPLICIT, max_ack_pending=1, ack_wait=20,
                    ))
            finally:
                await nc.close()
        asyncio.run(setup())
        self.addCleanup(self.cleanup_stream)

    def cleanup_stream(self):
        async def clean():
            nc = await nats.connect(self.url)
            try:
                await nc.jetstream().delete_stream(self.stream)
            finally:
                await nc.close()
        asyncio.run(clean())

    def test_fanout_and_settlement(self):
        m = create(source="software-building-system", body="Hello 😀", attributes={"future.key": [None, {"x": 42}]})
        with NatsSink(self.url, stream=self.stream, subject=self.subject) as sink:
            sink.write(m)
            with self.assertRaises(ValueError):
                sink.write({"body": "invalid"})
            self.assertFalse(sink.capabilities.durable_write)
        with NatsSource(self.url, stream=self.stream, consumer="irc", nak_delay=0.1) as a, \
             NatsSource(self.url, stream=self.stream, consumer="signal") as b:
            self.assertTrue(a.capabilities.settlement)
            self.assertTrue(a.capabilities.live)
            self.assertFalse(a.capabilities.replay)
            da, db = a.read(), b.read()
            self.assertEqual(da.message, m)
            self.assertEqual(db.message, m)
            with self.assertRaises(ValueError):
                a.read()
            db.settlement.ack()
            da.settlement.nack()
            with self.assertRaises(ValueError):
                da.settlement.ack()
            again = a.read()
            self.assertEqual(again.message, m)
            again.settlement.ack()
        a.close()
        with self.assertRaises(ValueError):
            a.read()

    def test_poison_record_fails_closed(self):
        async def publish():
            nc = await nats.connect(self.url)
            try:
                await nc.jetstream().publish(self.subject, b'{"bad":true}')
            finally:
                await nc.close()
        asyncio.run(publish())
        with NatsSource(self.url, stream=self.stream, consumer="irc") as source:
            with self.assertRaises(ValueError):
                source.read()
            with self.assertRaises(ValueError):
                source.read()

    def test_explicit_recovery_continues_after_poison_and_oversize(self):
        good = create(source="test", body="ok")
        async def publish():
            nc = await nats.connect(self.url)
            try:
                js = nc.jetstream()
                await js.publish(self.subject, b'{"bad":true}')
                await js.publish(self.subject, b"x"*1024)
                await js.publish(self.subject, json.dumps(good).encode())
            finally:
                await nc.close()
        asyncio.run(publish())
        with NatsSource(self.url, stream=self.stream, consumer="irc",
                        recover_invalid=True, limits=Limits(max_message_bytes=256)) as source:
            with self.assertRaises(InvalidDeliveryError) as first:
                source.read()
            error = first.exception
            self.assertEqual(error.reason.code, "invalid_message")
            self.assertEqual(error.payload, b'{"bad":true}')
            self.assertFalse(hasattr(error.settlement, "ack"))
            with self.assertRaises(ValueError):
                source.read()
            error.settlement.reject()
            with self.assertRaises(InvalidDeliveryError) as second:
                source.read()
            error = second.exception
            self.assertIsInstance(error.reason, ResourceLimitError)
            self.assertEqual(error.payload_size, 1024)
            self.assertIsNone(error.payload)
            error.settlement.reject()
            delivery = source.read()
            self.assertEqual(delivery.message, good)
            delivery.settlement.ack()
