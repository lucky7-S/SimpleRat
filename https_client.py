#!/usr/bin/env python3
"""
Simple HTTPS client that establishes TLS communication with a specified IP.
"""

import socket
import ssl


def connect_https(host: str, port: int = 443, path: str = "/") -> str:
    """
    Establish an HTTPS connection to the specified host and fetch a resource.

    Args:
        host: IP address or hostname to connect to
        port: Port number (default 443)
        path: Resource path to request (default "/")

    Returns:
        Response from the server
    """
    # Create a default SSL context for secure connections
    context = ssl.create_default_context()

    # Create a raw TCP socket
    with socket.create_connection((host, port), timeout=10) as sock:
        # Wrap the socket with TLS
        with context.wrap_socket(sock, server_hostname=host) as tls_sock:
            # Build a simple HTTP/1.1 GET request
            request = (
                f"GET {path} HTTP/1.1\r\n"
                f"Host: {host}\r\n"
                f"Connection: close\r\n"
                f"User-Agent: SimpleTLSClient/1.0\r\n"
                f"\r\n"
            )

            # Send the request
            tls_sock.sendall(request.encode("utf-8"))

            # Receive the response
            response = b""
            while True:
                chunk = tls_sock.recv(4096)
                if not chunk:
                    break
                response += chunk

            # Print TLS connection info
            print(f"Connected to: {host}:{port}")
            print(f"TLS version: {tls_sock.version()}")
            print(f"Cipher: {tls_sock.cipher()[0]}")
            print("-" * 50)

            return response.decode("utf-8", errors="replace")


def main():
    # Configure target here
    TARGET_IP = "93.184.216.34"  # example.com's IP
    TARGET_PORT = 443
    TARGET_PATH = "/"

    try:
        response = connect_https(TARGET_IP, TARGET_PORT, TARGET_PATH)
        print("Response received:")
        print(response[:2000])  # Print first 2000 chars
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
