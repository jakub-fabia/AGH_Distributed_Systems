import socket
import threading
from concurrent.futures import ThreadPoolExecutor

HOST = "127.0.0.1"
PORT = 9050

clients: dict[socket.socket, str] = {}
udp_clients: dict[tuple[str, int], str] = {}
clients_lock = threading.Lock()


def broadcast_tcp(message: str, sender: socket.socket | None = None):
    with clients_lock:
        targets = [c for c in clients if c is not sender]
    for client in targets:
        try:
            client.sendall(message.encode())
        except OSError:
            with clients_lock:
                clients.pop(client, None)
            client.close()


def broadcast_udp(udp_sock, message, sender_addr):
    with clients_lock:
        targets = [a for a in udp_clients if a != sender_addr]
    for addr in targets:
        try:
            udp_sock.sendto(message, addr)
        except OSError:
            pass


def handle_client(conn):
    try:
        conn.sendall(b"Podaj nick: ")
        nick = conn.recv(1024).decode().strip()
        if not nick:
            conn.close()
            return

        with clients_lock:
            clients[conn] = nick

        broadcast_tcp(f"[{nick} dolaczyl do czatu]\n")

        while True:
            data = conn.recv(4096)
            if not data:
                break
            text = data.decode().strip()
            if text.lower() == "quit":
                break
            broadcast_tcp(f"[{nick}] {text}\n", sender=conn)

    except (ConnectionResetError, BrokenPipeError):
        pass
    finally:
        with clients_lock:
            nick = clients.pop(conn, "?")
            for a in [a for a, n in udp_clients.items() if n == nick]:
                del udp_clients[a]
        conn.close()
        broadcast_tcp(f"[{nick} opuscil czat]\n")


def handle_udp(udp_sock):
    while True:
        try:
            data, addr = udp_sock.recvfrom(65535)
            message = data.decode()
            if message.startswith("REGISTER "):
                with clients_lock:
                    udp_clients[addr] = message[len("REGISTER "):]
                continue
            broadcast_udp(udp_sock, data, addr)
        except OSError:
            break


def main():
    tcp_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    tcp_server.bind((HOST, PORT))
    tcp_server.listen()

    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    udp_sock.bind((HOST, PORT))

    print(f"Serwer nasluchuje na {HOST}:{PORT} (TCP + UDP)")

    threading.Thread(target=handle_udp, args=(udp_sock,), daemon=True).start()

    with ThreadPoolExecutor(max_workers=20) as pool:
        try:
            while True:
                conn, _ = tcp_server.accept()
                pool.submit(handle_client, conn)
        except KeyboardInterrupt:
            tcp_server.close()
            udp_sock.close()


if __name__ == "__main__":
    main()
