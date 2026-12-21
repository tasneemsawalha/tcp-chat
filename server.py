"""Multi-client TCP chat server using only the Python standard library."""

import argparse
import logging
import re
import socket
import threading
from dataclasses import dataclass, field

from protocol import receive_message, send_message

LOG = logging.getLogger("tcp-chat")
USERNAME = re.compile(r"[A-Za-z0-9_]{1,20}\Z")


@dataclass(eq=False)
class Peer:
    socket: socket.socket
    name: str
    write_lock: threading.Lock = field(default_factory=threading.Lock)

    def send(self, message):
        # Two threads must never interleave bytes on the same connection.
        with self.write_lock:
            send_message(self.socket, message)


class ChatServer:
    def __init__(self, host="127.0.0.1", port=5050):
        self.address = (host, port)
        self.peers = {}
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(self.address)
        self.address = self.listener.getsockname()

    def broadcast(self, message):
        with self.lock:
            peers = list(self.peers.values())
        for peer in peers:
            try:
                peer.send(message)
            except OSError:
                # The receiving thread will remove disconnected peers.
                try:
                    peer.socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def handle(self, connection):
        peer = None
        reader = connection.makefile("rb")
        try:
            connection.settimeout(15)
            hello = receive_message(reader)
            if not hello or hello.get("type") != "join":
                raise ValueError("The first message must be a join request")
            name = hello.get("name", "")
            if not isinstance(name, str) or not USERNAME.fullmatch(name):
                raise ValueError("Use 1–20 letters, numbers or underscores for your name")
            with self.lock:
                if name.casefold() in self.peers:
                    raise ValueError("That username is already connected")
                peer = Peer(connection, name)
                # Send the welcome before making the peer visible to broadcasts.
                peer.send({"type": "welcome", "name": name})
                self.peers[name.casefold()] = peer
            connection.settimeout(None)
            LOG.info("%s joined", name)
            self.broadcast({"type": "system", "text": f"{name} joined the room"})
            while not self.stopping.is_set():
                message = receive_message(reader)
                if message is None or message.get("type") == "quit":
                    break
                kind = message.get("type")
                if kind == "users":
                    with self.lock:
                        names = sorted(p.name for p in self.peers.values())
                    peer.send({"type": "users", "names": names})
                elif kind in ("chat", "private"):
                    text = message.get("text")
                    if not isinstance(text, str) or not text.strip() or len(text) > 1000:
                        peer.send({"type": "error", "text": "Messages must contain 1–1000 characters"})
                        continue
                    outgoing = {"type": kind, "from": name, "text": text.strip()}
                    if kind == "chat":
                        self.broadcast(outgoing)
                    else:
                        recipient = message.get("to")
                        with self.lock:
                            target = self.peers.get(recipient.casefold()) if isinstance(recipient, str) else None
                        if target is None:
                            peer.send({"type": "error", "text": "User is not connected"})
                            continue
                        outgoing["to"] = target.name
                        try:
                            target.send(outgoing)
                        except OSError:
                            peer.send({"type": "error", "text": "Recipient disconnected"})
                            continue
                        if target is not peer:
                            peer.send(outgoing)
                else:
                    peer.send({"type": "error", "text": "Unknown message type"})
        except (ValueError, UnicodeError) as error:
            try:
                if peer:
                    peer.send({"type": "error", "text": str(error)})
                else:
                    send_message(connection, {"type": "error", "text": str(error)})
            except OSError:
                pass
        except OSError:
            pass
        finally:
            with self.lock:
                registered = peer is not None and self.peers.get(peer.name.casefold()) is peer
                if registered:
                    del self.peers[peer.name.casefold()]
            reader.close()
            connection.close()
            if registered:
                LOG.info("%s left", peer.name)
                self.broadcast({"type": "system", "text": f"{peer.name} left the room"})

    def serve_forever(self):
        self.listener.listen(32)
        self.listener.settimeout(0.5)
        LOG.info("Listening on %s:%s", *self.address)
        while not self.stopping.is_set():
            try:
                connection, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                if self.stopping.is_set():
                    break
                raise
            threading.Thread(target=self.handle, args=(connection,), daemon=True).start()

    def stop(self):
        self.stopping.set()
        self.listener.close()
        with self.lock:
            peers = list(self.peers.values())
        for peer in peers:
            try:
                peer.socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Interface to bind (default: localhost)")
    parser.add_argument("--port", type=int, default=5050)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    server = None
    try:
        server = ChatServer(args.host, args.port)
        server.serve_forever()
    except KeyboardInterrupt:
        LOG.info("Stopping server")
    except OSError as error:
        parser.exit(1, f"Server error: {error}\n")
    finally:
        if server:
            server.stop()


if __name__ == "__main__":
    main()
