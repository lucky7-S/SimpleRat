import os
import ssl
import json
import urllib.request
import uuid
from datetime import datetime
import time

# =============================================================================
# Configuration
# =============================================================================

CONFIG = {
    "server_base": "https://localhost:8443",
    "poll_timeout": 65,
    "loop_delay": 1,
    "tls_min_version": ssl.TLSVersion.TLSv1_3,
    "verify_cert": False,
}

CLIENT_ID = str(uuid.uuid4())

# =============================================================================
# SSL / HTTP Utilities
# =============================================================================


def create_ssl_context():
    """Create a configured SSL context for server communication."""
    context = ssl.create_default_context()
    context.minimum_version = CONFIG["tls_min_version"]
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE if not CONFIG["verify_cert"] else ssl.CERT_REQUIRED
    return context


def http_get(endpoint, timeout=None):
    """Perform an HTTPS GET request to the server."""
    url = f"{CONFIG['server_base']}{endpoint}"
    timeout = timeout or CONFIG["poll_timeout"]
    try:
        with urllib.request.urlopen(url, context=create_ssl_context(), timeout=timeout) as resp:
            if resp.status == 200:
                return resp.read().decode().strip()
    except Exception:
        pass
    return None


def http_post(endpoint, data):
    """Perform an HTTPS POST request to the server with JSON payload."""
    url = f"{CONFIG['server_base']}{endpoint}"
    payload = json.dumps(data).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, context=create_ssl_context()) as resp:
            return resp.status == 200, resp.read().decode()
    except Exception as e:
        return False, str(e)


# =============================================================================
# Command Handlers
# =============================================================================


def format_permissions(mode):
    """Convert file mode to Unix-style permission string (rwxrwxrwx)."""
    import stat
    perms = ""
    for who in ("USR", "GRP", "OTH"):
        for what in ("R", "W", "X"):
            flag = getattr(stat, f"S_I{what}{who}")
            perms += what.lower() if mode & flag else "-"
    return perms


def format_entry(entry, prefix=""):
    """Format a single directory entry for display."""
    st = entry.stat()
    entry_type = "d" if entry.is_dir() else "-"
    perms = format_permissions(st.st_mode)
    size = st.st_size
    mtime = datetime.fromtimestamp(st.st_mtime).strftime("%b %d %H:%M")
    name = prefix + entry.name + ("/" if entry.is_dir() else "")
    return f"{entry_type}{perms} {size:>10}  {mtime}  {name}"


def list_directory(path, recursive=False, prefix=""):
    """List directory contents, optionally recursively."""
    lines = []
    with os.scandir(path) as it:
        entries = sorted(it, key=lambda e: (not e.is_dir(), e.name.lower()))
        for entry in entries:
            lines.append(format_entry(entry, prefix))
            if recursive and entry.is_dir():
                try:
                    subdir_path = os.path.join(path, entry.name)
                    subprefix = prefix + entry.name + "/"
                    lines.extend(list_directory(subdir_path, recursive=True, prefix=subprefix))
                except PermissionError:
                    lines.append(f"  (permission denied: {prefix}{entry.name}/)")
    return lines


def cmd_ls(args):
    """List contents of a directory. Use -r for recursive listing."""
    recursive = False
    path = "."

    if args:
        parts = args.split()
        for part in parts:
            if part in ("-r", "-R"):
                recursive = True
            else:
                path = part

    try:
        lines = list_directory(path, recursive=recursive)
        output = "\n".join(lines) if lines else "(empty directory)"
        return {"status": "ok", "output": output}
    except Exception as e:
        return {"status": "error", "message": str(e)}


# Register commands here - maps command name to handler function
COMMANDS = {
    "ls": cmd_ls,
}

# =============================================================================
# Client Core
# =============================================================================


class RATClient:
    def __init__(self, client_id):
        self.client_id = client_id

    def poll_command(self):
        """Long-poll the server for a command."""
        return http_get(f"/cmd?id={self.client_id}")

    def send_response(self, data):
        """Send command response back to the server."""
        success, msg = http_post(f"/report?id={self.client_id}", data)
        if success:
            print(f"[+] Response sent: {msg}")
        else:
            print(f"[!] Failed to send response: {msg}")

    def handle_command(self, raw_cmd):
        """Parse and execute a command."""
        if not raw_cmd:
            return

        # Try to parse as JSON (new format with cmd_id)
        cmd_id = None
        try:
            parsed = json.loads(raw_cmd)
            if isinstance(parsed, dict) and "command" in parsed:
                cmd_id = parsed.get("cmd_id")
                raw_cmd = parsed["command"]
        except json.JSONDecodeError:
            pass  # Legacy plain-text command

        parts = raw_cmd.split(maxsplit=1)
        cmd_name = parts[0]
        cmd_args = parts[1] if len(parts) > 1 else ""

        if cmd_name in COMMANDS:
            print(f"[*] Executing: {cmd_name}")
            result = COMMANDS[cmd_name](cmd_args)
            if cmd_id:
                result["cmd_id"] = cmd_id
            self.send_response(result)
        else:
            print(f"[!] Unknown command: {cmd_name}")
            response = {"status": "error", "message": f"Unknown command: {cmd_name}"}
            if cmd_id:
                response["cmd_id"] = cmd_id
            self.send_response(response)

    def run(self):
        """Main client loop."""
        print(f"[*] Client started with ID {self.client_id}")
        while True:
            cmd = self.poll_command()
            self.handle_command(cmd)
            time.sleep(CONFIG["loop_delay"])


# =============================================================================
# Entry Point
# =============================================================================


def main():
    client = RATClient(CLIENT_ID)
    client.run()


if __name__ == "__main__":
    main()
