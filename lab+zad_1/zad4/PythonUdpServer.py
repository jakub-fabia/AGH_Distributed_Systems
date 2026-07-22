import socket

serverIP = "127.0.0.1"
serverPort = 9008

print('PYTHON UDP SERVER')
server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
server.bind((serverIP, serverPort))

while True:
    buff, address = server.recvfrom(1024)
    msg = buff.decode('utf-8')
    print("received msg: " + msg)

    if "Java" in msg:
        response = "Pong Java"
    elif "Python" in msg:
        response = "Pong Python"
    else:
        response = "Pong Unknown"

    server.sendto(response.encode('utf-8'), address)
    print("sent response: " + response)
