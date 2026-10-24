import sqlite3
import os
import shutil
import urllib.request
import ssl
from caster_resolver import resolve_casterfm_page

DB_PATH = os.path.join(os.path.dirname(__file__), "stations.db")
UWP_ORIGINAL_DB = r"C:\Users\PERSONAL\AppData\Local\Packages\48330HoangThiToUyen.FMRadioStationsProTune_k6kkh7b0jvjpa\LocalState\appDatabase.db"
LOGOS_DIR = os.path.join(os.path.dirname(__file__), "static", "img", "logos")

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
    """
    Downloads image and stores it locally to avoid external loads.
    """
    if not image_url or not image_url.startswith("http"):
        return image_url or "/static/img/custom_radio.svg"

    os.makedirs(LOGOS_DIR, exist_ok=True)
    filename = f"{alias}.png"
    filepath = os.path.join(LOGOS_DIR, filename)

    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

        req = urllib.request.Request(image_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, context=ctx, timeout=5) as resp:
            content = resp.read()
            with open(filepath, "wb") as f:
                f.write(content)
            return f"/static/img/logos/{filename}"
    except Exception as e:
        print(f"Notice: Could not download logo from {image_url}: {e}")
        # If file already exists locally, use it
        if os.path.exists(filepath):
            return f"/static/img/logos/{filename}"
        return "/static/img/custom_radio.svg"

def init_db():
    conn = sqlite3.connect(DB_PATH)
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
    conn.commit()

    # Insert default and custom curated stations
    for s in DEFAULT_STATIONS:
        cursor.execute("""
            INSERT OR REPLACE INTO stations (alias, name, stream_url, image_url, country, genre, is_custom)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (s["alias"], s["name"], s["stream_url"], s["image_url"], s["country"], s["genre"], s["is_custom"]))
    conn.commit()
    conn.close()

def get_all_stations():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM stations ORDER BY is_custom DESC, is_loved DESC, name ASC")
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows

def add_custom_station(name, stream_url, genre="Personalizada", country="Global", image_url="", website=""):
    alias = f"custom.{os.urandom(4).hex()}"
    
    # Auto-resolve Caster.fm web pages if user pastes page URL (e.g. ismyradio.com)
    if "ismyradio.com" in stream_url or "caster.fm" in stream_url:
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

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO stations (alias, name, stream_url, image_url, country, genre, website, is_custom)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1)
    """, (alias, name.strip(), stream_url.strip(), cached_logo, country.strip(), genre.strip(), website.strip()))
    station_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return station_id

def delete_station(station_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM stations WHERE id = ? AND is_custom = 1", (station_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted

def toggle_favorite(station_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE stations SET is_loved = CASE WHEN is_loved = 1 THEN 0 ELSE 1 END WHERE id = ?", (station_id,))
    conn.commit()
    cursor.execute("SELECT is_loved FROM stations WHERE id = ?", (station_id,))
    val = cursor.fetchone()[0]
    conn.close()
    return val

def increment_listen_count(station_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE stations SET listen_count = listen_count + 1 WHERE id = ?", (station_id,))
    conn.commit()
    conn.close()
