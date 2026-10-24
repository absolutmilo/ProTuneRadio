import http.server
import urllib.parse
import urllib.request
import json
import os
import mimetypes
import ssl
from database import get_all_stations, add_custom_station, delete_station, toggle_favorite, increment_listen_count
from metadata import get_now_playing, test_stream_connectivity
from caster_resolver import resolve_casterfm_page, get_casterfm_auth_token

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
INDEX_FILE = os.path.join(STATIC_DIR, "index.html")

class RadioRequestHandler(http.server.BaseHTTPRequestHandler):
    def send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_cors_headers()
        self.end_headers()

    def send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # 1. API: List stations
        if path == "/api/stations":
            stations = get_all_stations()
            self.send_json({"stations": stations})
            return

        # 2. API: Now Playing metadata
        if path == "/api/now-playing":
            alias = query.get("alias", [""])[0]
            stream_url = query.get("url", [""])[0]
            info = get_now_playing(alias, stream_url)
            self.send_json(info)
            return

        # 3. API: Test stream connectivity (for Caster.fm validation)
        if path == "/api/test-stream":
            stream_url = query.get("url", [""])[0]
            if not stream_url:
                self.send_json({"ok": False, "error": "URL requerida"}, 400)
                return
            result = test_stream_connectivity(stream_url)
            self.send_json(result)
            return

        # 4. API: Audio Stream Proxy (bypasses Mixed-Content, CORS & Caster.fm tokens)
        if path == "/api/proxy-stream":
            raw_url = query.get("url", [""])[0]
            if not raw_url:
                self.send_response(400)
                self.end_headers()
                return

            try:
                target_url = raw_url

                # If Caster.fm webpage, resolve direct stream with fresh token
                if "ismyradio.com" in raw_url or "caster.fm" in raw_url:
                    caster_info = resolve_casterfm_page(raw_url)
                    if caster_info:
                        token = get_casterfm_auth_token(raw_url)
                        if token:
                            target_url = f"{caster_info['stream_base']}?token={token}"
                        else:
                            target_url = caster_info['stream_base']

                ssl_ctx = ssl.create_default_context()
                ssl_ctx.check_hostname = False
                ssl_ctx.verify_mode = ssl.CERT_NONE

                req = urllib.request.Request(target_url, headers={
                    "User-Agent": "Mozilla/5.0",
                    "Icy-MetaData": "0"
                })
                upstream = urllib.request.urlopen(req, context=ssl_ctx, timeout=8)
                self.send_response(200)
                content_type = upstream.headers.get("Content-Type", "audio/mpeg")
                self.send_header("Content-Type", content_type)
                self.send_cors_headers()
                self.send_header("Cache-Control", "no-cache, no-store")
                self.end_headers()

                # Stream audio chunks to browser
                while True:
                    chunk = upstream.read(16384)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except Exception:
                # Connection closed by client or stream ended
                pass
            return

        # 5. Serve static files / web UI
        if path == "/" or path == "/index.html":
            file_path = INDEX_FILE
        else:
            rel_path = path.lstrip("/")
            if rel_path.startswith("static/"):
                rel_path = rel_path[7:]
            file_path = os.path.join(STATIC_DIR, rel_path)

        if os.path.exists(file_path) and os.path.isfile(file_path):
            mime_type, _ = mimetypes.guess_type(file_path)
            if not mime_type:
                mime_type = "application/octet-stream"
            with open(file_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(content)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        # Read JSON body
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length > 0 else b"{}"
        try:
            data = json.loads(body.decode("utf-8"))
        except Exception:
            data = {}

        # 1. API: Add custom station (Caster.fm, etc.)
        if path == "/api/stations":
            name = data.get("name", "").strip()
            stream_url = data.get("stream_url", "").strip()
            genre = data.get("genre", "Personalizada").strip()
            country = data.get("country", "Global").strip()
            image_url = data.get("image_url", "").strip()
            website = data.get("website", "").strip()

            if not name or not stream_url:
                self.send_json({"ok": False, "error": "El nombre y la URL de transmisión son obligatorios"}, 400)
                return

            new_id = add_custom_station(name, stream_url, genre, country, image_url, website)
            self.send_json({"ok": True, "id": new_id, "message": "Estación agregada exitosamente"})
            return

        # 2. API: Toggle favorite
        if path.startswith("/api/stations/") and path.endswith("/favorite"):
            station_id = int(path.split("/")[3])
            new_val = toggle_favorite(station_id)
            self.send_json({"ok": True, "is_loved": new_val})
            return

        # 3. API: Register listen count
        if path.startswith("/api/stations/") and path.endswith("/listen"):
            station_id = int(path.split("/")[3])
            increment_listen_count(station_id)
            self.send_json({"ok": True})
            return

        self.send_response(404)
        self.end_headers()

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/stations/"):
            try:
                station_id = int(path.split("/")[3])
                deleted = delete_station(station_id)
                self.send_json({"ok": deleted})
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 400)
            return

        self.send_response(404)
        self.end_headers()

def run_server(port=5055):
    server_address = ("127.0.0.1", port)
    httpd = http.server.ThreadingHTTPServer(server_address, RadioRequestHandler)
    print(f"Server running at http://127.0.0.1:{port}/")
    return httpd
