import http.cookiejar
import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request

from network_utils import build_public_url_opener, open_public_url, validate_http_url

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"
}
CASTERFM_DOMAINS = ("ismyradio.com", "caster.fm")
MAX_PAGE_SIZE = 2 * 1024 * 1024


def is_casterfm_page(url):
    try:
        host = urllib.parse.urlsplit(url).hostname
    except ValueError:
        return False
    if not host:
        return False
    host = host.rstrip(".").lower()
    return any(host == domain or host.endswith("." + domain) for domain in CASTERFM_DOMAINS)


def _page_opener(cookie_jar=None):
    handlers = []
    if cookie_jar is not None:
        handlers.append(urllib.request.HTTPCookieProcessor(cookie_jar))
    return build_public_url_opener(*handlers)


def resolve_casterfm_page(page_url):
    try:
        validate_http_url(page_url)
        if not is_casterfm_page(page_url):
            raise ValueError("La URL no pertenece a Caster.fm")
        cookie_jar = http.cookiejar.CookieJar()
        request = urllib.request.Request(page_url, headers=HEADERS)
        with open_public_url(request, timeout=8, opener=_page_opener(cookie_jar)) as response:
            html = response.read(MAX_PAGE_SIZE + 1).decode("utf-8", errors="replace")
        if len(html) > MAX_PAGE_SIZE:
            raise ValueError("La página de Caster.fm excede el tamaño permitido")

        match = re.search(r"window\.casterfmCloud\.account\s*=\s*JSON\.parse\('(.*?)'\)", html)
        if not match:
            return None

        account = json.loads(match.group(1).encode("utf-8").decode("unicode-escape"))
        if not isinstance(account, dict):
            raise ValueError("Datos de cuenta de Caster.fm no válidos")
        streaming_server = account.get("streaming_server", {})
        if not isinstance(streaming_server, dict):
            raise ValueError("Datos de servidor de Caster.fm no válidos")
        server_domain = streaming_server.get("domain", "")
        server_port = account.get("streaming_server_port", "")
        channels = account.get("channels", [])
        channel = channels[0] if channels else {}
        if not isinstance(channel, dict):
            raise ValueError("Datos de canal de Caster.fm no válidos")
        mountpoint = channel.get("streaming_server_mountpoint", "")
        if not server_domain or not str(server_port).isdigit() or not mountpoint:
            raise ValueError("La página no contiene datos válidos del stream")
        if not re.fullmatch(r"[A-Za-z0-9.-]+", server_domain) or not re.fullmatch(r"[A-Za-z0-9._~-]+", mountpoint):
            raise ValueError("Datos del servidor de Caster.fm no válidos")

        stream_base = f"http://{server_domain}:{server_port}/{mountpoint}"
        validate_http_url(stream_base)
        logo_match = re.search(r'https?://[^\s"\'<>]*logo\.png[^\s"\'<>]*', html)
        logo_url = logo_match.group(0) if logo_match else ""
        if logo_url:
            validate_http_url(logo_url)

        return {
            "ok": True,
            "name": channel.get("name", "Caster.fm Radio"),
            "genre": channel.get("genre", "Caster.fm"),
            "country": channel.get("country", "CO"),
            "server_domain": server_domain,
            "server_port": server_port,
            "mountpoint": mountpoint,
            "stream_base": stream_base,
            "page_url": page_url,
            "logo_url": logo_url,
            "protected_stream": (
                account.get("subscription", {}).get("protected_stream", True)
                if isinstance(account.get("subscription", {}), dict) else True
            )
        }
    except (OSError, urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError, KeyError, TypeError) as exc:
        logger.warning("Could not resolve Caster.fm page %s: %s", page_url, exc)
        return None


def get_casterfm_auth_token(page_url):
    try:
        validate_http_url(page_url)
        if not is_casterfm_page(page_url):
            raise ValueError("La URL no pertenece a Caster.fm")
        cookie_jar = http.cookiejar.CookieJar()
        opener = _page_opener(cookie_jar)
        request = urllib.request.Request(page_url, headers=HEADERS)
        with open_public_url(request, timeout=6, opener=opener) as response:
            response.read(MAX_PAGE_SIZE + 1)

        xsrf_token = next(
            (urllib.parse.unquote(cookie.value) for cookie in cookie_jar if cookie.name == "XSRF-TOKEN"),
            None
        )
        if not xsrf_token:
            return None

        auth_url = page_url.rstrip("/") + "/stream_auth"
        validate_http_url(auth_url)
        auth_headers = {
            "User-Agent": HEADERS["User-Agent"],
            "Referer": page_url,
            "X-Requested-With": "XMLHttpRequest",
            "X-XSRF-TOKEN": xsrf_token,
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        auth_request = urllib.request.Request(
            auth_url, data=b"{}", headers=auth_headers, method="POST"
        )
        with opener.open(auth_request, timeout=6) as response:
            data = json.loads(response.read(64 * 1024 + 1).decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Respuesta de autenticación Caster.fm no válida")
            return data.get("token")
    except (OSError, urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError, TypeError) as exc:
        logger.warning("Could not get Caster.fm stream token: %s", exc)
        return None
