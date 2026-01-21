import ssl
import json
import threading
import queue
from http.server import HTTPServer, BaseHTTPRequestHandler

HOST = "0.0.0.0"
PORT = 8443

# Thread-safe command queue
COMMAND_QUEUE = queue.Queue()


class ControlHandler(BaseHTTPRequestHandler):
    """
    Handles long-polling clients and reports.
    """

    def do_GET(self):
        """
        Client long-polls this endpoint.
        Wait until a command is available in COMMAND_QUEUE.
        """
        if self.path != "/cmd":
            self.send_error(404)
            return

        # Wait for a command (blocking)
        try:
            # Wait max 60 seconds
            command = COMMAND_QUEUE.get(timeout=60)
            payload = command.encode()

            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except queue.Empty:
            # Timeout → no command
            self.send_response(204)  # No Content
            self.end_headers()

    def do_POST(self):
        """
        Client reports command results here.
        """
        if self.path != "/report":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)

        try:
            listing = json.loads(raw)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return

        print("\n[+] Directory listing received from client:")
        for entry in listing:
            kind = "d" if entry["is_dir"] else "-"
            print(f"{kind} {entry['size']:>8} {entry['mtime']} {entry['name']}")

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, *_):
        # Disable default HTTP logging
        pass


def run_server():
    """
    Starts HTTPS server with TLS 1.3.
    """
    httpd = HTTPServer((HOST, PORT), ControlHandler)

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.load_cert_chain("server.crt", "server.key")

    httpd.socket = context.wrap_socket(httpd.socket, server_side=True)

    print(f"[+] Server listening on https://{HOST}:{PORT}")
    httpd.serve_forever()


def command_input_loop():
    """
    Reads commands from server operator input.
    Pushes them to the COMMAND_QUEUE.
    """
    print("[*] Enter commands for clients (e.g., 'ls')")
    while True:
        cmd = input("> ").strip()
        if cmd:
            COMMAND_QUEUE.put(cmd)


if __name__ == "__main__":
    # Start server in a background thread
    threading.Thread(target=run_server, daemon=True).start()

    # Run interactive command prompt in main thread
    command_input_loop()
