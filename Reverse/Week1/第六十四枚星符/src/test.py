#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import socket
import base64
import random
import sys
import argparse

STD_TABLE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
FLAG = "SYC{Hello_WOrl_no_CYKA!!}"
MAX_QUERIES = 3
LIMIT_MESSAGE = "The starry sky will not answer you endlessly."

def custom_b64encode(data: bytes, table: str) -> str:
    result = []
    for i in range(0, len(data), 3):
        chunk = data[i:i+3]
        b1, b2, b3 = chunk[0], chunk[1] if len(chunk) > 1 else 0, chunk[2] if len(chunk) > 2 else 0
        val24 = (b1 << 16) | (b2 << 8) | b3

        idx1 = (val24 >> 18) & 0x3F
        idx2 = (val24 >> 12) & 0x3F
        idx3 = (val24 >> 6) & 0x3F
        idx4 = val24 & 0x3F

        result.append(table[idx1])
        result.append(table[idx2])
        if len(chunk) >= 2:
            result.append(table[idx3])
        else:
            result.append('=')
        if len(chunk) >= 3:
            result.append(table[idx4])
        else:
            result.append('=')
    return ''.join(result)

def recvline(sock, max_len=4096):
    data = b''
    while True:
        chunk = sock.recv(1)
        if not chunk:
            break
        data += chunk
        if chunk == b'\n':
            break
        if len(data) > max_len:
            break
    return data

def handle_client(conn, addr):
    print(f"New connection from {addr}")
    shuffled = list(STD_TABLE)
    random.shuffle(shuffled)
    custom_table = ''.join(shuffled)
    encoded_flag = custom_b64encode(FLAG.encode('utf-8'), custom_table)

    welcome = f"flag: {encoded_flag}\n"
    conn.sendall(welcome.encode('utf-8'))
    conn.sendall(b"Send text to encode (empty line to quit):\n")

    try:
        queries = 0
        while queries < MAX_QUERIES:
            line = recvline(conn)
            if not line:
                break
            text = line.rstrip(b'\n').decode('utf-8', errors='replace')
            if text == "":
                break

            encoded = custom_b64encode(text.encode('utf-8'), custom_table)
            response = encoded + '\n'
            conn.sendall(response.encode('utf-8'))
            queries += 1

        if queries >= MAX_QUERIES:
            conn.sendall((LIMIT_MESSAGE + '\n').encode('utf-8'))

    except Exception as e:
        print(f"Error handling {addr}: {e}")
    finally:
        conn.close()
        print(f"Connection from {addr} closed")

def main():
    parser = argparse.ArgumentParser(description="Custom Base64 encoding server (randomized table)")
    parser.add_argument('--port', type=int, default=12345,
                        help='Port to listen on (default: 12345)')
    parser.add_argument('--host', default='0.0.0.0',
                        help='Bind address (default: 0.0.0.0)')
    args = parser.parse_args()

    HOST, PORT = args.host, args.port

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(5)
    print(f"Server listening on {HOST}:{PORT}")

    try:
        while True:
            conn, addr = server.accept()
            handle_client(conn, addr)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.close()

if __name__ == '__main__':
    main()
