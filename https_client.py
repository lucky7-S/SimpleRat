import os
import ssl
import json
import urllib.request
from datetime import datetime

SERVER_BASE = "https://localhost:8443"


def get_command():
    """
    Long-poll the server for a command.
    Blocks until command is received or server times out.
    """
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_3

    # Testing only: allow self-signed certs
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    try:
        with urllib.request.urlopen(
            f"{SERVER_BASE}/cmd",
            context=context,
            timeout=35
        ) as response:
            if response.status == 200:
                return response.read().decode().strip()
    except Exception:
        pass

    return None


def list_local_directory(path="."):
    """
    Perform a local directory listing.
    """
    entries = []

    with os.scandir(path) as it:
        for entry in it:
            stat = entry.stat()
            entries.append({
                "name": entry.name,
                "is_dir": entry.is_dir(),
                "size": stat.st_size,
                "mtime": datetime.fromtimestamp(
                    stat.st_mtime
                ).strftime("%Y-%m-%d %H:%M:%S"),
            })

    return entries


def send_listing(listing):
    """
    Send directory listing back to server.
    """
    payload = json.dumps(listing).encode()

    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    request = urllib.request.Request(
        f"{SERVER_BASE}/report",
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json"},
    )

    with urllib.request.urlopen(request, context=context) as response:
        print("[+] Server response:", response.read().decode())


def main():
    """
    Main agent loop.
    Client only acts when server sends a command.
    """
    print("[*] Client started (long polling enabled)")

    while True:
        command = get_command()

        if command == "ls":
            print("[*] Received 'ls' command")
            listing = list_local_directory(".")
            send_listing(listing)

        elif command:
            print(f"[!] Unknown command: {command}")


if __name__ == "__main__":
    main()
