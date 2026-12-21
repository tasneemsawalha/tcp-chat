"""Interactive terminal client for the TCP chat server."""

import argparse
import socket
import threading

from protocol import receive_message, send_message

HELP = """Commands:
  /users                List connected users
  /msg NAME MESSAGE     Send a private message
  /help                 Show these commands
  /quit                 Leave the chat
Anything else is sent to the whole room.
"""


def display(message):
    kind = message.get("type")
    if kind == "chat":
        text = f"{message['from']}: {message['text']}"
    elif kind == "private":
        text = f"[private {message['from']} -> {message['to']}] {message['text']}"
    elif kind == "users":
        text = "Online: " + ", ".join(message["names"])
    elif kind in ("system", "error"):
        text = f"[{kind}] {message['text']}"
    else:
        return
    # Strip terminal control characters from remotely supplied text.
    text = "".join(char for char in text if char.isprintable())
    print(f"\r{text}\n> ", end="", flush=True)


def run(host, port, name):
    stopped = threading.Event()
    with socket.create_connection((host, port), timeout=10) as connection:
        with connection.makefile("rb") as reader:
            send_message(connection, {"type": "join", "name": name})
            welcome = receive_message(reader)
            if not welcome or welcome.get("type") != "welcome":
                raise ValueError(welcome.get("text", "Join rejected") if welcome else "Server disconnected")
            connection.settimeout(None)
            print(f"\nTCP CHAT | Connected as {welcome['name']} at {host}:{port}\n")
            print(HELP)

            def receive_loop():
                try:
                    while not stopped.is_set():
                        message = receive_message(reader)
                        if message is None:
                            break
                        display(message)
                except (OSError, ValueError, UnicodeError, KeyError, TypeError):
                    pass
                finally:
                    stopped.set()
                    print("\nConnection closed. Press Enter to exit.", flush=True)

            receiver = threading.Thread(target=receive_loop, daemon=True)
            receiver.start()
            try:
                while not stopped.is_set():
                    line = input("> ").strip()
                    if stopped.is_set():
                        break
                    if not line:
                        continue
                    if line == "/quit":
                        send_message(connection, {"type": "quit"})
                        break
                    if line == "/help":
                        print(HELP)
                        continue
                    if line == "/users":
                        message = {"type": "users"}
                    elif line.startswith("/msg "):
                        parts = line.split(maxsplit=2)
                        if len(parts) != 3:
                            print("Usage: /msg NAME MESSAGE")
                            continue
                        message = {"type": "private", "to": parts[1], "text": parts[2]}
                    elif line.startswith("/"):
                        print("Unknown command. Type /help.")
                        continue
                    else:
                        message = {"type": "chat", "text": line}
                    if len(message.get("text", "")) > 1000:
                        print("Please keep messages within 1000 characters.")
                        continue
                    send_message(connection, message)
            except (KeyboardInterrupt, EOFError):
                pass
            finally:
                stopped.set()
                try:
                    connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                receiver.join(timeout=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5050)
    parser.add_argument("--name", required=True, help="1–20 ASCII letters, digits or underscores")
    args = parser.parse_args()
    try:
        run(args.host, args.port, args.name)
    except (OSError, ValueError, UnicodeError) as error:
        parser.exit(1, f"Connection error: {error}\n")


if __name__ == "__main__":
    main()
