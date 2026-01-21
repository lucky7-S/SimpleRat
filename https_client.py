import os
import ssl
import json
import urllib.request
import uuid
from datetime import datetime
import time

SERVER_BASE = "https://localhost:8443"

# Unique client ID (persistent across runs if desired)
CLIENT_ID = str(uuid.uuid4())


def get_command():
    """
    Long-poll server for command.
    """
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    url = f"{SERVER_BASE}/cmd?id={CLIENT_ID}"
    try:
        with urllib.request.urlopen(url, context=context, timeout=65) as resp:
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

    url = f"{SERVER_BASE}/report?id={CLIENT_ID}"
    req = urllib.request.Request(url, data=payload, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, context=context) as resp:
            print("[+] Report sent:", resp.read().decode())
    except Exception as e:
        print("[!] Failed to send report:", e)


def main():
    print(f"[*] Client started with ID {CLIENT_ID}")
    while True:
        cmd = get_command()
        if cmd == "ls":
            print("[*] Received 'ls' command")
            listing = list_local_directory(".")
            send_listing(listing)
        elif cmd:
            print(f"[!] Unknown command: {cmd}")
        time.sleep(1)


if __name__ == "__main__":
    main()
