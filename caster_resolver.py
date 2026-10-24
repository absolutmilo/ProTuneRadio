import urllib.request
import urllib.parse
import http.cookiejar
import ssl
import re
import json
import os

ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"
}

def resolve_casterfm_page(page_url):
    """
    Extracts server, port, mountpoint, channel info and logo from a Caster.fm webpage.
    """
    try:
        cj = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(cj),
            urllib.request.HTTPSHandler(context=ssl_ctx)
        )
        req = urllib.request.Request(page_url, headers=HEADERS)
        with opener.open(req, timeout=8) as resp:
            html = resp.read().decode('utf-8', errors='ignore')

        # Find window.casterfmCloud.account = JSON.parse('...')
        m = re.search(r"window\.casterfmCloud\.account\s*=\s*JSON\.parse\('(.*?)'\)", html)
        if not m:
            return None

        raw_json = m.group(1).encode('utf-8').decode('unicode-escape')
        account = json.loads(raw_json)

        server_domain = account.get("streaming_server", {}).get("domain", "")
        server_port = account.get("streaming_server_port", "")
        channels = account.get("channels", [])
        channel = channels[0] if channels else {}
        mountpoint = channel.get("streaming_server_mountpoint", "")
        station_name = channel.get("name", "Caster.fm Radio")
        genre = channel.get("genre", "Caster.fm")
        country = channel.get("country", "CO")

        # Find logo in HTML if present
        logo_match = re.search(r'https?://[^\s"\'<>]*logo\.png[^\s"\'<>]*', html)
        logo_url = logo_match.group(0) if logo_match else ""

        # Construct raw stream base URL
        stream_base = f"http://{server_domain}:{server_port}/{mountpoint}"

        return {
            "ok": True,
            "name": station_name,
            "genre": genre,
            "country": country,
            "server_domain": server_domain,
            "server_port": server_port,
            "mountpoint": mountpoint,
            "stream_base": stream_base,
            "page_url": page_url,
            "logo_url": logo_url,
            "protected_stream": account.get("subscription", {}).get("protected_stream", True)
        }
    except Exception as e:
        print("Error resolving Caster.fm page:", e)
        return None

def get_casterfm_auth_token(page_url):
    """
    Fetches a live stream authentication token for protected Caster.fm streams.
    """
    try:
        cj = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(cj),
            urllib.request.HTTPSHandler(context=ssl_ctx)
        )
        # 1. Fetch page for XSRF cookie
        req = urllib.request.Request(page_url, headers=HEADERS)
        with opener.open(req, timeout=6) as resp:
            resp.read()

        xsrf_token = None
        for cookie in cj:
            if cookie.name == "XSRF-TOKEN":
                xsrf_token = urllib.parse.unquote(cookie.value)
                break

        if not xsrf_token:
            return None

        # 2. POST to /stream_auth
        auth_url = page_url.rstrip("/") + "/stream_auth"
        auth_headers = {
            "User-Agent": HEADERS["User-Agent"],
            "Referer": page_url,
            "X-Requested-With": "XMLHttpRequest",
            "X-XSRF-TOKEN": xsrf_token,
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        areq = urllib.request.Request(auth_url, data=b"{}", headers=auth_headers, method="POST")
        with opener.open(areq, timeout=6) as aresp:
            adata = json.loads(aresp.read().decode('utf-8'))
            return adata.get("token")
    except Exception as e:
        print("Error getting Caster.fm auth token:", e)
        return None
