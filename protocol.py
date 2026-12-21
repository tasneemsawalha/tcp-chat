"""Newline-delimited JSON messages over a TCP byte stream."""

import json

MAX_MESSAGE_BYTES = 8192


def send_message(sock, message):
    data = json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\n"
    if len(data) > MAX_MESSAGE_BYTES:
        raise ValueError("Message is too large")
    sock.sendall(data)


def receive_message(reader):
    line = reader.readline(MAX_MESSAGE_BYTES + 1)
    if not line:
        return None
    if len(line) > MAX_MESSAGE_BYTES or not line.endswith(b"\n"):
        raise ValueError("Invalid or oversized message")
    message = json.loads(line.decode("utf-8"))
    if not isinstance(message, dict):
        raise ValueError("Expected a JSON object")
    return message
