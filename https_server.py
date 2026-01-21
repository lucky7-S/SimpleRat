import ssl
import json
import time
from http.server import HTTPServer, BaseHTTPRequestHandler

HOST = "0.0.0.0"
PORT = 8443

# Current command for all clients (simple demo)
CURRENT_COMMAND = "ls"


class ControlHandler(BaseHTTPRequestHandler):
    """
    Handles long-polling command requests and result reporting.
    """

    def do_GET(self):
        """
        Long-poll endpoint.
        Client blocks here until a command is available or timeout occurs.
        """
        if self.path != "/cmd":
            self.send_error(404)
            return

        # Long polling loop (max ~30 seconds)
        for _ in range(30):
            if CURRENT_COMMAND:
                payload = CURRENT_COMMAND.encode()

                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            # No command yet → sleep and retry
            time.sleep(1)

        # Timeout reached, no command available
        self.send_response(204)  # No Content
        self.end_headers()

    def do_POST(self):
        """
        Client sends command results here.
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

        print("\n[+] Directory listing received:")
        for entry in listing:
            kind = "d" if entry["is_dir"] else "-"
            print(
                f"{kind} {entry['size']:>8} "
                f"{entry['mtime']} {entry['name']}"
            )

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, *_):
        # Disable default HTTP logging
        pass


def run():
    """
    Start HTTPS server with TLS 1.3 enforced.
    """
    httpd = HTTPServer((HOST, PORT), ControlHandler)

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.load_cert_chain("server.crt", "server.key")

    httpd.socket = context.wrap_socket(
        httpd.socket,
        server_side=True
    )

    print(f"[+] Server listening on https://{HOST}:{PORT}")
    httpd.serve_forever()


if __name__ == "__main__":
    run()
