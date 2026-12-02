"""Bounded DAP stdio transport."""

import json
import os


MAX_PACKET = 1024 * 1024
MAX_HEADER = 8192
MAX_FIELDS = 32


class ProtocolError(ValueError):
    pass


class Input:
    def __init__(self, fd):
        self.fd = fd
        self.buffer = bytearray()
        self.eof = False

    def fill(self):
        data = os.read(self.fd, 16384)
        self.buffer.extend(data)
        self.eof = not data

    def take(self, count):
        data = bytes(self.buffer[:count])
        del self.buffer[:count]
        return data

    def readline(self, count):
        while True:
            newline = self.buffer.find(b"\n", 0, count)
            if newline >= 0:
                return self.take(newline + 1)
            if self.eof or len(self.buffer) >= count:
                return self.take(count)
            self.fill()

    def read(self, count):
        while not self.eof and len(self.buffer) < count:
            self.fill()
        return self.take(count)


def read_message(stream):
    headers = {}
    remaining = MAX_HEADER
    while True:
        line = stream.readline(remaining + 1)
        if not line:
            if not headers:
                return None
            raise ProtocolError("incomplete DAP header")
        remaining -= len(line)
        if remaining < 0 or not line.endswith(b"\r\n"):
            raise ProtocolError("invalid DAP header extent")
        if line == b"\r\n":
            break
        if len(headers) >= MAX_FIELDS:
            raise ProtocolError("invalid DAP header extent")
        try:
            name, value = line[:-2].decode("ascii").split(":", 1)
        except (ValueError, UnicodeError) as error:
            raise ProtocolError("invalid DAP header") from error
        name = name.lower()
        if not name or name in headers:
            raise ProtocolError("duplicate or empty DAP header")
        headers[name] = value.strip()
    count = headers.get("content-length", "")
    if not count.isascii() or not count.isdecimal() or len(count) > 7:
        raise ProtocolError("invalid DAP Content-Length")
    size = int(count)
    if not 0 < size <= MAX_PACKET:
        raise ProtocolError("DAP message exceeds its size limit")
    payload = stream.read(size)
    if len(payload) != size:
        raise ProtocolError("incomplete DAP message")
    try:
        message = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ProtocolError("invalid DAP JSON") from error
    if (not isinstance(message, dict) or message.get("type") != "request" or
            type(message.get("seq")) is not int or not 0 < message["seq"] < 1 << 31 or
            type(message.get("command")) is not str or not 0 < len(message["command"]) <= 128 or
            not isinstance(message.get("arguments", {}), dict)):
        raise ProtocolError("invalid DAP request envelope")
    return message


class Writer:
    def __init__(self, stream):
        self.stream = stream
        self.sequence = 0

    def write(self, message):
        self.sequence += 1
        payload = json.dumps({"seq": self.sequence, **message}, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
        if len(payload) > MAX_PACKET:
            raise ProtocolError("DAP response exceeds its size limit")
        self.stream.write(f"Content-Length: {len(payload)}\r\n\r\n".encode("ascii") + payload)
        self.stream.flush()

    def reply(self, request, body=None, *, error=None):
        response = {"type": "response", "request_seq": request["seq"], "command": request["command"],
                    "success": error is None}
        if error is not None:
            response["message"] = str(error)[:1024]
        if body is not None:
            response["body"] = body
        self.write(response)

    def event(self, name, body=None):
        message = {"type": "event", "event": name}
        if body is not None:
            message["body"] = body
        self.write(message)
