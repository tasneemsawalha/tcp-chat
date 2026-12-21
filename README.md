# TCP Chat 💬

A small networking project built with Python sockets and threads. Multiple terminal clients connect to one server, exchange room messages, and send private messages by username.

## Features

- Concurrent clients, each handled by a separate server thread.
- Unique, case-insensitive usernames and join/leave announcements.
- Room broadcasts, private messages and an online-user list.
- UTF-8 messages, including Arabic text.
- JSON message framing and bounded message sizes.
- No third-party Python packages.

## Quick start

Requires **Python 3.10+**. Open three terminals in this folder.

**1. Start the server**

```sh
python server.py
```

**2. Connect the first user**

```sh
python client.py --name Tasneem
```

**3. Connect another user**

```sh
python client.py --name Sara
```

Type a message and press Enter. Both users receive it.

| Command | Purpose |
| --- | --- |
| `/users` | Show connected usernames |
| `/msg Sara Hi Sara!` | Send a private message to Sara |
| `/help` | Show command help |
| `/quit` | Disconnect |

## Run on a local network

On the server computer:

```sh
python server.py --host 0.0.0.0 --port 5050
```

On a second computer on the same trusted network, replace the example address with the server computer's LAN address:

```sh
python client.py --host 192.168.1.10 --port 5050 --name Sara
```

The server defaults to localhost. LAN connections require the operating system's firewall to allow the chosen port. No router port forwarding is needed for computers on the same local network.

## How it works

```text
Client A ── TCP ──┐
                 ├── Server: username registry + one thread per client
Client B ── TCP ──┘
```

TCP carries a continuous stream of bytes, not separate application messages. `protocol.py` encodes each JSON object as UTF-8 and appends a newline; the receiver reads complete lines, even when TCP splits or combines packets. Frames are limited to 8 KiB, and chat text to 1,000 characters.

The server protects its username registry with a lock. Each connection has a separate write lock so concurrent messages cannot interleave. Private messages are routed only to the recipient and echoed to the sender; room messages go to every connected client.

Example protocol messages:

```json
{"type": "join", "name": "Tasneem"}
{"type": "chat", "text": "Hello everyone"}
{"type": "private", "to": "Sara", "text": "Hi Sara"}
{"type": "users"}
{"type": "quit"}
```

## Files

| File | Role |
| --- | --- |
| `server.py` | Accept connections, manage users and route messages |
| `client.py` | Terminal input and background message receiving |
| `protocol.py` | Shared JSON encoding and message framing |
| `smoke_test.py` | Quick localhost integration check |

## Quick check

```sh
python smoke_test.py
```

Checks two real TCP clients, Unicode broadcast, private delivery, user listing and duplicate-name rejection.

## Scope

This is an educational TCP application for localhost or a trusted LAN. Messages are plaintext; there is no account authentication, encryption, persistent history or production connection limiting. Private routing does not provide encrypted messaging. Terminal input can visually overlap incoming messages; use a terminal with Arabic support for Arabic text. After a server disconnect, press Enter to exit the client.
