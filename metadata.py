import http.client
import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request

from caster_resolver import get_casterfm_auth_token, is_casterfm_page, resolve_casterfm_page
from network_utils import open_public_url, validate_http_url

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36",
    "Icy-MetaData": "1"
}
NETWORK_ERRORS = (OSError, urllib.error.URLError, TimeoutError, ValueError, http.client.HTTPException)


def clean_song_title(title):
    if not title:
        return ""
    title = title.replace("\x00", "").strip()
    if "~" in title:
        parts = [part.strip() for part in title.split("~") if part.strip() and not part.isdigit()]
        if len(parts) >= 2:
            return f"{parts[0]} - {parts[1]}"
        if len(parts) == 1:
            return parts[0]
    return title


def _with_token(stream_base, token):
    if not token:
        return stream_base
    parsed = urllib.parse.urlsplit(stream_base)
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    query.append(("token", token))
    return urllib.parse.urlunsplit(parsed._replace(query=urllib.parse.urlencode(query)))


def get_now_playing(alias, stream_url):
    result = {"title": "Transmisión en Vivo", "source": "unknown"}

    if alias and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", alias) and "." in alias and not alias.startswith("custom."):
        url = f"https://scraper2.onlineradiobox.com/{urllib.parse.quote(alias, safe='.-_')}?l=0"
        request = urllib.request.Request(url, headers=HEADERS)
        try:
            with open_public_url(request, timeout=3) as response:
                data = json.loads(response.read(256 * 1024 + 1).decode("utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("Respuesta de metadatos no válida")
                raw_title = data.get("title", "")
                if isinstance(raw_title, str) and raw_title.strip():
                    return {
                        "title": clean_song_title(raw_title),
                        "source": "onlineradiobox",
                        "station_id": data.get("stationId"),
                        "updated": data.get("updated")
                    }
        except (NETWORK_ERRORS + (json.JSONDecodeError, UnicodeDecodeError)) as exc:
            logger.info("OnlineRadioBox metadata unavailable for %s: %s", alias, exc)

    target_stream = stream_url
    try:
        if stream_url and is_casterfm_page(stream_url):
            caster_info = resolve_casterfm_page(stream_url)
            if caster_info:
                target_stream = _with_token(
                    caster_info["stream_base"],
                    get_casterfm_auth_token(stream_url)
                )

        if target_stream:
            validate_http_url(target_stream)
            request = urllib.request.Request(target_stream, headers=HEADERS)
            with open_public_url(request, timeout=4) as response:
                icy_name = response.headers.get("icy-name")
                icy_description = response.headers.get("icy-description")
                icy_metaint = response.headers.get("icy-metaint")

                if icy_metaint:
                    try:
                        metaint = int(icy_metaint)
                    except ValueError:
                        metaint = 0
                    if 0 < metaint <= 32768:
                        response.read(metaint)
                        meta_len_byte = response.read(1)
                        if meta_len_byte:
                            meta_len = meta_len_byte[0] * 16
                            if 0 < meta_len <= 4080:
                                raw_meta = response.read(meta_len).decode("latin-1", errors="replace")
                                match = re.search(r"StreamTitle='(.*?)';", raw_meta)
                                if match and match.group(1).strip():
                                    return {
                                        "title": clean_song_title(match.group(1).strip()),
                                        "source": "icy_metadata",
                                        "station_name": icy_name
                                    }

                if icy_name:
                    result["station_name"] = icy_name
                if icy_description:
                    result["description"] = icy_description
    except NETWORK_ERRORS as exc:
        logger.info("Now-playing metadata unavailable for station %s: %s", alias, exc)

    return result


def test_stream_connectivity(stream_url):
    try:
        validate_http_url(stream_url)
        if is_casterfm_page(stream_url):
            info = resolve_casterfm_page(stream_url)
            if not info:
                return {"ok": False, "error": "No se pudo resolver la página de Caster.fm"}
            token = get_casterfm_auth_token(stream_url)
            return {
                "ok": True,
                "status": 200,
                "content_type": "audio/mpeg (Caster.fm Cloud)",
                "icy_name": info.get("name", "Caster.fm Radio"),
                "bitrate": "96 - 128",
                "resolved_url": _with_token(info["stream_base"], token)
            }

        request = urllib.request.Request(stream_url, headers=HEADERS)
        with open_public_url(request, timeout=5) as response:
            return {
                "ok": response.status in (200, 206),
                "status": response.status,
                "content_type": response.headers.get("Content-Type", ""),
                "icy_name": response.headers.get("icy-name", ""),
                "bitrate": response.headers.get("icy-br", "")
            }
    except NETWORK_ERRORS as exc:
        logger.info("Stream connectivity test failed for %s: %s", stream_url, exc)
        return {"ok": False, "error": str(exc)}
