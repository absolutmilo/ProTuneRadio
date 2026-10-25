import http.client
import json
import os
import tempfile
import threading
import unittest
from unittest.mock import patch
from http.server import ThreadingHTTPServer

import database
import server


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "stations.db")
        self.db_path_patcher = patch.object(database, "DB_PATH", self.database_path)
        self.db_path_patcher.start()
        database.init_db()

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.RadioRequestHandler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.httpd.server_port

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        self.db_path_patcher.stop()
        self.temp_dir.cleanup()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        content = response.read()
        connection.close()
        return response.status, response.getheader("Content-Type"), content

    def test_static_path_stays_inside_static_directory(self):
        with patch.object(server, "STATIC_DIR", os.path.join(self.temp_dir.name, "static")):
            os.makedirs(server.STATIC_DIR)
            with open(os.path.join(server.STATIC_DIR, "app.js"), "w", encoding="utf-8") as file:
                file.write("ok")
            self.assertTrue(server.resolve_static_path("/static/app.js").endswith("app.js"))
            self.assertIsNone(server.resolve_static_path("/../outside.txt"))
            self.assertIsNone(server.resolve_static_path("/%2e%2e/outside.txt"))

    def test_stations_endpoint_returns_json(self):
        status, content_type, content = self.request("GET", "/api/stations")
        self.assertEqual(status, 200)
        self.assertIn("application/json", content_type)
        self.assertEqual(len(json.loads(content)["stations"]), len(database.DEFAULT_STATIONS))

    def test_health_endpoint_is_available_to_container_healthcheck(self):
        status, _, content = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(content), {"ok": True})

    def test_manifest_is_served_with_web_manifest_content_type(self):
        static_dir = os.path.join(self.temp_dir.name, "static")
        os.makedirs(static_dir)
        with open(os.path.join(static_dir, "manifest.webmanifest"), "w", encoding="utf-8") as file:
            file.write('{"name":"ProTune"}')
        with patch.object(server, "STATIC_DIR", static_dir):
            status, content_type, content = self.request("GET", "/manifest.webmanifest")
        self.assertEqual(status, 200)
        self.assertEqual(content_type, "application/manifest+json")
        self.assertEqual(content, b'{"name":"ProTune"}')

    def test_configured_https_host_and_origin_are_allowed(self):
        station_id = database.get_all_stations()[0]["id"]
        with patch.dict(os.environ, {
            "PROTUNE_ALLOWED_HOSTS": "radio.example.com",
            "PROTUNE_ALLOWED_ORIGINS": "https://radio.example.com"
        }):
            status, _, content = self.request(
                "POST",
                f"/api/stations/{station_id}/favorite",
                headers={
                    "Host": "radio.example.com",
                    "Origin": "https://radio.example.com"
                }
            )
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(content)["is_loved"])

    def test_unconfigured_host_is_rejected(self):
        status, _, _ = self.request(
            "GET", "/api/stations", headers={"Host": "attacker.example"}
        )
        self.assertEqual(status, 403)

    def test_mutating_request_rejects_untrusted_origin(self):
        status, _, _ = self.request(
            "POST",
            "/api/stations",
            body="{}",
            headers={
                "Content-Type": "application/json",
                "Origin": "https://attacker.example"
            }
        )
        self.assertEqual(status, 403)

    def test_oversized_json_body_is_rejected(self):
        status, _, content = self.request(
            "POST",
            "/api/stations",
            body=None,
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(server.MAX_REQUEST_BODY + 1)
            }
        )
        self.assertEqual(status, 413)
        self.assertIn("excede el límite", json.loads(content)["error"])

    def test_favorite_endpoint_accepts_empty_body(self):
        station_id = database.get_all_stations()[0]["id"]
        status, _, content = self.request(
            "POST", f"/api/stations/{station_id}/favorite"
        )
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(content)["is_loved"])

    def test_listen_endpoint_accepts_empty_body(self):
        station = database.get_all_stations()[0]
        status, _, content = self.request(
            "POST", f"/api/stations/{station['id']}/listen"
        )
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(content)["ok"])
        updated_station = next(
            item for item in database.get_all_stations()
            if item["id"] == station["id"]
        )
        self.assertEqual(updated_station["listen_count"], station["listen_count"] + 1)

    def test_station_submission_rejects_local_url(self):
        status, _, content = self.request(
            "POST",
            "/api/stations",
            body=json.dumps({
                "name": "Local",
                "stream_url": "http://127.0.0.1:9000/stream"
            }),
            headers={"Content-Type": "application/json"}
        )
        self.assertEqual(status, 400)
        self.assertIn("dirección pública", json.loads(content)["error"])


if __name__ == "__main__":
    unittest.main()
