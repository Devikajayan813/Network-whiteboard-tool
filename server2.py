import socket
import threading
import pickle
import struct

clients = {}  # conn: username

def send_msg(conn, data_bytes):
    # Prefix data with 4-byte length (network byte order)
    length = struct.pack('!I', len(data_bytes))
    conn.sendall(length + data_bytes)

def recv_msg(conn):
    # Read message length first (4 bytes)
    raw_len = recvall(conn, 4)
    if not raw_len:
        return None
    msg_len = struct.unpack('!I', raw_len)[0]
    # Read the actual message data
    return recvall(conn, msg_len)

def recvall(conn, n):
    # Helper to recv n bytes or return None if EOF
    data = b''
    while len(data) < n:
        packet = conn.recv(n - len(data))
        if not packet:
            return None
        data += packet
    return data

def broadcast(data_bytes, sender_conn=None):
    to_remove = []
    for client in clients:
        if client != sender_conn:
            try:
                send_msg(client, data_bytes)
            except Exception as e:
                print(f"[ERROR] Broadcast send to client: {e}")
                to_remove.append(client)
    for r in to_remove:
        clients.pop(r, None)
        r.close()

def handle_client(conn):
    try:
        # Receive username
        username_data = recv_msg(conn)
        if not username_data:
            return
        username = pickle.loads(username_data)
        clients[conn] = username
        print(f"[NEW USER] {username} connected.")

        join_msg = pickle.dumps(("chat", "Server", f"{username} joined the chat"))
        broadcast(join_msg, conn)

        while True:
            data = recv_msg(conn)
            if not data:
                break
            broadcast(data, conn)
    except Exception as e:
        print(f"[ERROR] {e}")
    finally:
        username = clients.get(conn, "Unknown")
        clients.pop(conn, None)
        conn.close()
        print(f"[DISCONNECT] {username} disconnected.")
        leave_msg = pickle.dumps(("chat", "Server", f"{username} left the chat"))
        broadcast(leave_msg)

def start_server(host='127.0.0.1', port=5000):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((host, port))
    server.listen()
    print(f"[SERVER] Running on {host}:{port}")

    while True:
        conn, addr = server.accept()
        threading.Thread(target=handle_client, args=(conn,), daemon=True).start()

if __name__ == "__main__":
    start_server()