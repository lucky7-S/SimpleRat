import os
import ssl
import json
import urllib.request
from datetime import datetime

SERVER_BASE = "https://localhost:8443"


def get_command():
    """
    Long-poll the server for a command.
    """
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    # Allow self-signed certs for testing
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    try:
        with urllib.request.urlopen(
            f"{SERVER_BASE}/cmd", context=context, timeout=65
        ) as resp:
            if resp.status == 200:
                return resp.read().decode().strip()
    except Exception:
        pass
    return None


def list_local_directory(path="."):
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
    payload = json.dumps(listing).encode()

    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    req = urllib.request.Request(
        f"{SERVER_BASE}/report",
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json"},
    )

    with urllib.request.urlopen(req, context=context) as resp:
        print("[+] Report sent:", resp.read().decode())


def main():
    print("[*] Client started (waiting for commands)")
    while True:
        cmd = get_command()
        if cmd == "ls":
            print("[*] Received 'ls' command")
            listing = list_local_directory(".")
            send_listing(listing)
        elif cmd:
            print(f"[!] Unknown command: {cmd}")


if __name__ == "__main__":
    main()
