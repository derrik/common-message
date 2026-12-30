"""Outbound IRC projection. One short-lived session per write."""
import re
import socket
import ssl
import time
import uuid

import irc.client
from common_message import serialize, Limits
from common_message_connectors.errors import (ConfigurationError, ConnectorStateError,
    UnsupportedMessageError, DeliveryUncertainError, TransientError)
from common_message_connectors import SinkCapabilities


def _text(message, limits):
    serialize(message, limits=limits)  # Validate before contacting a server.
    title = message.get("attributes", {}).get("message.title")
    body = message.get("body", "")
    parts = [f"[{message['source']}]"]
    if isinstance(title, str) and title:
        parts.append(title)
    parts.append(body or "(structured message)")
    # Strip IRC control codes and prevent CR/LF/NUL injection.
    return " ".join("".join(c if ord(c) >= 32 and ord(c) != 127 else " "
                            for c in " ".join(parts)).split())


class IrcSink:
    capabilities = SinkCapabilities(lossless=False, durable_write=False)

    def __init__(self, host, *, port, channel, nick, tls=True, timeout=10.0,
                 password=None, context=None, limits=Limits()):
        self.limits = limits
        if not re.fullmatch(r"#[^\s,:\x00-\x1f\x7f]+", channel):
            raise ConfigurationError("A single configured IRC channel is required")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,23}", nick):
            raise ConfigurationError("Invalid configured nickname")
        if not host or not 0 < port < 65536 or timeout <= 0:
            raise ConfigurationError("Invalid IRC endpoint")
        if password and (not tls or any(c in password for c in "\r\n\x00")):
            raise ConfigurationError("IRC passwords require TLS and cannot contain line breaks")
        self.host, self.port, self.channel, self.nick = host, port, channel, nick
        self.timeout, self.password = timeout, password
        self.context = (context or ssl.create_default_context()) if tls else None
        self.closed = False

    def _connect(self, address):
        sock = socket.create_connection(address, timeout=self.timeout)
        try:
            if self.context is not None:
                sock = self.context.wrap_socket(sock, server_hostname=self.host)
            return sock
        except BaseException:
            sock.close()
            raise

    def write(self, message):
        if self.closed:
            raise ConnectorStateError("Connector is closed")
        text = _text(message, self.limits)
        # Conservative byte budget for one IRC line; never silently split/truncate.
        try:
            size = len(f"PRIVMSG {self.channel} :{text}\r\n".encode("utf-8"))
        except UnicodeError as exc:
            raise UnsupportedMessageError("IRC cannot encode this message") from exc
        if size > 512:
            raise UnsupportedMessageError("IRC projection exceeds the 512-byte line limit")
        reactor = irc.client.Reactor()
        conn = reactor.server()
        state = {"welcome": False, "joined": False, "pong": False, "error": False}
        token = uuid.uuid4().hex

        def event(c, e):
            if e.type == "welcome":
                state["welcome"] = True
            elif e.type == "join" and e.source and e.source.nick == self.nick and e.target == self.channel:
                state["joined"] = True
            elif e.type == "pong" and token in ([e.target] + list(e.arguments)):
                state["pong"] = True
            elif e.type in {
                "disconnect", "error", "nicknameinuse", "erroneusnickname",
                "passwdmismatch", "nosuchchannel", "cannotjoinchannel",
                "channelisfull", "inviteonlychan", "bannedfromchan",
                "badchannelkey", "cannotsendtochan", "notregistered", "notonchannel",
            }:
                state["error"] = True

        reactor.add_global_handler("all_events", event)

        def wait(key):
            deadline = time.monotonic() + self.timeout
            while not state[key]:
                if state["error"] or not conn.is_connected():
                    raise OSError("IRC session rejected or disconnected")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"IRC timed out waiting for {key}")
                reactor.process_once(min(remaining, 0.2))
            if state["error"]:
                raise OSError("IRC session rejected")

        attempted_send = False
        try:
            conn.connect(self.host, self.port, self.nick, password=self.password,
                         connect_factory=self._connect)
            wait("welcome")
            conn.join(self.channel)
            wait("joined")
            attempted_send = True
            conn.privmsg(self.channel, text)
            conn.ping(token)
            wait("pong")  # A server round trip, not a delivery receipt.
        except Exception as exc:
            error = DeliveryUncertainError if attempted_send else TransientError
            raise error("IRC send failed" if attempted_send else "IRC session setup failed") from exc
        finally:
            if conn.is_connected():
                try:
                    conn.disconnect("CommonMessage notification")
                except Exception:
                    pass  # Cleanup does not change the observed send outcome.

    def close(self):
        self.closed = True

    def __enter__(self):
        if self.closed:
            raise ConnectorStateError("Connector is closed")
        return self

    def __exit__(self, *_):
        self.close()
