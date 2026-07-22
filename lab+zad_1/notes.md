 Can you explain every line in the server

● Lines 1–3: Imports
  - socket — low-level networking (TCP/UDP sockets)
  - threading — for Lock and spawning the UDP listener thread
  - ThreadPoolExecutor — a thread pool that reuses threads instead of creating a new one per
  client

  Lines 5–6: Constants
  - HOST / PORT — server listens on localhost:9050

  Lines 8–10: Shared state
  - clients — maps each TCP socket to its nick (so the server knows who is connected)
  - udp_clients — maps each (ip, port) tuple to a nick (so the server knows where to forward
  UDP)
  - clients_lock — a mutex protecting both dicts from race conditions when multiple threads
  read/write them

  ---
  Lines 13–22: broadcast_tcp
  - 14–15: Acquires the lock, builds a list of all TCP sockets except the sender
  - 16–18: Sends the encoded message to each target via sendall (guarantees full send)
  - 19–22: If a send fails (client disconnected), removes that client from the dict and closes
  the socket

  Lines 25–32: broadcast_udp
  - Same pattern — builds a list of UDP addresses excluding the sender, sends the raw bytes to
  each via sendto
  - Errors are silently ignored (UDP is fire-and-forget)

  ---
  Lines 35–65: handle_client — runs in its own thread per TCP client

  - 37: Sends the nick prompt to the client
  - 38: Reads the client's response (their chosen nick)
  - 39–41: If empty nick, close and bail
  - 43–44: Registers the client in the shared dict (under lock)
  - 46: Announces the join to everyone
  - 48–55: Main loop — reads data, breaks on disconnect (empty data) or "quit", otherwise
  broadcasts [nick] message to all other clients
  - 57–58: If the client crashes mid-connection, catch the error and fall through to cleanup
  - 59–65 (finally, always runs):
    - 60–61: Removes the client from clients, getting their nick back (or "?" if already
  removed)
    - 62–63: Removes any matching UDP registrations for that nick
    - 64: Closes the TCP socket
    - 65: Announces the departure

  ---
  Lines 68–79: handle_udp — single thread handling all UDP traffic

  - 71: Blocks waiting for a UDP datagram (up to 65535 bytes, max UDP size)
  - 72–76: If the message starts with "REGISTER ", it's a client registering its UDP address —
  saves it in udp_clients and skips broadcasting
  - 77: Otherwise, broadcasts the UDP message to all other registered UDP clients

  ---
  Lines 82–107: main

  - 83–86: Creates a TCP socket, enables SO_REUSEADDR (so you can restart the server without
  waiting for TIME_WAIT), binds to the port, and starts listening for connections
  - 88–90: Creates a UDP socket on the same port, also with SO_REUSEADDR
  - 92: Prints a startup message
  - 94: Spawns the UDP handler as a daemon thread (dies automatically when the main program
  exits)
  - 96: Creates a thread pool with max 20 worker threads
  - 98–100: Accept loop — each new TCP connection is submitted to the pool, which assigns it to
   a worker thread running handle_client
  - 101–103: On Ctrl+C, closes both sockets (which unblocks accept() and recvfrom(), causing
  the threads to exit)
  - 106–107: Standard Python entry point guard

❯ And now the  client

● Lines 1–4: Imports
  - socket — networking
  - struct — packing binary data (needed to build the multicast membership request)
  - sys — for sys.exit()
  - threading — for background receiver threads

  Lines 6–9: Constants
  - HOST / PORT — server address (must match the server)
  - MULTICAST_GROUP — 239.0.0.1, an address in the multicast range (224.0.0.0–239.255.255.255)
  - MULTICAST_PORT — separate port 9051 for multicast traffic

  Lines 11–17: ASCII_ART
  - A raw string (r""") with a cat drawing — simulates "multimedia data" sent via
  UDP/multicast. Raw string so the backslashes aren't treated as escape sequences.

  ---
  Lines 20–28: receive_tcp — background listener for TCP messages
  - 23: Blocks waiting for up to 4096 bytes from the server
  - 24–25: Empty data means server closed the connection — exit the loop
  - 26: Prints the message immediately (flush=True ensures it appears right away, end="" avoids
   double newlines since the server already appends \n)
  - 27–28: Socket error (e.g. server killed) — exit gracefully

  Lines 31–37: receive_udp — background listener for UDP messages
  - Same pattern but uses recvfrom (UDP). The sender address (_) is ignored since we just
  print.

  Lines 40–49: receive_multicast — background listener for multicast
  - 43–44: Receives a multicast datagram and decodes it
  - 45–46: Skips messages from yourself — since multicast goes to everyone in the group
  (including the sender due to IP_MULTICAST_LOOP), this string check filters out your own
  messages
  - 47: Prints everyone else's messages

  ---
  Lines 52–58: TCP connection setup
  - 53: Creates a TCP socket
  - 55: Connects to the server
  - 56–58: If the server isn't running, prints an error and exits

  Lines 60–61: Nick exchange
  - 60: Receives the server's prompt ("Podaj nick: "), displays it via input() which also reads
   the user's response
  - 61: Sends the chosen nick back to the server

  Lines 63–65: UDP setup
  - 63: Creates a UDP socket
  - 64: Binds to any available port (0 = OS picks one)
  - 65: Sends a REGISTER message to the server so it knows this client's UDP address/port

  Lines 67–71: Multicast receive socket
  - 67: Creates a UDP socket with explicit IPPROTO_UDP
  - 68: SO_REUSEADDR so multiple clients on the same machine can all bind to the same multicast
   port
  - 69: Binds to the multicast port on all interfaces
  - 70: Packs the multicast group IP + local interface IP into a binary struct (the format the
  kernel expects for IP_ADD_MEMBERSHIP)
  - 71: Joins the multicast group — tells the OS "I want to receive packets sent to 239.0.0.1"

  Lines 73–76: Multicast send socket
  - 73: Separate socket just for sending multicast
  - 74: IP_MULTICAST_TTL = 2 — packets can traverse up to 2 network hops (1 = local subnet
  only, 2 = can cross one router)
  - 75: IP_MULTICAST_IF — send multicast packets out the loopback interface
  - 76: IP_MULTICAST_LOOP = 1 — loopback enabled, so multicast packets are delivered back to
  sockets on the same machine (needed for localhost testing)

  Lines 78–80: Start receiver threads
  - Three daemon threads for TCP, UDP, and multicast — all run in the background and die
  automatically when main() exits

  ---
  Lines 82–94: Input loop
  - 84: Blocks waiting for user input
  - 85–86: Ignores empty lines
  - 87–88: U — sends the ASCII art via UDP to the server (which broadcasts it to others)
  - 89–90: M — sends the ASCII art directly to the multicast group (bypasses the server
  entirely — all clients in the group receive it)
  - 91–92: quit — exits the loop
  - 93–94: Anything else — sends as a regular TCP message

  Lines 95–101: Cleanup
  - 95–96: Catches Ctrl+C or EOF (e.g. piped input ends) without printing a traceback
  - 97–101: finally ensures all four sockets are closed regardless of how the loop exits

  Lines 104–105: Standard entry point guard.

