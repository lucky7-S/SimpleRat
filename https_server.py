import ssl
import json
import threading
import queue
from http.server import HTTPServer, BaseHTTPRequestHandler

HOST = "0.0.0.0"
PORT = 8443

# Each client gets a queue for pending commands
CLIENT_QUEUES = {}  # client_id -> queue.Queue()


class ControlHandler(BaseHTTPRequestHandler):
    """
    Handles client long-polling and reports.
    Each client identifies itself with ?id=<client_id>
    """

    def get_client_id(self):
        # Extract client ID from query parameter ?id=...
        if "?" not in self.path:
            return None
        parts = self.path.split("?", 1)[1]
        for kv in parts.split("&"):
            if kv.startswith("id="):
                return kv.split("=", 1)[1]
        return None

    def do_GET(self):
        """
        Long-poll endpoint: /cmd?id=<client_id>
        Waits for a command or times out after 60s.
        """
        if not self.path.startswith("/cmd"):
            self.send_error(404)
            return

        client_id = self.get_client_id()
        if not client_id:
            self.send_error(400, "Missing client ID")
            return

        # Ensure client queue exists
        q = CLIENT_QUEUES.setdefault(client_id, queue.Queue())

        try:
            command = q.get(timeout=60)  # wait for a command
            payload = command.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except queue.Empty:
            self.send_response(204)  # no content
            self.end_headers()

    def do_POST(self):
        """
        Client sends results here. Body is JSON.
        Expect ?id=<client_id> for tracking.
        """
        if not self.path.startswith("/report"):
            self.send_error(404)
            return

        client_id = self.get_client_id()
        if not client_id:
            self.send_error(400, "Missing client ID")
            return

        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return

        print(f"\n[+] Report from client '{client_id}':")
        if isinstance(data, list):
            for entry in data:
                kind = "d" if entry["is_dir"] else "-"
                print(f"{kind} {entry['size']:>8} {entry['mtime']} {entry['name']}")
        else:
            print(data)

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, *_):
        pass


def run_server():
    httpd = HTTPServer((HOST, PORT), ControlHandler)

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.load_cert_chain("server.crt", "server.key")

    httpd.socket = context.wrap_socket(httpd.socket, server_side=True)

    print(f"[+] Multi-client server running on https://{HOST}:{PORT}")
    httpd.serve_forever()


def command_input_loop():
    """
    Accepts commands from operator.
    Format:
        all ls         -> sends 'ls' to all clients
        client_id ls   -> sends 'ls' to a specific client
    """
    print("[*] Enter commands: 'all ls' or '<client_id> ls'")
    while True:
        line = input("> ").strip()
        if not line:
            continue
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            print("[!] Invalid input")
            continue
        target, cmd = parts
        if target == "all":
            for q in CLIENT_QUEUES.values():
                q.put(cmd)
            print(f"[*] Sent '{cmd}' to all clients")
        else:
            q = CLIENT_QUEUES.setdefault(target, queue.Queue())
            q.put(cmd)
            print(f"[*] Sent '{cmd}' to client '{target}'")


if __name__ == "__main__":
    threading.Thread(target=run_server, daemon=True).start()
    command_input_loop()
