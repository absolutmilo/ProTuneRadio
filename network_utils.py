import ipaddress
import socket
import urllib.parse
import urllib.request


def validate_http_url(url):
    if not isinstance(url, str) or not url or len(url) > 2048:
        raise ValueError("URL vacía o demasiado larga")
    if any(ord(char) < 32 or char.isspace() for char in url):
        raise ValueError("La URL contiene caracteres no válidos")

    try:
        parsed = urllib.parse.urlsplit(url)
        hostname = parsed.hostname
        username = parsed.username
        password = parsed.password
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL no válida") from exc
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError("Solo se permiten URLs HTTP o HTTPS")
    if not hostname or username or password:
        raise ValueError("La URL debe incluir un host válido y no puede incluir credenciales")

    hostname = hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith(".localhost") or hostname.endswith(".local"):
        raise ValueError("No se permiten hosts locales")

    try:
        addresses = {ipaddress.ip_address(hostname)}
    except ValueError:
        try:
            addresses = {
                ipaddress.ip_address(result[4][0])
                for result in socket.getaddrinfo(
                    hostname, port or (443 if parsed.scheme.lower() == "https" else 80),
                    type=socket.SOCK_STREAM
                )
            }
        except socket.gaierror as exc:
            raise ValueError("No se pudo resolver el host de la URL") from exc

    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("La URL debe apuntar a una dirección pública")
    return url


class PublicUrlRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_http_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def build_public_url_opener(*handlers):
    return urllib.request.build_opener(PublicUrlRedirectHandler(), *handlers)


def open_public_url(request, timeout, opener=None):
    validate_http_url(request.full_url)
    if opener is None:
        opener = build_public_url_opener()
    return opener.open(request, timeout=timeout)
# >>> rust-anything: network-utils-rs is on. `rust-anything disable ./rust/network-utils-rs` removes this block.
def _rust_anything_network_utils_rs():
    import importlib, os, sys
    mode = os.environ.get("RUST_ANYTHING_MODE")
    if mode == "old" or os.environ.get("RUST_ANYTHING_UNIT_NETWORK_UTILS") == "original":
        return
    at = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "./rust/network-utils-rs/python"))
    sys.path.insert(0, at)
    try:
        native = importlib.import_module("network_utils_rs")
    except ImportError:
        if mode == "new":
            raise
        return
    finally:
        sys.path.remove(at)
    globals().update({name: getattr(native, name) for name in ["validate_http_url"]})


_rust_anything_network_utils_rs()
del _rust_anything_network_utils_rs
# <<< rust-anything: network-utils-rs
