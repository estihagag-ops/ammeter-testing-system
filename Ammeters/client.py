from socket import socket, AF_INET, SOCK_STREAM


def request_current_from_ammeter(port: int, command: bytes):
    with socket(AF_INET, SOCK_STREAM) as s:
        s.connect(('localhost', port))
        s.sendall(command)
        data = s.recv(1024)
        if data:
            value = float(data.decode('utf-8'))
            print(f"Received current measurement from port {port}: {data.decode('utf-8')} A")
            return value
        else:
            print("No data received.")
            return None
        

