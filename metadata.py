import urllib.request
import urllib.error
import json
import re
import ssl
from caster_resolver import resolve_casterfm_page, get_casterfm_auth_token

ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36",
    "Icy-MetaData": "1"
}

def clean_song_title(title):
    if not title:
        return ""
    title = title.replace("\x00", "").strip()
    if "~" in title:
        parts = [p.strip() for p in title.split("~") if p.strip() and not p.isdigit()]
        if len(parts) >= 2:
            return f"{parts[0]} - {parts[1]}"
        elif len(parts) == 1:
            return parts[0]
    return title

def get_now_playing(alias, stream_url):
    result = {"title": "Transmisión en Vivo", "source": "unknown"}

    # 1. Try OnlineRadioBox Scraper API if applicable
    if alias and "." in alias and not alias.startswith("custom."):
        try:
            url = f"https://scraper2.onlineradiobox.com/{alias}?l=0"
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, context=ssl_ctx, timeout=3) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                raw_title = data.get("title", "").strip()
                if raw_title:
                    return {
                        "title": clean_song_title(raw_title),
                        "source": "onlineradiobox",
                        "station_id": data.get("stationId"),
                        "updated": data.get("updated")
                    }
        except Exception:
            pass

    # 2. If it's a Caster.fm URL, resolve to direct stream with token
    target_stream = stream_url
    if stream_url and ("ismyradio.com" in stream_url or "caster.fm" in stream_url):
        caster_info = resolve_casterfm_page(stream_url)
        if caster_info:
            token = get_casterfm_auth_token(stream_url)
            target_stream = f"{caster_info['stream_base']}?token={token}" if token else caster_info['stream_base']

    # 3. Extract ICY metadata directly from audio stream
    if target_stream:
        try:
            req = urllib.request.Request(target_stream, headers=HEADERS)
            with urllib.request.urlopen(req, context=ssl_ctx, timeout=4) as resp:
                icy_metaint = resp.headers.get("icy-metaint")
                icy_name = resp.headers.get("icy-name")
                icy_description = resp.headers.get("icy-description")

                if icy_metaint:
                    metaint = int(icy_metaint)
                    if metaint <= 32768:
                        resp.read(metaint)
                        meta_len_byte = resp.read(1)
                        if meta_len_byte:
                            meta_len = ord(meta_len_byte) * 16
                            if meta_len > 0:
                                raw_meta = resp.read(meta_len).decode('latin-1', errors='ignore')
                                m = re.search(r"StreamTitle='(.*?)';", raw_meta)
                                if m and m.group(1).strip():
                                    return {
                                        "title": clean_song_title(m.group(1).strip()),
                                        "source": "icy_metadata",
                                        "station_name": icy_name
                                    }

                if icy_name:
                    result["station_name"] = icy_name
                if icy_description:
                    result["description"] = icy_description
        except Exception:
            pass

    return result

def test_stream_connectivity(stream_url):
    """
    Validates if a Caster.fm or custom stream URL is active and reachable.
    """
    try:
        # Check if Caster.fm page
        if "ismyradio.com" in stream_url or "caster.fm" in stream_url:
            info = resolve_casterfm_page(stream_url)
            if info:
                token = get_casterfm_auth_token(stream_url)
                return {
                    "ok": True,
                    "status": 200,
                    "content_type": "audio/mpeg (Caster.fm Cloud)",
                    "icy_name": info.get("name", "Caster.fm Radio"),
                    "bitrate": "96 - 128",
                    "resolved_url": f"{info['stream_base']}?token={token}" if token else info['stream_base']
                }

        # Regular stream check
        req = urllib.request.Request(stream_url, headers=HEADERS)
        with urllib.request.urlopen(req, context=ssl_ctx, timeout=5) as resp:
            content_type = resp.headers.get("Content-Type", "")
            icy_name = resp.headers.get("icy-name", "")
            icy_br = resp.headers.get("icy-br", "")
            return {
                "ok": resp.status in (200, 206),
                "status": resp.status,
                "content_type": content_type,
                "icy_name": icy_name,
                "bitrate": icy_br
            }
    except Exception as e:
        return {
            "ok": False,
            "error": str(e)
        }
