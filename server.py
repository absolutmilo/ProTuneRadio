import http.server
import json
import logging
import mimetypes
import os
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request

from caster_resolver import is_casterfm_page, resolve_casterfm_page, get_casterfm_auth_token
from database import (
    add_custom_station, delete_station, get_all_stations,
    increment_listen_count, toggle_favorite
)
from metadata import get_now_playing, test_stream_connectivity
from network_utils import open_public_url, validate_http_url

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
INDEX_FILE = os.path.join(STATIC_DIR, "index.html")
MAX_REQUEST_BODY = 64 * 1024
MAX_FIELD_LENGTH = 2048
logger = logging.getLogger(__name__)


def _configured_values(environment_name, defaults):
    configured = os.environ.get(environment_name)
    if not configured:
        return {value.lower() for value in defaults}
    return {value.strip().lower() for value in configured.split(",") if value.strip()}


def resolve_static_path(path):
    relative_path = urllib.parse.unquote(path).lstrip("/")
    if relative_path.startswith("static/"):
        relative_path = relative_path[len("static/"):]
    static_root = os.path.realpath(STATIC_DIR)
    file_path = os.path.realpath(os.path.join(static_root, relative_path))
    try:
        if os.path.commonpath((static_root, file_path)) != static_root:
            return None
    except ValueError:
        return None
    return file_path


class RadioRequestHandler(http.server.BaseHTTPRequestHandler):
    def _is_local_request(self):
        host_header = self.headers.get("Host", "")
        allowed_hosts = _configured_values(
            "PROTUNE_ALLOWED_HOSTS",
            (
                f"127.0.0.1:{self.server.server_port}",
                f"localhost:{self.server.server_port}",
                f"127.0.0.1",
                "localhost"
            )
        )
        if not host_header or host_header.lower() not in allowed_hosts:
            self.send_error(403, "Host no permitido")
            return False

        origin = self.headers.get("Origin")
        if origin:
            try:
                parsed = urllib.parse.urlsplit(origin)
                allowed_origins = _configured_values(
                    "PROTUNE_ALLOWED_ORIGINS",
                    (
                        f"http://127.0.0.1:{self.server.server_port}",
                        f"http://localhost:{self.server.server_port}"
                    )
                )
                if (
                    origin.rstrip("/").lower() not in allowed_origins
                    or parsed.scheme not in ("http", "https")
                    or parsed.path not in ("", "/")
                    or parsed.query
                    or parsed.fragment
                    or parsed.username
                    or parsed.password
                ):
                    raise ValueError("Origen no permitido")
            except ValueError:
                self.send_error(403, "Origen no permitido")
                return False
        return True

    def send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _query_value(self, query, name):
        return query.get(name, [""])[0]

    def _station_id(self, path, suffix):
        match = re.fullmatch(r"/api/stations/([1-9][0-9]*)/" + suffix, path)
        return int(match.group(1)) if match else None

    def do_OPTIONS(self):
        if not self._is_local_request():
            return
        self.send_error(405, "CORS no está habilitado")

    def do_GET(self):
        if not self._is_local_request():
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path == "/api/stations":
            try:
                self.send_json({"stations": get_all_stations()})
            except sqlite3.Error:
                logger.exception("Could not list stations")
                self.send_json({"ok": False, "error": "No se pudieron cargar las emisoras"}, 500)
            return

        if path == "/healthz":
            self.send_json({"ok": True})
            return

        if path == "/api/now-playing":
            alias = self._query_value(query, "alias")
            stream_url = self._query_value(query, "url")
            self.send_json(get_now_playing(alias, stream_url))
            return

        if path == "/api/test-stream":
            stream_url = self._query_value(query, "url")
            try:
                validate_http_url(stream_url)
            except ValueError as exc:
                self.send_json({"ok": False, "error": str(exc)}, 400)
                return
            self.send_json(test_stream_connectivity(stream_url))
            return

        if path == "/api/proxy-stream":
            raw_url = self._query_value(query, "url")
            try:
                target_url = validate_http_url(raw_url)
                if is_casterfm_page(raw_url):
                    caster_info = resolve_casterfm_page(raw_url)
                    if caster_info:
                        token = get_casterfm_auth_token(raw_url)
                        parsed_target = urllib.parse.urlsplit(caster_info["stream_base"])
                        target_url = urllib.parse.urlunsplit(parsed_target._replace(
                            query=urllib.parse.urlencode({"token": token}) if token else ""
                        ))
                validate_http_url(target_url)
                request = urllib.request.Request(target_url, headers={
                    "User-Agent": "Mozilla/5.0",
                    "Icy-MetaData": "0"
                })
                with open_public_url(request, timeout=8) as upstream:
                    self.send_response(200)
                    self.send_header("Content-Type", upstream.headers.get("Content-Type", "audio/mpeg"))
                    self.send_header("Cache-Control", "no-cache, no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    try:
                        while True:
                            chunk = upstream.read(16384)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            self.wfile.flush()
                    except OSError as exc:
                        logger.debug("Audio client disconnected: %s", exc)
            except ValueError as exc:
                self.send_json({"ok": False, "error": str(exc)}, 400)
            except (OSError, urllib.error.URLError, TimeoutError) as exc:
                logger.warning("Audio proxy request failed: %s", exc)
                self.send_json({"ok": False, "error": "No se pudo conectar con el stream"}, 502)
            return

        if path == "/" or path == "/index.html":
            file_path = INDEX_FILE
        else:
            file_path = resolve_static_path(path)

        if file_path and os.path.isfile(file_path):
            mime_type, _ = mimetypes.guess_type(file_path)
            if path.endswith("manifest.webmanifest"):
                mime_type = "application/manifest+json"
            with open(file_path, "rb") as file:
                content = file.read()
            self.send_response(200)
            self.send_header("Content-Type", mime_type or "application/octet-stream")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)
        else:
            self.send_error(404, "Archivo no encontrado")

    def _read_json_body(self, allow_empty=False):
        raw_length = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_length)
        except ValueError:
            self.send_json({"ok": False, "error": "Content-Length no válido"}, 400)
            return None
        if length < 0:
            self.send_json({"ok": False, "error": "Content-Length no válido"}, 400)
            return None
        if length > MAX_REQUEST_BODY:
            self.send_json({"ok": False, "error": "El cuerpo de la solicitud excede el límite"}, 413)
            return None
        if length == 0 and allow_empty:
            return {}
        if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
            self.send_json({"ok": False, "error": "Se requiere Content-Type application/json"}, 415)
            return None
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json({"ok": False, "error": "JSON no válido"}, 400)
            return None
        if not isinstance(data, dict):
            self.send_json({"ok": False, "error": "El cuerpo JSON debe ser un objeto"}, 400)
            return None
        return data

    def do_POST(self):
        if not self._is_local_request():
            return
        path = urllib.parse.urlparse(self.path).path

        if path == "/api/stations":
            data = self._read_json_body()
            if data is None:
                return
            fields = {}
            for name, default in (
                ("name", ""), ("stream_url", ""), ("genre", "Personalizada"),
                ("country", "Global"), ("image_url", ""), ("website", "")
            ):
                value = data.get(name, default)
                if not isinstance(value, str) or len(value) > MAX_FIELD_LENGTH:
                    self.send_json({"ok": False, "error": f"Campo {name} no válido"}, 400)
                    return
                fields[name] = value.strip()
            if not fields["name"] or not fields["stream_url"]:
                self.send_json({
                    "ok": False,
                    "error": "El nombre y la URL de transmisión son obligatorios"
                }, 400)
                return
            try:
                validate_http_url(fields["stream_url"])
                for optional_url in ("image_url", "website"):
                    if fields[optional_url]:
                        validate_http_url(fields[optional_url])
                station_id = add_custom_station(**fields)
            except ValueError as exc:
                self.send_json({"ok": False, "error": str(exc)}, 400)
                return
            except (OSError, urllib.error.URLError, TimeoutError) as exc:
                logger.exception("Could not add custom station")
                self.send_json({"ok": False, "error": "No se pudo guardar la emisora"}, 500)
                return
            except sqlite3.Error:
                logger.exception("Could not persist custom station")
                self.send_json({"ok": False, "error": "No se pudo guardar la emisora"}, 500)
                return
            self.send_json({
                "ok": True,
                "id": station_id,
                "message": "Estación agregada exitosamente"
            })
            return

        station_id = self._station_id(path, "favorite")
        if station_id is not None:
            if self._read_json_body(allow_empty=True) is None:
                return
            try:
                new_value = toggle_favorite(station_id)
            except sqlite3.Error:
                logger.exception("Could not toggle station favorite")
                self.send_json({"ok": False, "error": "No se pudo actualizar el favorito"}, 500)
                return
            if new_value is None:
                self.send_json({"ok": False, "error": "Emisora no encontrada"}, 404)
            else:
                self.send_json({"ok": True, "is_loved": new_value})
            return

        station_id = self._station_id(path, "listen")
        if station_id is not None:
            if self._read_json_body(allow_empty=True) is None:
                return
            try:
                updated = increment_listen_count(station_id)
            except sqlite3.Error:
                logger.exception("Could not increment station listen count")
                self.send_json({"ok": False, "error": "No se pudo registrar la reproducción"}, 500)
                return
            if not updated:
                self.send_json({"ok": False, "error": "Emisora no encontrada"}, 404)
            else:
                self.send_json({"ok": True})
            return

        self.send_error(404, "Ruta no encontrada")

    def do_DELETE(self):
        if not self._is_local_request():
            return
        path = urllib.parse.urlparse(self.path).path
        match = re.fullmatch(r"/api/stations/([1-9][0-9]*)", path)
        if not match:
            self.send_error(404, "Ruta no encontrada")
            return
        try:
            deleted = delete_station(int(match.group(1)))
        except sqlite3.Error:
            logger.exception("Could not delete custom station")
            self.send_json({"ok": False, "error": "No se pudo eliminar la emisora"}, 500)
            return
        if not deleted:
            self.send_json({"ok": False, "error": "Emisora personalizada no encontrada"}, 404)
        else:
            self.send_json({"ok": True})


def run_server(host="127.0.0.1", port=5055):
    server_address = (host, port)
    httpd = http.server.ThreadingHTTPServer(server_address, RadioRequestHandler)
    print(f"Server running at http://{host}:{port}/")
    return httpd
