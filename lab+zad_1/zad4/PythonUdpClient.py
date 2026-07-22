import socket

serverIP = "127.0.0.1"
serverPort = 9008
msg = "Ping Python"

print('PYTHON UDP CLIENT')
client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
client.sendto(msg.encode('utf-8'), (serverIP, serverPort))

buff, address = client.recvfrom(1024)
print("received msg: " + buff.decode('utf-8'))
