import ssl
import json
import threading
import queue
import time
import uuid
import re
from collections import defaultdict
from http.server import HTTPServer, BaseHTTPRequestHandler

HOST = "0.0.0.0"
PORT = 8443

# Each client gets a queue for pending commands
CLIENT_QUEUES = {}  # client_id -> queue.Queue()

# Command history: client_id -> [{id, command, timestamp, response}]
COMMAND_HISTORY = defaultdict(list)

# Client metadata: client_id -> {first_seen, last_seen}
CLIENT_METADATA = {}

# SSE subscribers for real-time updates
SSE_CLIENTS = []
SSE_LOCK = threading.Lock()

# Pending commands awaiting responses: command_id -> client_id
PENDING_COMMANDS = {}


def broadcast_sse(event_type, data):
    """Send an event to all SSE subscribers."""
    message = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
    with SSE_LOCK:
        dead_clients = []
        for client_wfile in SSE_CLIENTS:
            try:
                client_wfile.write(message.encode())
                client_wfile.flush()
            except Exception:
                dead_clients.append(client_wfile)
        for dead in dead_clients:
            SSE_CLIENTS.remove(dead)


class ControlHandler(BaseHTTPRequestHandler):
    """
    Handles client long-polling and reports.
    Each client identifies itself with ?id=<client_id>
    """

    def add_cors_headers(self):
        """Add CORS headers for React dev server."""
        self.send_header("Access-Control-Allow-Origin", "http://localhost:5173")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        """Handle CORS preflight requests."""
        self.send_response(200)
        self.add_cors_headers()
        self.end_headers()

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
        """Handle GET requests for various endpoints."""
        path = self.path.split("?")[0]

        if path == "/api/clients":
            self.handle_get_clients()
        elif path.startswith("/api/clients/") and path.endswith("/history"):
            # Extract client_id from /api/clients/<id>/history
            match = re.match(r"/api/clients/([^/]+)/history", path)
            if match:
                self.handle_get_history(match.group(1))
            else:
                self.send_error(400, "Invalid path")
        elif path == "/api/events":
            self.handle_sse()
        elif path == "/cmd" or self.path.startswith("/cmd?"):
            self.handle_client_poll()
        else:
            self.send_error(404)

    def handle_client_poll(self):
        """
        Long-poll endpoint: /cmd?id=<client_id>
        Waits for a command or times out after 60s.
        """
        client_id = self.get_client_id()
        if not client_id:
            self.send_error(400, "Missing client ID")
            return

        # Update client metadata
        now = time.time()
        if client_id not in CLIENT_METADATA:
            CLIENT_METADATA[client_id] = {"first_seen": now, "last_seen": now}
            broadcast_sse("client_connected", {"client_id": client_id})
        else:
            CLIENT_METADATA[client_id]["last_seen"] = now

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

    def handle_get_clients(self):
        """GET /api/clients - List all clients with status."""
        now = time.time()
        clients = []
        for client_id, meta in CLIENT_METADATA.items():
            # Consider client online if seen in last 120 seconds
            is_online = (now - meta["last_seen"]) < 120
            clients.append({
                "id": client_id,
                "first_seen": meta["first_seen"],
                "last_seen": meta["last_seen"],
                "online": is_online
            })

        payload = json.dumps(clients).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.add_cors_headers()
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def handle_get_history(self, client_id):
        """GET /api/clients/<id>/history - Get command history for client."""
        history = COMMAND_HISTORY.get(client_id, [])
        payload = json.dumps(history).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.add_cors_headers()
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def handle_sse(self):
        """GET /api/events - SSE stream for real-time updates."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.add_cors_headers()
        self.end_headers()

        with SSE_LOCK:
            SSE_CLIENTS.append(self.wfile)

        # Keep connection alive
        try:
            while True:
                time.sleep(30)
                self.wfile.write(b": keepalive\n\n")
                self.wfile.flush()
        except Exception:
            pass
        finally:
            with SSE_LOCK:
                if self.wfile in SSE_CLIENTS:
                    SSE_CLIENTS.remove(self.wfile)

    def do_POST(self):
        """Handle POST requests for various endpoints."""
        path = self.path.split("?")[0]

        if path.startswith("/api/clients/") and path.endswith("/command"):
            # Extract client_id from /api/clients/<id>/command
            match = re.match(r"/api/clients/([^/]+)/command", path)
            if match:
                self.handle_send_command(match.group(1))
            else:
                self.send_error(400, "Invalid path")
        elif path == "/report" or self.path.startswith("/report?"):
            self.handle_report()
        else:
            self.send_error(404)

    def handle_send_command(self, client_id):
        """POST /api/clients/<id>/command - Send command to client."""
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return

        command = data.get("command", "").strip()
        if not command:
            self.send_error(400, "Missing command")
            return

        # Create command entry
        cmd_id = str(uuid.uuid4())
        cmd_entry = {
            "id": cmd_id,
            "command": command,
            "timestamp": time.time(),
            "response": None
        }
        COMMAND_HISTORY[client_id].append(cmd_entry)
        PENDING_COMMANDS[cmd_id] = client_id

        # Queue command for client (include cmd_id for tracking)
        q = CLIENT_QUEUES.setdefault(client_id, queue.Queue())
        q.put(json.dumps({"cmd_id": cmd_id, "command": command}))

        print(f"[*] Sent '{command}' to client '{client_id}'")

        # Broadcast command sent event
        broadcast_sse("command_sent", {
            "client_id": client_id,
            "command": cmd_entry
        })

        payload = json.dumps({"id": cmd_id, "status": "queued"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.add_cors_headers()
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def handle_report(self):
        """
        Client sends results here. Body is JSON.
        Expect ?id=<client_id> for tracking.
        """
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

        # Extract command ID if present
        cmd_id = data.get("cmd_id") if isinstance(data, dict) else None

        # Build response text
        response_text = ""
        if isinstance(data, dict):
            if data.get("status") == "ok" and "output" in data:
                response_text = data["output"]
            elif data.get("status") == "error":
                response_text = f"Error: {data.get('message', 'Unknown error')}"
            else:
                response_text = json.dumps(data, indent=2)
        else:
            response_text = str(data)

        print(f"\n[+] Report from client '{client_id}':")
        print(response_text)

        # Store response in history
        if cmd_id:
            # Find and update the command entry
            for entry in COMMAND_HISTORY.get(client_id, []):
                if entry["id"] == cmd_id:
                    entry["response"] = response_text
                    entry["response_time"] = time.time()
                    break
            # Broadcast response event
            broadcast_sse("command_response", {
                "client_id": client_id,
                "cmd_id": cmd_id,
                "response": response_text
            })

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
