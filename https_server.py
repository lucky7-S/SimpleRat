#!/usr/bin/env python3
"""
Simple HTTPS server that accepts TLS connections and handles POST requests.
"""

from __future__ import annotations
import socket
import ssl


def read_http_request(tls_sock) -> tuple[str, str]:
    """Read a single HTTP request and return (request_line, body)."""
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = tls_sock.recv(1)
        if not chunk:
            return None, None
        data += chunk

    headers, _, body = data.partition(b"\r\n\r\n")
    headers_str = headers.decode("utf-8", errors="replace")
    lines = headers_str.split("\r\n")
    request_line = lines[0] if lines else ""

    # Get Content-Length
    content_length = 0
    for line in lines:
        if line.lower().startswith("content-length:"):
            content_length = int(line.split(":", 1)[1].strip())
            break

    # Read body
    while len(body) < content_length:
        chunk = tls_sock.recv(content_length - len(body))
        if not chunk:
            break
        body += chunk

    return request_line, body.decode("utf-8", errors="replace")


def send_response(tls_sock, body: str, keep_alive: bool = True):
    """Send an HTTP response."""
    connection = "keep-alive" if keep_alive else "close"
    response = (
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: text/plain\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Connection: {connection}\r\n"
        "\r\n"
        f"{body}"
    )
    tls_sock.sendall(response.encode("utf-8"))


def handle_client(tls_sock, addr):
    """Handle a persistent client connection."""
    print(f"TLS handshake complete")
    print(f"TLS version: {tls_sock.version()}")
    print(f"Cipher: {tls_sock.cipher()[0]}")
    print("-" * 50)

    while True:
        try:
            request_line, body = read_http_request(tls_sock)
            if request_line is None:
                print(f"Client {addr[0]} disconnected")
                break

            print(f"[{addr[0]}] {body}")

            # Interactive response from server operator
            reply = input("Reply: ")
            send_response(tls_sock, reply)

        except Exception as e:
            print(f"Connection error: {e}")
            break


def create_server(host: str = "0.0.0.0", port: int = 443, certfile: str = "server.crt", keyfile: str = "server.key"):
    """
    Create and run an HTTPS server with persistent connections.

    Args:
        host: Address to bind to (default all interfaces)
        port: Port to listen on (default 443)
        certfile: Path to SSL certificate
        keyfile: Path to SSL private key
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile, keyfile)

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        sock.listen(5)
        print(f"HTTPS server listening on {host}:{port}")

        while True:
            client_sock, addr = sock.accept()
            print(f"\nConnection from {addr[0]}:{addr[1]}")

            try:
                with context.wrap_socket(client_sock, server_side=True) as tls_sock:
                    handle_client(tls_sock, addr)

            except ssl.SSLError as e:
                print(f"TLS error: {e}")
            except Exception as e:
                print(f"Error: {e}")


def main():
    HOST = "0.0.0.0"
    PORT = 443

    print("Note: You need server.crt and server.key files.")
    print("Generate self-signed cert with:")
    print("  openssl req -x509 -newkey rsa:4096 -keyout server.key -out server.crt -days 365 -nodes -subj '/CN=localhost'\n")

    try:
        create_server(HOST, PORT)
    except FileNotFoundError:
        print("Error: Certificate files not found. Generate them first.")
    except PermissionError:
        print(f"Error: Permission denied for port {PORT}. Try running as admin or use port > 1024.")
    except KeyboardInterrupt:
        print("\nServer stopped.")


if __name__ == "__main__":
    main()
