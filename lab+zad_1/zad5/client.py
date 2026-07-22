import socket
import struct
import sys
import threading

HOST = "127.0.0.1"
PORT = 9050
MULTICAST_GROUP = "239.0.0.1"
MULTICAST_PORT = 9051

ASCII_ART = r"""
  /\_/\
 ( o.o )
  > ^ <
 /|   |\
(_|   |_)
"""


def receive_tcp(sock):
    while True:
        try:
            data = sock.recv(4096)
            if not data:
                break
            print(data.decode(), end="", flush=True)
        except OSError:
            break


def receive_udp(sock):
    while True:
        try:
            data, _ = sock.recvfrom(65535)
            print(data.decode(), end="", flush=True)
        except OSError:
            break


def receive_multicast(sock, my_nick):
    while True:
        try:
            data, _ = sock.recvfrom(65535)
            msg = data.decode()
            if msg.startswith(f"[{my_nick} "):
                continue
            print(msg, end="", flush=True)
        except OSError:
            break


def main():
    tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        tcp_sock.connect((HOST, PORT))
    except ConnectionRefusedError:
        print("Nie mozna polaczyc z serwerem.")
        sys.exit(1)

    nick = input(tcp_sock.recv(1024).decode())
    tcp_sock.sendall(nick.encode())

    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_sock.bind(("", 0))
    udp_sock.sendto(f"REGISTER {nick}".encode(), (HOST, PORT))

    mcast_recv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    mcast_recv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    mcast_recv.bind(("", MULTICAST_PORT))
    mreq = struct.pack("4s4s", socket.inet_aton(MULTICAST_GROUP), socket.inet_aton("127.0.0.1"))
    mcast_recv.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)

    mcast_send = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    mcast_send.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    mcast_send.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton("127.0.0.1"))
    mcast_send.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)

    threading.Thread(target=receive_tcp, args=(tcp_sock,), daemon=True).start()
    threading.Thread(target=receive_udp, args=(udp_sock,), daemon=True).start()
    threading.Thread(target=receive_multicast, args=(mcast_recv, nick), daemon=True).start()

    try:
        while True:
            msg = input()
            if not msg:
                continue
            if msg.upper() == "U":
                udp_sock.sendto(f"[{nick} (UDP)]\n{ASCII_ART}\n".encode(), (HOST, PORT))
            elif msg.upper() == "M":
                mcast_send.sendto(f"[{nick} (MULTICAST)]\n{ASCII_ART}\n".encode(), (MULTICAST_GROUP, MULTICAST_PORT))
            elif msg.lower() == "quit":
                break
            else:
                tcp_sock.sendall(msg.encode())
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        tcp_sock.close()
        udp_sock.close()
        mcast_recv.close()
        mcast_send.close()


if __name__ == "__main__":
    main()
