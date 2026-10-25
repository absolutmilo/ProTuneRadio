import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "stations.db")
        self.db_path_patcher = patch.object(database, "DB_PATH", self.database_path)
        self.db_path_patcher.start()
        database.init_db()

    def tearDown(self):
        self.db_path_patcher.stop()
        self.temp_dir.cleanup()

    def test_startup_updates_catalog_without_resetting_user_data(self):
        curated = database.DEFAULT_STATIONS[1]
        with sqlite3.connect(self.database_path) as conn:
            conn.execute(
                "UPDATE stations SET is_loved = 1, listen_count = 42 WHERE alias = ?",
                (curated["alias"],)
            )
            conn.execute(
                "UPDATE stations SET name = 'Outdated catalog name' WHERE alias = ?",
                (curated["alias"],)
            )

        database.init_db()

        station = next(
            item for item in database.get_all_stations()
            if item["alias"] == curated["alias"]
        )
        self.assertEqual(station["name"], curated["name"])
        self.assertEqual(station["is_loved"], 1)
        self.assertEqual(station["listen_count"], 42)

    def test_toggle_favorite_reports_missing_station(self):
        self.assertIsNone(database.toggle_favorite(999999))

    def test_custom_station_requires_public_http_url(self):
        with self.assertRaises(ValueError):
            database.add_custom_station(
                "Local", "http://127.0.0.1:8000/stream"
            )


if __name__ == "__main__":
    unittest.main()
