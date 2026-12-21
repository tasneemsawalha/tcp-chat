"""Small end-to-end check using real localhost TCP connections."""

import socket
import threading

from protocol import receive_message, send_message
from server import ChatServer


def main():
    server = ChatServer(port=0)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    clients = []

    def connect(name):
        sock = socket.create_connection(server.address, timeout=3)
        sock.settimeout(3)
        reader = sock.makefile("rb")
        clients.append((sock, reader))
        send_message(sock, {"type": "join", "name": name})
        assert receive_message(reader)["type"] == "welcome"
        return sock, reader

    def until(reader, kind):
        for _ in range(10):
            message = receive_message(reader)
            assert message is not None, "Unexpected disconnection"
            if message["type"] == kind:
                return message
        raise AssertionError(f"Missing {kind} message")

    try:
        alice, alice_reader = connect("Alice")
        bob, bob_reader = connect("Bob")
        send_message(alice, {"type": "chat", "text": "Hello, مرحبا!"})
        assert until(bob_reader, "chat")["text"] == "Hello, مرحبا!"
        send_message(bob, {"type": "private", "to": "Alice", "text": "Private hello"})
        assert until(alice_reader, "private")["from"] == "Bob"
        send_message(alice, {"type": "users"})
        assert until(alice_reader, "users")["names"] == ["Alice", "Bob"]
        # A duplicate name must not displace the original connected user.
        duplicate = socket.create_connection(server.address, timeout=3)
        duplicate.settimeout(3)
        with duplicate, duplicate.makefile("rb") as duplicate_reader:
            send_message(duplicate, {"type": "join", "name": "alice"})
            assert receive_message(duplicate_reader)["type"] == "error"
        print("PASS: two clients, Unicode broadcast, private message, user list, duplicate-name rejection")
    finally:
        for sock, reader in clients:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            reader.close()
            sock.close()
        server.stop()
        worker.join(timeout=2)


if __name__ == "__main__":
    main()
