#!/usr/bin/env python3
"""
RMIHARG — PS4 11.00-14.04 self-host server.

Usage:
    python3 serve.py [port]

Default port: 9090
Serves the jailbreak site on all interfaces (0.0.0.0) so the PS4
browser can reach it over LAN. Point the PS4 browser to:

    http://<your-pc-ip>:9090/

Crash logs from logger.js are saved to logs/ and printed to console.
"""
import http.server
import sys
import os
import socket
import json
import re
from datetime import datetime

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 9090

# Serve from the script's own directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.makedirs("logs", exist_ok=True)

class PS4Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        '': 'application/octet-stream',
        '.html': 'text/html; charset=utf-8',
        '.js': 'application/javascript; charset=utf-8',
        '.css': 'text/css; charset=utf-8',
        '.json': 'application/json',
        '.bin': 'application/octet-stream',
        '.png': 'image/png',
        '.appcache': 'text/cache-manifest',
        '.txt': 'text/plain; charset=utf-8',
    }

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-cache')
        # SharedArrayBuffer needs a cross-origin isolated page. Only the pool
        # probe pages ask for it, so nothing else changes.
        if 'ssv_pool_' in self.path:
            self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
            self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_POST(self):
        if self.path == '/t':
            try:
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length).decode('latin1', 'replace')
                with open(os.path.join("logs", "t.log"), "a", encoding="utf-8") as f:
                    f.write(body + "\n")
                print("T " + body)
            except Exception as e:
                print("T-ERROR", e)
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(b'ok')
            return
        if self.path == '/api/log':
            self._handle_log()
        else:
            self.send_error(404)

    def do_GET(self):
        if self.path == '/api/logs':
            self._list_logs()
        elif self.path.startswith('/api/logs/'):
            self._read_log()
        else:
            super().do_GET()

    def _handle_log(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length)
            data = json.loads(body)

            # add server-side metadata
            data['client_ip'] = self.client_address[0]
            data['received'] = datetime.utcnow().isoformat() + 'Z'

            # save to logs/ with timestamp filename
            ts = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            fw = data.get('fw', 'unknown').replace('.', '')
            page = data.get('page', 'unknown').replace('.html', '')
            filename = f"crash_{ts}_{fw}_{page}.json"
            filepath = os.path.join("logs", filename)

            with open(filepath, 'w') as f:
                json.dump(data, f, indent=2)

            # print to console
            print(f"\n{'='*50}")
            print(f"  CRASH LOG RECEIVED — {filename}")
            print(f"  FW: {data.get('fw')}  Page: {data.get('page')}")
            print(f"  Status: {data.get('act')}")
            print(f"  State: {data.get('state')}")
            print(f"  Client: {data['client_ip']}")
            if data.get('log'):
                print(f"  Log lines: {len(data['log'])}")
                # print last 5 lines
                for line in data['log'][-5:]:
                    print(f"    {line}")
            print(f"  Saved: {filepath}")
            print(f"{'='*50}\n")

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "file": filename}).encode())

        except Exception as e:
            print(f"  LOG ERROR: {e}")
            self.send_response(400)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())

    def _list_logs(self):
        files = sorted(os.listdir("logs"), reverse=True)
        logs = []
        for f in files:
            if f.endswith('.json'):
                try:
                    with open(os.path.join("logs", f)) as fh:
                        d = json.load(fh)
                        logs.append({
                            "file": f,
                            "fw": d.get("fw"),
                            "page": d.get("page"),
                            "act": d.get("act"),
                            "time": d.get("time"),
                            "client": d.get("client_ip")
                        })
                except:
                    logs.append({"file": f})
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(logs, indent=2).encode())

    def _read_log(self):
        name = self.path.split('/')[-1]
        path = os.path.join("logs", name)
        if os.path.isfile(path) and name.endswith('.json'):
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            with open(path, 'rb') as f:
                self.wfile.write(f.read())
        else:
            self.send_error(404)

    def log_message(self, fmt, *args):
        # A request that does not parse (for example a TLS handshake sent to
        # this plain-HTTP port) leaves self.headers unset. Do not crash then.
        ua = ''
        try:
            headers = getattr(self, 'headers', None)
            if headers is not None:
                ua = headers.get('User-Agent', '') or ''
        except Exception:
            ua = ''
        fw = ''
        if 'PlayStation 4' in ua:
            m = re.search(r'PlayStation\s+4[/ ](\d+\.\d+)', ua)
            fw = f' [FW {m.group(1)}]' if m else ' [PS4]'
        try:
            print(f"{self.client_address[0]}{fw}  {fmt % args}", flush=True)
        except Exception:
            print(f"{self.client_address[0]}  bad request (not HTTP -- did the client use https?)", flush=True)


def get_lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'

ip = get_lan_ip()
server = http.server.HTTPServer(('0.0.0.0', PORT), PS4Handler)

# --tls serves HTTPS with the self-signed cert in cert/. The PS4 will not
# trust that cert, but the log then shows that the browser reached the port.
if '--tls' in sys.argv:
    import ssl
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain("cert/cert.pem", "cert/key.pem")
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    print("  TLS on: self-signed cert, the console will warn")
print(f"""
  ╔══════════════════════════════════════════════╗
  ║            RMIHARG Self-Host                 ║
  ║        PS4 11.00 – 14.04 • FreakBob         ║
  ╠══════════════════════════════════════════════╣
  ║                                              ║
  ║   On your PS4 browser, go to:                ║
  ║                                              ║
  ║     {'https' if '--tls' in sys.argv else 'http'}://{ip}:{PORT}/                 ║
  ║                                              ║
  ║   Type http:// in front. This port is        ║
  ║   plain HTTP, not https.                     ║
  ║                                              ║
  ║   Crash logs saved to logs/ directory        ║
  ║   View logs: http://{ip}:{PORT}/api/logs║
  ║                                              ║
  ║   Press Ctrl+C to stop the server.           ║
  ║                                              ║
  ╚══════════════════════════════════════════════╝
""")
server.serve_forever()
