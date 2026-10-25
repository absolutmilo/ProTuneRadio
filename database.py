import sqlite3
import os
import logging
import urllib.error
import urllib.request
from contextlib import contextmanager
from caster_resolver import is_casterfm_page, resolve_casterfm_page
from network_utils import open_public_url, validate_http_url

DATA_DIR = os.environ.get("PROTUNE_DATA_DIR", os.path.dirname(__file__))
DB_PATH = os.path.join(DATA_DIR, "stations.db")
UWP_ORIGINAL_DB = r"C:\Users\PERSONAL\AppData\Local\Packages\48330HoangThiToUyen.FMRadioStationsProTune_k6kkh7b0jvjpa\LocalState\appDatabase.db"
LOGOS_DIR = os.path.join(os.path.dirname(__file__), "static", "img", "logos")
logger = logging.getLogger(__name__)


@contextmanager
def _connection():
    connection = sqlite3.connect(DB_PATH)
    try:
        with connection:
            yield connection
    finally:
        connection.close()

DEFAULT_STATIONS = [
    {
        "alias": "custom.aparcharfm",
        "name": "Aparchar Radio FM 99.9",
        "stream_url": "https://aparcharfm.ismyradio.com",
        "image_url": "/static/img/logos/aparcharfm.png",
        "country": "CO",
        "genre": "Electronic",
        "is_custom": 1
    },
    {
        "alias": "it.virgin",
        "name": "Virgin Radio Italy",
        "stream_url": "https://icecast.unitedradio.it/Virgin.mp3",
        "image_url": "https://cdn.onlineradiobox.com/img/l/4/47354.v8.png",
        "country": "it",
        "genre": "Rock",
        "is_custom": 0
    },
    {
        "alias": "co.caracolbogota",
        "name": "Caracol Radio Bogotá",
        "stream_url": "https://playerservices.streamtheworld.com/api/livestream-redirect/CARACOL_RADIOAAC.aac?dist=onlineradiobox",
        "image_url": "https://cdn.onlineradiobox.com/img/l/0/21440.v16.png",
        "country": "co",
        "genre": "News / Talk",
        "is_custom": 0
    },
    {
        "alias": "uk.virginlondon",
        "name": "Virgin Radio UK",
        "stream_url": "https://radio.virginradio.co.uk/stream",
        "image_url": "https://cdn.onlineradiobox.com/img/l/2/12062.v17.png",
        "country": "uk",
        "genre": "Pop / Top40",
        "is_custom": 0
    },
    {
        "alias": "us.kexp",
        "name": "KEXP 90.3 FM Seattle",
        "stream_url": "https://kexp.streamguys1.com/kexp160.aac",
        "image_url": "https://cdn.onlineradiobox.com/img/l/1/2241.v9.png",
        "country": "us",
        "genre": "Indie / Alternative",
        "is_custom": 0
    },
    {
        "alias": "es.los40",
        "name": "LOS40 España",
        "stream_url": "https://playerservices.streamtheworld.com/api/livestream-redirect/LOS40_SC",
        "image_url": "https://cdn.onlineradiobox.com/img/l/5/205.v10.png",
        "country": "es",
        "genre": "Pop / Latino",
        "is_custom": 0
    },
    {
        "alias": "fr.fip",
        "name": "FIP Radio Paris",
        "stream_url": "https://stream.radiofrance.fr/fip/fip.m3u8?id=radiofrance",
        "image_url": "https://cdn.onlineradiobox.com/img/l/7/1297.v13.png",
        "country": "fr",
        "genre": "Eclectic / Jazz",
        "is_custom": 0
    }
]

def download_and_cache_logo(image_url, alias):
    if not image_url:
        return image_url or "/static/img/custom_radio.svg"

    validate_http_url(image_url)
    os.makedirs(LOGOS_DIR, exist_ok=True)

    try:
        req = urllib.request.Request(image_url, headers={"User-Agent": "Mozilla/5.0"})
        with open_public_url(req, timeout=5) as resp:
            content_type = resp.headers.get_content_type()
            extensions = {
                "image/png": ".png",
                "image/jpeg": ".jpg",
                "image/gif": ".gif",
                "image/webp": ".webp",
            }
            extension = extensions.get(content_type)
            if extension is None:
                logger.warning("Logo rejected because it has unsupported type %s", content_type)
                return "/static/img/custom_radio.svg"
            content = resp.read(5 * 1024 * 1024 + 1)
            if len(content) > 5 * 1024 * 1024:
                logger.warning("Logo rejected because it exceeds the 5 MiB limit")
                return "/static/img/custom_radio.svg"
            filename = f"{alias}{extension}"
            filepath = os.path.join(LOGOS_DIR, filename)
            with open(filepath, "wb") as f:
                f.write(content)
            return f"/static/img/logos/{filename}"
    except (OSError, urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.warning("Could not download logo from %s: %s", image_url, exc)
        filename = f"{alias}.png"
        filepath = os.path.join(LOGOS_DIR, filename)
        # If file already exists locally, use it
        if os.path.exists(filepath):
            return f"/static/img/logos/{filename}"
        return "/static/img/custom_radio.svg"

def init_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    with _connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alias TEXT UNIQUE,
                name TEXT NOT NULL,
                stream_url TEXT NOT NULL,
                image_url TEXT,
                country TEXT,
                genre TEXT,
                website TEXT,
                is_custom INTEGER DEFAULT 0,
                is_loved INTEGER DEFAULT 0,
                listen_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        for station in DEFAULT_STATIONS:
            cursor.execute("""
                INSERT INTO stations (alias, name, stream_url, image_url, country, genre, is_custom)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(alias) DO UPDATE SET
                    name = excluded.name,
                    stream_url = excluded.stream_url,
                    image_url = excluded.image_url,
                    country = excluded.country,
                    genre = excluded.genre,
                    is_custom = excluded.is_custom
            """, (
                station["alias"], station["name"], station["stream_url"],
                station["image_url"], station["country"], station["genre"],
                station["is_custom"]
            ))

def get_all_stations():
    with _connection() as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM stations ORDER BY is_custom DESC, is_loved DESC, name ASC")
        return [dict(row) for row in cursor.fetchall()]

def add_custom_station(name, stream_url, genre="Personalizada", country="Global", image_url="", website=""):
    validate_http_url(stream_url)
    if image_url:
        validate_http_url(image_url)
    if website:
        validate_http_url(website)
    alias = f"custom.{os.urandom(4).hex()}"
    
    # Auto-resolve Caster.fm web pages if user pastes page URL (e.g. ismyradio.com)
    if is_casterfm_page(stream_url):
        caster_info = resolve_casterfm_page(stream_url)
        if caster_info:
            if not name or name == "Mi Estación Caster.fm":
                name = caster_info["name"]
            if not genre or genre == "Personalizada":
                genre = caster_info["genre"].capitalize()
            if not country or country == "Global":
                country = caster_info["country"]
            if not image_url and caster_info["logo_url"]:
                image_url = caster_info["logo_url"]

    # Cache logo locally
    cached_logo = download_and_cache_logo(image_url, alias)

    with _connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO stations (alias, name, stream_url, image_url, country, genre, website, is_custom)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
        """, (alias, name.strip(), stream_url.strip(), cached_logo, country.strip(), genre.strip(), website.strip()))
        return cursor.lastrowid

def delete_station(station_id):
    with _connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM stations WHERE id = ? AND is_custom = 1", (station_id,))
        return cursor.rowcount > 0

def toggle_favorite(station_id):
    with _connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE stations SET is_loved = CASE WHEN is_loved = 1 THEN 0 ELSE 1 END WHERE id = ?", (station_id,))
        if cursor.rowcount == 0:
            return None
        cursor.execute("SELECT is_loved FROM stations WHERE id = ?", (station_id,))
        return cursor.fetchone()[0]

def increment_listen_count(station_id):
    with _connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE stations SET listen_count = listen_count + 1 WHERE id = ?", (station_id,))
        return cursor.rowcount > 0
