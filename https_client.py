#!/usr/bin/env python3
"""
Simple HTTPS client that establishes TLS communication with a specified IP.
"""

import socket
import ssl


def send_message(tls_sock, host: str, message: str, path: str = "/") -> str:
    """Send a single message and read the response."""
    request = (
        f"POST {path} HTTP/1.1\r\n"
        f"Host: {host}\r\n"
        f"Content-Type: text/plain\r\n"
        f"Content-Length: {len(message)}\r\n"
        f"Connection: keep-alive\r\n"
        f"\r\n"
        f"{message}"
    )
    tls_sock.sendall(request.encode("utf-8"))

    # Read response headers to get Content-Length
    response = b""
    while b"\r\n\r\n" not in response:
        chunk = tls_sock.recv(1)
        if not chunk:
            break
        response += chunk

    headers, _, body = response.partition(b"\r\n\r\n")
    content_length = 0
    for line in headers.decode().split("\r\n"):
        if line.lower().startswith("content-length:"):
            content_length = int(line.split(":", 1)[1].strip())
            break

    # Read remaining body
    while len(body) < content_length:
        chunk = tls_sock.recv(content_length - len(body))
        if not chunk:
            break
        body += chunk

    return body.decode("utf-8", errors="replace")


def connect_https(host: str, port: int = 443, path: str = "/"):
    """
    Establish a persistent HTTPS connection.

    Args:
        host: IP address or hostname to connect to
        port: Port number (default 443)
        path: Resource path to request (default "/")
    """
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    with socket.create_connection((host, port), timeout=30) as sock:
        with context.wrap_socket(sock, server_hostname=host) as tls_sock:
            print(f"TLS handshake complete with {host}:{port}")
            print(f"TLS version: {tls_sock.version()}")
            print(f"Cipher: {tls_sock.cipher()[0]}")
            print("-" * 50)

            # Send initial ESTABLISHED message
            response = send_message(tls_sock, host, "ESTABLISHED", path)
            print(f"Server: {response}")

            # Keep connection open for ongoing communication
            while True:
                try:
                    msg = input("You: ")
                    if msg.lower() == "quit":
                        print("Closing connection.")
                        break
                    response = send_message(tls_sock, host, msg, path)
                    print(f"Server: {response}")
                except KeyboardInterrupt:
                    print("\nClosing connection.")
                    break


def main():
    TARGET_IP = "127.0.0.1"
    TARGET_PORT = 443
    TARGET_PATH = "/"

    try:
        connect_https(TARGET_IP, TARGET_PORT, TARGET_PATH)
    except ssl.SSLError as e:
        print(f"TLS error: {e}")
    except socket.timeout:
        print("Connection timed out")
    except ConnectionRefusedError:
        print("Connection refused")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()
